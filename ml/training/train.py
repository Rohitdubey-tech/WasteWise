"""Train and select the WasteWise daily waste-generation model.

Pipeline: load + clean data -> engineer features -> time-based split (last
TEST_DAYS days held out) -> compare baselines and candidate models -> pick the
lowest test MAE -> refit on all data -> save model, metrics and evaluation.

Run:  python -m ml.training.train
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from ml.config import (
    EVALUATION_PATH,
    METRICS_PATH,
    MODEL_PATH,
    MODELS_DIR,
    RANDOM_SEED,
    TEST_DAYS,
)
from ml.evaluation.evaluate import build_report, regression_metrics
from ml.feature_engineering.features import (
    CATEGORICAL_FEATURES,
    FEATURE_COLUMNS,
    NUMERIC_FEATURES,
    TARGET,
    training_frame,
)
from ml.preprocessing.preprocess import load_clean_dataset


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
        "ridge_regression": Pipeline(
            [("prep", _preprocessor(scale=True)), ("model", Ridge(alpha=1.0))]
        ),
        "random_forest": Pipeline(
            [
                ("prep", _preprocessor(scale=False)),
                (
                    "model",
                    RandomForestRegressor(
                        n_estimators=250,
                        max_depth=20,
                        min_samples_leaf=3,
                        max_features=0.6,
                        n_jobs=-1,
                        random_state=RANDOM_SEED,
                    ),
                ),
            ]
        ),
        "gradient_boosting": Pipeline(
            [
                ("prep", _preprocessor(scale=False)),
                (
                    "model",
                    HistGradientBoostingRegressor(
                        max_iter=600,
                        learning_rate=0.05,
                        max_leaf_nodes=48,
                        min_samples_leaf=30,
                        l2_regularization=0.5,
                        random_state=RANDOM_SEED,
                    ),
                ),
            ]
        ),
    }


def time_split(frame: pd.DataFrame, test_days: int = TEST_DAYS):
    cutoff = frame["date"].max() - pd.Timedelta(days=test_days - 1)
    train = frame[frame["date"] < cutoff]
    test = frame[frame["date"] >= cutoff]
    return train, test, cutoff


def main() -> dict:
    t0 = time.time()
    print("Loading and cleaning data...")
    data, prep_report = load_clean_dataset()
    print(f"  {prep_report}")

    print("Engineering features...")
    frame = training_frame(data)
    train, test, cutoff = time_split(frame)
    print(f"  train rows: {len(train):,}  test rows: {len(test):,}  test from {cutoff.date()}")

    X_train, y_train = train[FEATURE_COLUMNS], train[TARGET]
    X_test, y_test = test[FEATURE_COLUMNS], test[TARGET]

    results: dict[str, dict] = {
        "naive_last_week": {**regression_metrics(y_test, test["lag_7"]), "kind": "baseline"},
        "naive_7day_mean": {**regression_metrics(y_test, test["roll_mean_7"]), "kind": "baseline"},
    }
    fitted: dict[str, Pipeline] = {}
    for name, pipe in candidate_models().items():
        start = time.time()
        pipe.fit(X_train, y_train)
        pred = np.clip(pipe.predict(X_test), 0, None)
        results[name] = {
            **regression_metrics(y_test, pred),
            "kind": "model",
            "train_seconds": round(time.time() - start, 1),
        }
        fitted[name] = pipe
        print(f"  {name:<18} MAE={results[name]['mae']:.2f}  R2={results[name]['r2']:.3f}")

    best_name = min(fitted, key=lambda n: results[n]["mae"])
    best = fitted[best_name]
    print(f"Selected model: {best_name}")

    test_pred = np.clip(best.predict(X_test), 0, None)
    report = build_report(test.assign(prediction=test_pred), rng_seed=RANDOM_SEED)
    report["preprocessing"] = prep_report

    print("Computing permutation importance...")
    sample = test.sample(n=min(4000, len(test)), random_state=RANDOM_SEED)
    perm = permutation_importance(
        best, sample[FEATURE_COLUMNS], sample[TARGET],
        n_repeats=5, random_state=RANDOM_SEED, scoring="neg_mean_absolute_error", n_jobs=-1,
    )
    importance = sorted(
        (
            {"feature": f, "importance": round(float(m), 4), "std": round(float(s), 4)}
            for f, m, s in zip(FEATURE_COLUMNS, perm.importances_mean, perm.importances_std)
        ),
        key=lambda r: r["importance"],
        reverse=True,
    )

    print("Refitting selected model on the full history...")
    final = candidate_models()[best_name]
    final.fit(frame[FEATURE_COLUMNS], frame[TARGET])

    trained_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    metrics = {
        "selected_model": best_name,
        "target": TARGET,
        "trained_at": trained_at,
        "data_end_date": str(frame["date"].max().date()),
        "test_start_date": str(cutoff.date()),
        "train_rows": len(train),
        "test_rows": len(test),
        "features": FEATURE_COLUMNS,
        "test_metrics": results[best_name],
        "model_comparison": results,
        "feature_importance": importance,
        "overflow_alerts": report["overflow_alerts"],
    }

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"pipeline": final, "features": FEATURE_COLUMNS, "model_name": best_name, "trained_at": trained_at},
        MODEL_PATH,
        compress=3,
    )
    METRICS_PATH.write_text(json.dumps(metrics, indent=2))
    EVALUATION_PATH.write_text(json.dumps(report, indent=2))
    print(f"Saved model to {MODEL_PATH} ({time.time() - t0:.0f}s total)")
    return metrics


if __name__ == "__main__":
    main()
