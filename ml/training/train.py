"""Train the WasteWise forecasting models.

What gets trained
* Model selection on next-day forecasts: ridge, random forest and gradient
  boosting are compared with naive baselines on the last TEST_DAYS days.
* One direct model per horizon (1..7 days ahead) of the selected type, plus
  10th/90th percentile (quantile) models that give an 80% range.
* An isotonic calibrator that turns the raw overflow probability into one that
  matches observed overflow frequencies. It is fitted on a validation window
  before the test period, then checked on the test period.

Splits (by date):  train | validation (VAL_DAYS) | test (TEST_DAYS)
Final models are refit on all data before saving.

Run:  python -m ml.training.train                 # from ml/datasets CSVs
      python -m ml.training.train --source db     # from the app database
"""
from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timezone

import joblib
import sklearn
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.config import EVALUATION_PATH, METRICS_PATH, MODEL_PATH, MODELS_DIR, RANDOM_SEED, TEST_DAYS
from ml.evaluation.evaluate import build_report, regression_metrics
from ml.evaluation.risk import Calibrator, conformal_offset, interval, overflow_probability, widen
from ml.feature_engineering.features import (
    CATEGORICAL_FEATURES,
    FEATURE_COLUMNS,
    MAX_HORIZON,
    NUMERIC_FEATURES,
    TARGET,
    training_frame,
)
from ml.preprocessing.preprocess import load_clean_dataset, load_from_database

VAL_DAYS = 30


def _preprocessor(scale: bool) -> ColumnTransformer:
    numeric = StandardScaler() if scale else "passthrough"
    return ColumnTransformer(
        [
            ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL_FEATURES),
            ("num", numeric, NUMERIC_FEATURES),
        ]
    )


def candidate_models() -> dict[str, Pipeline]:
    return {
        "ridge_regression": Pipeline([("prep", _preprocessor(True)), ("model", Ridge(alpha=1.0))]),
        "random_forest": Pipeline(
            [
                ("prep", _preprocessor(False)),
                (
                    "model",
                    RandomForestRegressor(
                        n_estimators=250, max_depth=20, min_samples_leaf=3, max_features=0.6,
                        n_jobs=-1, random_state=RANDOM_SEED,
                    ),
                ),
            ]
        ),
        "gradient_boosting": Pipeline(
            [
                ("prep", _preprocessor(False)),
                (
                    "model",
                    HistGradientBoostingRegressor(
                        max_iter=600, learning_rate=0.05, max_leaf_nodes=48, min_samples_leaf=30,
                        l2_regularization=0.5, random_state=RANDOM_SEED,
                    ),
                ),
            ]
        ),
    }


def quantile_model(q: float) -> Pipeline:
    return Pipeline(
        [
            ("prep", _preprocessor(False)),
            (
                "model",
                HistGradientBoostingRegressor(
                    loss="quantile", quantile=q, max_iter=300, learning_rate=0.08,
                    max_leaf_nodes=31, min_samples_leaf=40, random_state=RANDOM_SEED,
                ),
            ),
        ]
    )


def _fit(pipe: Pipeline, frame: pd.DataFrame) -> Pipeline:
    return pipe.fit(frame[FEATURE_COLUMNS], frame[TARGET])


def _predict(pipe: Pipeline, frame: pd.DataFrame) -> np.ndarray:
    return np.clip(pipe.predict(frame[FEATURE_COLUMNS]), 0, None)


def _overflow_rows(frame: pd.DataFrame, full: pd.DataFrame) -> pd.DataFrame:
    """Rows where the bin was NOT emptied that morning, with start-of-day fill.

    These are the situations an overflow alert is about; the risk model is
    calibrated and checked on them only.
    """
    prev = full.sort_values(["bin_id", "date"]).copy()
    prev["start_fill_kg"] = prev.groupby("bin_id")["fill_level_pct"].shift(1) / 100 * prev["capacity_kg"]
    keyed = frame.merge(prev[["bin_id", "date", "start_fill_kg"]], on=["bin_id", "date"], how="left")
    keyed = keyed[~keyed["collected"].astype(bool)].dropna(subset=["start_fill_kg"])
    keyed["free_kg"] = (keyed["capacity_kg"] - keyed["start_fill_kg"]).clip(lower=0)
    return keyed


def _calibration_table(risk: np.ndarray, outcome: np.ndarray, n_bins: int = 10) -> list[dict]:
    edges = np.linspace(0, 1, n_bins + 1)
    idx = np.clip(np.digitize(risk, edges) - 1, 0, n_bins - 1)
    rows = []
    for b in range(n_bins):
        m = idx == b
        if m.sum() == 0:
            continue
        rows.append(
            {
                "bin_start": round(float(edges[b]), 2),
                "bin_end": round(float(edges[b + 1]), 2),
                "mean_predicted": round(float(risk[m].mean()), 4),
                "observed": round(float(outcome[m].mean()), 4),
                "count": int(m.sum()),
            }
        )
    return rows


