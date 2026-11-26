"""Forecast-driven collection route planning.

1. Select bins whose predicted fill tomorrow is at or above the threshold
   (or whose overflow risk is high).
2. Split them between trucks with a sweep: sort by bearing from the depot and
   cut a new route whenever the truck would exceed its capacity or its share
   of stops.
3. Order each truck's stops with nearest-neighbour and improve with 2-opt.
4. Compare against a fixed route that visits every bin.
"""
from __future__ import annotations

import math

from app.config import DIESEL_CO2_KG_PER_L, ROAD_DISTANCE_FACTOR, TRUCK_CAPACITY_KG, TRUCK_FUEL_L_PER_KM
from ml.config import DEPOT

Point = tuple[float, float]


def haversine_km(a: Point, b: Point) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def road_km(a: Point, b: Point) -> float:
    return haversine_km(a, b) * ROAD_DISTANCE_FACTOR


def tour_length(points: list[Point]) -> float:
    return sum(road_km(points[i], points[i + 1]) for i in range(len(points) - 1))


def nearest_neighbour(depot: Point, stops: list[dict]) -> list[dict]:
    remaining = stops[:]
    order, here = [], depot
    while remaining:
        nxt = min(remaining, key=lambda s: road_km(here, (s["lat"], s["lon"])))
        order.append(nxt)
        remaining.remove(nxt)
        here = (nxt["lat"], nxt["lon"])
    return order


def two_opt(depot: Point, order: list[dict], max_rounds: int = 50) -> list[dict]:
    route = order[:]

    def pts(r):
        return [depot] + [(s["lat"], s["lon"]) for s in r] + [depot]

    best = tour_length(pts(route))
    for _ in range(max_rounds):
        improved = False
        for i in range(len(route) - 1):
            for j in range(i + 1, len(route)):
                candidate = route[:i] + route[i : j + 1][::-1] + route[j + 1 :]
                length = tour_length(pts(candidate))
                if length < best - 1e-9:
                    route, best, improved = candidate, length, True
        if not improved:
            break
    return route


def _sweep_clusters(depot: Point, stops: list[dict], n_trucks: int, capacity: float) -> tuple[list[list[dict]], list[dict]]:
    def bearing(s):
        return math.atan2(s["lat"] - depot[0], s["lon"] - depot[1])

    ordered = sorted(stops, key=bearing)
    target_per_truck = math.ceil(len(ordered) / n_trucks) if ordered else 0
    clusters: list[list[dict]] = [[]]
    load = 0.0
    unassigned = []
    for s in ordered:
        full = load + s["load_kg"] > capacity or len(clusters[-1]) >= target_per_truck
        if clusters[-1] and full:
            if len(clusters) == n_trucks:
                unassigned.append(s)
                continue
            clusters.append([])
            load = 0.0
        clusters[-1].append(s)
        load += s["load_kg"]
    return [c for c in clusters if c], unassigned


def plan_routes(
    forecasts: list[dict],
    threshold_pct: float = 75.0,
    n_trucks: int = 3,
    truck_capacity_kg: float = TRUCK_CAPACITY_KG,
    zone_id: str | None = None,
    risk_threshold: float = 0.5,
) -> dict:
    depot: Point = (DEPOT["lat"], DEPOT["lon"])
    pool = [f for f in forecasts if zone_id is None or f["zone_id"] == zone_id]
    selected = [
        f for f in pool if f["predicted_fill_pct"] >= threshold_pct or f["overflow_risk"] >= risk_threshold
    ]
    stops = [
        {
            "bin_id": f["bin_id"],
            "zone_name": f["zone_name"],
            "lat": f["lat"],
            "lon": f["lon"],
            # Expected load when the crew arrives: today's fill plus tomorrow's waste.
            "load_kg": round(min(f["predicted_fill_pct"], 100) / 100 * f["capacity_kg"], 1),
            "predicted_fill_pct": f["predicted_fill_pct"],
            "overflow_risk": f["overflow_risk"],
        }
        for f in selected
    ]

    clusters, unassigned = _sweep_clusters(depot, stops, n_trucks, truck_capacity_kg)
    trucks = []
    for idx, cluster in enumerate(clusters, start=1):
        route = two_opt(depot, nearest_neighbour(depot, cluster))
        path = [depot] + [(s["lat"], s["lon"]) for s in route] + [depot]
        load = sum(s["load_kg"] for s in route)
        trucks.append(
            {
                "truck_id": idx,
                "stops": [{"order": i + 1, **s} for i, s in enumerate(route)],
                "distance_km": round(tour_length(path), 2),
                "load_kg": round(load, 1),
                "utilisation_pct": round(100 * load / truck_capacity_kg, 1),
                "path": path,
            }
        )

    # Baseline: the same fleet visiting every bin in the pool, no forecasting.
    all_stops = [{"lat": f["lat"], "lon": f["lon"], "load_kg": 0.0} for f in pool]
    base_clusters, _ = _sweep_clusters(depot, all_stops, n_trucks, float("inf"))
    baseline = 0.0
    for cluster in base_clusters:
        route = nearest_neighbour(depot, cluster)
        baseline += tour_length([depot] + [(s["lat"], s["lon"]) for s in route] + [depot])

    total = sum(t["distance_km"] for t in trucks)
    saved_km = max(baseline - total, 0.0)
    fuel_saved = saved_km * TRUCK_FUEL_L_PER_KM
    return {
        "forecast_date": forecasts[0]["forecast_date"] if forecasts else None,
        "threshold_pct": threshold_pct,
        "depot": DEPOT,
        "trucks": trucks,
        "bins_selected": len(stops),
        "bins_total": len(pool),
        "total_distance_km": round(total, 2),
        "baseline_distance_km": round(baseline, 2),
        "distance_saved_pct": round(100 * saved_km / baseline, 1) if baseline else 0.0,
        "fuel_saved_l": round(fuel_saved, 1),
        "co2_saved_kg": round(fuel_saved * DIESEL_CO2_KG_PER_L, 1),
        "unassigned_bins": [s["bin_id"] for s in unassigned],
    }
