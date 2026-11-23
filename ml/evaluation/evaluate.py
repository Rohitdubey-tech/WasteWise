"""Model evaluation: accuracy metrics plus an operational overflow-alert check."""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def regression_metrics(y_true, y_pred) -> dict:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mask = y_true > 1.0
    return {
        "mae": round(float(mean_absolute_error(y_true, y_pred)), 3),
        "rmse": round(float(np.sqrt(mean_squared_error(y_true, y_pred))), 3),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
        "mape": round(float(np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask])) * 100), 2),
        "wmape": round(float(np.abs(y_true - y_pred).sum() / np.abs(y_true).sum() * 100), 2),
    }


def metrics_by_group(df: pd.DataFrame, group: str) -> dict:
    return {
        str(key): {**regression_metrics(part["waste_kg"], part["prediction"]), "rows": len(part)}
        for key, part in df.groupby(group)
    }


def overflow_alert_metrics(df: pd.DataFrame) -> dict:
    """How well would next-day overflow alerts built on the forecast perform?

    Start-of-day fill = 0 if the bin is emptied that morning, otherwise the
    previous evening's fill. An alert fires when start fill + forecast exceeds
    capacity; it is compared with the overflows that actually happened.
    """
    d = df.sort_values(["bin_id", "date"]).copy()
    prev_fill = d.groupby("bin_id")["fill_level_pct"].shift(1) / 100 * d["capacity_kg"]
    start_fill = np.where(d["collected"], 0.0, prev_fill)
    d = d.assign(start_fill=start_fill).dropna(subset=["start_fill"])
    alert = (d["start_fill"] + d["prediction"]) > d["capacity_kg"]
    actual = d["overflow"].astype(bool)
    tp = int((alert & actual).sum())
    fp = int((alert & ~actual).sum())
    fn = int((~alert & actual).sum())
    tn = int((~alert & ~actual).sum())
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
        "actual_overflows": int(actual.sum()),
    }


def build_report(test_df: pd.DataFrame, rng_seed: int = 0) -> dict:
    """Detailed evaluation of the selected model on the held-out period."""
    df = test_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df["residual"] = df["waste_kg"] - df["prediction"]

    daily = (
        df.groupby("date")[["waste_kg", "prediction"]].sum().round(1).reset_index()
    )
    daily["date"] = daily["date"].dt.strftime("%Y-%m-%d")

    sample = df.sample(n=min(400, len(df)), random_state=rng_seed)
    counts, edges = np.histogram(df["residual"], bins=30)

    return {
        "overall": regression_metrics(df["waste_kg"], df["prediction"]),
        "by_zone_type": metrics_by_group(df, "zone_type"),
        "by_waste_type": metrics_by_group(df, "waste_type"),
        "overflow_alerts": overflow_alert_metrics(df),
        "daily_city_total": daily.rename(columns={"waste_kg": "actual"}).to_dict("records"),
        "scatter_sample": [
            {"actual": round(a, 2), "predicted": round(p, 2), "zone_type": z}
            for a, p, z in zip(sample["waste_kg"], sample["prediction"], sample["zone_type"])
        ],
        "residual_histogram": [
            {"bin_start": round(float(edges[i]), 2), "bin_end": round(float(edges[i + 1]), 2), "count": int(c)}
            for i, c in enumerate(counts)
        ],
    }
