"""City-level analytics computed from the readings table."""
from __future__ import annotations

from datetime import date

import pandas as pd
from sqlalchemy.orm import Session

from app.services.bin_service import bins_frame, current_state, readings_frame

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _with_attrs(db: Session, days: int, as_of: date | None = None) -> pd.DataFrame:
    r = readings_frame(db, days=days, end=as_of)
    if r.empty:
        return r
    b = bins_frame(db)[["bin_id", "waste_type", "zone_type", "zone_name"]]
    return r.merge(b, on="bin_id", how="left")


def kpis(db: Session, as_of: date | None = None) -> dict:
    r = _with_attrs(db, days=60, as_of=as_of)
    state = current_state(db, as_of)
    end = r["date"].max()
    last30 = r[r["date"] > end - pd.Timedelta(days=30)]
    prev30 = r[r["date"] <= end - pd.Timedelta(days=30)]
    w30, wprev = last30["waste_kg"].sum(), prev30["waste_kg"].sum()

    # Week-over-week comparisons for the KPI change chips.
    def window(start_days_ago: int, end_days_ago: int) -> pd.DataFrame:
        return r[(r["date"] > end - pd.Timedelta(days=start_days_ago)) & (r["date"] <= end - pd.Timedelta(days=end_days_ago))]

    this_week, last_week = window(7, 0), window(14, 7)
    week_ago = r[r["date"] == end - pd.Timedelta(days=7)]
    w7, w7_prev = float(this_week["waste_kg"].sum()), float(last_week["waste_kg"].sum())
    o7, o7_prev = int(this_week["overflow"].sum()), int(last_week["overflow"].sum())
    fill_prev = float(week_ago["fill_level_pct"].mean()) if not week_ago.empty else 0.0
    crit_prev = int((week_ago["fill_level_pct"] >= 90).sum())
    avg_fill = float(state["fill_level_pct"].mean())
    critical = int((state["status"] == "critical").sum())

    def change(now: float, before: float) -> float:
        return round(100 * (now - before) / before, 1) if before else 0.0

    return {
        "waste_7d_kg": round(w7, 1),
        "waste_7d_change_pct": change(w7, w7_prev),
        "overflows_7d": o7,
        "overflows_7d_change_pct": change(o7, o7_prev),
        "avg_fill_change_pct": change(avg_fill, fill_prev),
        "critical_bins_change_pct": change(critical, crit_prev),
        "as_of": end.date(),
        "total_bins": len(state),
        "total_zones": int(state["zone_id"].nunique()),
        "avg_fill_pct": round(float(state["fill_level_pct"].mean()), 1),
        "critical_bins": int((state["status"] == "critical").sum()),
        "high_bins": int((state["status"] == "high").sum()),
        "waste_today_kg": round(float(r.loc[r["date"] == end, "waste_kg"].sum()), 1),
        "waste_30d_kg": round(float(w30), 1),
        "waste_30d_change_pct": round(100 * (w30 - wprev) / wprev, 1) if wprev else 0.0,
        "overflows_30d": int(last30["overflow"].sum()),
        "recycling_share_pct": round(
            100 * float(last30.loc[last30["waste_type"] == "recyclable", "waste_kg"].sum()) / float(w30), 1
        ) if w30 else 0.0,
        "collections_7d": int(r.loc[r["date"] > end - pd.Timedelta(days=7), "collected"].sum()),
        "sensor_faults_30d": int(last30["sensor_fault"].sum()),
    }


def daily_trend(db: Session, days: int = 90, as_of: date | None = None) -> list[dict]:
    r = _with_attrs(db, days=days, as_of=as_of)
    pivot = r.pivot_table(index="date", columns="waste_type", values="waste_kg", aggfunc="sum").fillna(0)
    overflow = r.groupby("date")["overflow"].sum()
    out = []
    for d, row in pivot.iterrows():
        rec = {"date": d.strftime("%Y-%m-%d")}
        rec.update({k: round(float(v), 1) for k, v in row.items()})
        rec["total"] = round(float(row.sum()), 1)
        rec["overflows"] = int(overflow.get(d, 0))
        out.append(rec)
    return out


def zone_breakdown(db: Session, days: int = 30, as_of: date | None = None) -> list[dict]:
    r = _with_attrs(db, days=days, as_of=as_of)
    state = current_state(db, as_of)
    fill = state.groupby("zone_id").agg(
        avg_fill_pct=("fill_level_pct", "mean"),
        critical_bins=("status", lambda s: int((s == "critical").sum())),
        bin_count=("bin_id", "count"),
    )
    agg = r.groupby(["zone_id", "zone_name", "zone_type"]).agg(
        waste_kg=("waste_kg", "sum"), overflows=("overflow", "sum"), collections=("collected", "sum")
    ).reset_index()
    agg = agg.merge(fill, left_on="zone_id", right_index=True)
    agg["waste_per_bin_kg"] = agg["waste_kg"] / agg["bin_count"]
    agg = agg.round({"waste_kg": 1, "avg_fill_pct": 1, "waste_per_bin_kg": 1})
    for col in ("overflows", "collections", "critical_bins", "bin_count"):
        agg[col] = agg[col].astype(int)
    return agg.sort_values("waste_kg", ascending=False).to_dict("records")


def weekday_profile(db: Session, days: int = 120, as_of: date | None = None) -> list[dict]:
    """Average kg per bin per day, by weekday and zone type."""
    r = _with_attrs(db, days=days, as_of=as_of)
    r["weekday"] = r["date"].dt.dayofweek
    prof = r.groupby(["weekday", "zone_type"])["waste_kg"].mean().unstack().round(1)
    return [{"weekday": WEEKDAYS[i], **row.to_dict()} for i, row in prof.iterrows()]


def composition(db: Session, days: int = 30, as_of: date | None = None) -> list[dict]:
    r = _with_attrs(db, days=days, as_of=as_of)
    tot = r.groupby("waste_type")["waste_kg"].sum()
    share = 100 * tot / tot.sum()
    return [
        {"waste_type": k, "waste_kg": round(float(tot[k]), 1), "share_pct": round(float(share[k]), 1)}
        for k in tot.index
    ]


def monthly(db: Session, as_of: date | None = None) -> list[dict]:
    r = _with_attrs(db, days=400, as_of=as_of)
    r["month"] = r["date"].dt.to_period("M")
    m = r.groupby("month").agg(
        waste_kg=("waste_kg", "sum"),
        overflows=("overflow", "sum"),
        days=("date", "nunique"),
        temperature_c=("temperature_c", "mean"),
        rainfall_mm=("rainfall_mm", "mean"),
    )
    m["avg_daily_kg"] = m["waste_kg"] / m["days"]
    out = []
    for p, row in m.iterrows():
        out.append(
            {
                "month": p.strftime("%b %Y"),
                "waste_kg": round(float(row.waste_kg), 1),
                "avg_daily_kg": round(float(row.avg_daily_kg), 1),
                "overflows": int(row.overflows),
                "temperature_c": round(float(row.temperature_c), 1),
                "rainfall_mm": round(float(row.rainfall_mm), 1),
            }
        )
    return out