def _brier(risk, outcome) -> float:
    return round(float(np.mean((np.asarray(risk) - np.asarray(outcome)) ** 2)), 5)


def _alert_metrics(risk, outcome, threshold=0.5) -> dict:
    alert = np.asarray(risk) >= threshold
    actual = np.asarray(outcome).astype(bool)
    tp, fp, fn = int((alert & actual).sum()), int((alert & ~actual).sum()), int((~alert & actual).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    return {
        "threshold": threshold,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(2 * precision * recall / (precision + recall), 4) if precision + recall else 0.0,
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": int((~alert & ~actual).sum())},
    }


def load_data(source: str, database_url: str | None):
    if source == "db":
        url = database_url or os.getenv("DATABASE_URL")
        if not url:
            raise SystemExit("--source db needs --database-url or DATABASE_URL")
        return load_from_database(url)
    return load_clean_dataset()


def main(source: str = "csv", database_url: str | None = None, log=print) -> dict:
    t0 = time.time()
    log(f"Loading data ({source})...")
    data, prep_report = load_data(source, database_url)
    data["date"] = pd.to_datetime(data["date"])
    end = data["date"].max()
    test_start = end - pd.Timedelta(days=TEST_DAYS - 1)
    val_start = test_start - pd.Timedelta(days=VAL_DAYS)
    log(f"  {len(data):,} rows to {end.date()}; validation from {val_start.date()}, test from {test_start.date()}")

    # ---- 1. model selection on next-day forecasts
    frame1 = training_frame(data, 1)
    train1, test1 = frame1[frame1["date"] < test_start], frame1[frame1["date"] >= test_start]
    results = {
        "naive_last_week": {**regression_metrics(test1[TARGET], test1["lag_7"]), "kind": "baseline"},
        "naive_7day_mean": {**regression_metrics(test1[TARGET], test1["roll_mean_7"]), "kind": "baseline"},
    }
    fitted = {}
    for name, pipe in candidate_models().items():
        start = time.time()
        _fit(pipe, train1)
        results[name] = {**regression_metrics(test1[TARGET], _predict(pipe, test1)), "kind": "model",
                         "train_seconds": round(time.time() - start, 1)}
        fitted[name] = pipe
        log(f"  {name:<18} MAE={results[name]['mae']:.2f}  R2={results[name]['r2']:.3f}")
    best_name = min(fitted, key=lambda n: results[n]["mae"])
    log(f"Selected model type: {best_name}")

    # ---- 2. per horizon: conformal widening fitted on validation, checked on test
    horizon_metrics, offsets, val_h1, test_h1 = [], {}, None, None
    for h in range(1, MAX_HORIZON + 1):
        fh = frame1 if h == 1 else training_frame(data, h)
        tr_v = fh[fh["date"] < val_start]
        val = fh[(fh["date"] >= val_start) & (fh["date"] < test_start)]
        mv, q10v, q90v = (_fit(m, tr_v) for m in (candidate_models()[best_name], quantile_model(0.1), quantile_model(0.9)))
        v50, v10, v90 = _predict(mv, val), _predict(q10v, val), _predict(q90v, val)
        lo_v, hi_v = interval(v10, v50, v90)
        offsets[h] = conformal_offset(lo_v, hi_v, val[TARGET].to_numpy())
        if h == 1:
            a10, a90 = widen(v10, v90, offsets[h])
            val_h1 = val.assign(p10=a10, p50=v50, p90=a90)

        tr, te = fh[fh["date"] < test_start], fh[fh["date"] >= test_start]
        med = fitted[best_name] if h == 1 else _fit(candidate_models()[best_name], tr)
        q10, q90 = _fit(quantile_model(0.1), tr), _fit(quantile_model(0.9), tr)
        p50 = _predict(med, te)
        p10, p90 = widen(_predict(q10, te), _predict(q90, te), offsets[h])
        lo, hi = interval(p10, p50, p90)
        y = te[TARGET].to_numpy()
        horizon_metrics.append(
            {"horizon": h, **regression_metrics(y, p50),
             "coverage_80": round(float(((y >= lo) & (y <= hi)).mean()), 4),
             "avg_interval_kg": round(float((hi - lo).mean()), 2),
             "conformal_offset_kg": round(offsets[h], 2)}
        )
        if h == 1:
            test_h1 = te.assign(p10=p10, p50=p50, p90=p90)
        log(f"  horizon {h}: MAE={horizon_metrics[-1]['mae']:.2f}  80% coverage={horizon_metrics[-1]['coverage_80']:.0%}")

    # ---- 3. overflow-risk calibration: choose the method on validation, check on test
    log("Calibrating overflow risk...")
    vrows = _overflow_rows(val_h1, data)
    raw_val = overflow_probability(vrows["free_kg"], vrows["p10"], vrows["p50"], vrows["p90"])
    y_val = vrows["overflow"].astype(int).to_numpy()
    halfway = vrows["date"].min() + (vrows["date"].max() - vrows["date"].min()) / 2
    first, second = (vrows["date"] <= halfway).to_numpy(), (vrows["date"] > halfway).to_numpy()
    method_scores = {
        m: _brier(Calibrator(m).fit(raw_val[first], y_val[first]).predict(raw_val[second]), y_val[second])
        for m in ("none", "platt", "isotonic")
    }
    method = min(method_scores, key=method_scores.get)
    calibrator = Calibrator(method).fit(raw_val, y_val)
    log(f"  validation Brier by method: {method_scores} -> using {method}")

    trows = _overflow_rows(test_h1, data)
    raw_test = overflow_probability(trows["free_kg"], trows["p10"], trows["p50"], trows["p90"])
    cal_test = calibrator.predict(raw_test)
    outcome = trows["overflow"].astype(int).to_numpy()
    calibration = {
        "method": method,
        "validation_brier_by_method": method_scores,
        "rows": int(len(trows)),
        "brier_raw": _brier(raw_test, outcome),
        "brier_calibrated": _brier(cal_test, outcome),
        "bins_raw": _calibration_table(raw_test, outcome),
        "bins_calibrated": _calibration_table(cal_test, outcome),
        "alerts_calibrated": _alert_metrics(cal_test, outcome),
    }
    log(f"  test Brier raw {calibration['brier_raw']} -> calibrated {calibration['brier_calibrated']}")
    test_preds = {"p50": test_h1["p50"].to_numpy()}

    report = build_report(test1.assign(prediction=test_preds["p50"]), rng_seed=RANDOM_SEED)
    report["preprocessing"] = prep_report

    log("Computing permutation importance...")
    sample = test1.sample(n=min(4000, len(test1)), random_state=RANDOM_SEED)
    perm = permutation_importance(
        fitted[best_name], sample[FEATURE_COLUMNS], sample[TARGET], n_repeats=5,
        random_state=RANDOM_SEED, scoring="neg_mean_absolute_error", n_jobs=-1,
    )
    importance = sorted(
        ({"feature": f, "importance": round(float(m), 4), "std": round(float(s), 4)}
         for f, m, s in zip(FEATURE_COLUMNS, perm.importances_mean, perm.importances_std)),
        key=lambda r: r["importance"], reverse=True,
    )

    # ---- 4. refit everything on all data
    log("Refitting all horizon models on the full history...")
    horizons = {}
    for h in range(1, MAX_HORIZON + 1):
        fh = frame1 if h == 1 else training_frame(data, h)
        horizons[h] = {
            "median": _fit(candidate_models()[best_name], fh),
            "q10": _fit(quantile_model(0.1), fh),
            "q90": _fit(quantile_model(0.9), fh),
            "offset": offsets[h],
        }

    trained_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    metrics = {
        "selected_model": best_name,
        "target": TARGET,
        "trained_at": trained_at,
        "data_source": source,
        "data_end_date": str(end.date()),
        "validation_start_date": str(val_start.date()),
        "test_start_date": str(test_start.date()),
        "train_rows": int(len(train1)),
        "test_rows": int(len(test1)),
        "features": FEATURE_COLUMNS,
        "test_metrics": results[best_name],
        "model_comparison": results,
        "horizon_metrics": horizon_metrics,
        "calibration": calibration,
        "feature_importance": importance,
        "overflow_alerts": report["overflow_alerts"],
        "training_seconds": round(time.time() - t0, 1),
    }
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    tmp = MODEL_PATH.with_suffix(".tmp")
    joblib.dump(
        {
            "format": 2,
            "model_name": best_name,
            "trained_at": trained_at,
            "data_end_date": str(end.date()),
            "features": FEATURE_COLUMNS,
            "horizons": horizons,
            "calibrator": calibrator,
            "test_mae_h1": horizon_metrics[0]["mae"],
            "sklearn_version": sklearn.__version__,
        },
        tmp,
        compress=3,
    )
    tmp.replace(MODEL_PATH)  # atomic swap so a running API never reads a half-written file
    METRICS_PATH.write_text(json.dumps(metrics, indent=2))
    EVALUATION_PATH.write_text(json.dumps(report, indent=2))
    log(f"Saved models to {MODEL_PATH} ({time.time() - t0:.0f}s total)")
    return metrics


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", choices=["csv", "db"], default="csv")
    parser.add_argument("--database-url")
    args = parser.parse_args()
    main(args.source, args.database_url)
