"""Forecast-driven collection route planning.

1. Select bins whose predicted fill tomorrow is at or above the threshold, or
   whose overflow risk is high.
2. Solve a capacitated vehicle-routing problem with Google OR-Tools:
   * each truck has a weight capacity per trip and may make several trips,
     unloading at its depot in between;
   * each truck's shift is limited in hours (driving + a few minutes per stop);
   * trucks are spread across the depots;
   * bins that cannot fit are reported instead of silently dropped.
   Without OR-Tools, a sweep + nearest-neighbour + 2-opt heuristic is used.
3. Compare against a fixed route that visits every bin.
"""
from __future__ import annotations

import math

from app.config import (
    AVG_SPEED_KMH,
    DEPOTS,
    DIESEL_CO2_KG_PER_L,
    SERVICE_MINUTES_PER_STOP,
    TRUCK_CAPACITY_KG,
    TRUCK_FUEL_L_PER_KM,
)
from app.services.routing_engine import distance_matrix, route_geometry

try:  # OR-Tools is optional at runtime
    from ortools.constraint_solver import pywrapcp, routing_enums_pb2

    HAVE_ORTOOLS = True
except ImportError:  # pragma: no cover
    HAVE_ORTOOLS = False


def _select(forecasts, threshold_pct, zone_id, risk_threshold):
    pool = [f for f in forecasts if zone_id is None or f["zone_id"] == zone_id]
    chosen = [f for f in pool if f["predicted_fill_pct"] >= threshold_pct or f["overflow_risk"] >= risk_threshold]
    stops = [
        {
            "bin_id": f["bin_id"], "zone_name": f["zone_name"], "lat": f["lat"], "lon": f["lon"],
            # Expected load when the crew arrives: today's fill plus tomorrow's waste.
            "load_kg": round(min(f["predicted_fill_pct"], 100) / 100 * f["capacity_kg"], 1),
            "predicted_fill_pct": f["predicted_fill_pct"], "overflow_risk": f["overflow_risk"],
        }
        for f in chosen
    ]
    return pool, stops


# Cost of 1 minute of imbalance (longest route) in metres of driving.
BALANCE_WEIGHT = 120

# ------------------------------------------------------------------ OR-Tools
def _solve_ortools(km, n_depots, stops, n_trucks, trips, capacity, shift_hours, seconds):
    """Returns per-vehicle node lists (vehicle = truck x trip) and dropped stop indexes."""
    n_vehicles = n_trucks * trips
    vehicle_truck = [v // trips for v in range(n_vehicles)]
    depot_of_truck = [t % n_depots for t in range(n_trucks)]
    starts = [depot_of_truck[vehicle_truck[v]] for v in range(n_vehicles)]
    manager = pywrapcp.RoutingIndexManager(len(km), n_vehicles, starts, starts)
    routing = pywrapcp.RoutingModel(manager)

    meters = [[int(d * 1000) for d in row] for row in km]

    def dist_cb(i, j):
        return meters[manager.IndexToNode(i)][manager.IndexToNode(j)]

    dist_idx = routing.RegisterTransitCallback(dist_cb)
    routing.SetArcCostEvaluatorOfAllVehicles(dist_idx)

    demand = [0] * n_depots + [int(round(s["load_kg"])) for s in stops]
    demand_idx = routing.RegisterUnaryTransitCallback(lambda i: demand[manager.IndexToNode(i)])
    routing.AddDimensionWithVehicleCapacity(demand_idx, 0, [int(capacity)] * n_vehicles, True, "Load")

    minutes_per_m = 60 / (AVG_SPEED_KMH * 1000)

    def time_cb(i, j):
        a, b = manager.IndexToNode(i), manager.IndexToNode(j)
        service = SERVICE_MINUTES_PER_STOP if a >= n_depots else 0
        return int(meters[a][b] * minutes_per_m + service)

    time_idx = routing.RegisterTransitCallback(time_cb)
    # Each trip gets an equal share of the shift (trips run back to back).
    per_trip = int(shift_hours * 60 / trips)
    routing.AddDimension(time_idx, 0, per_trip, True, "Time")
    # Balance work across crews: penalise the longest route so every truck gets a share.
    routing.GetDimensionOrDie("Time").SetGlobalSpanCostCoefficient(BALANCE_WEIGHT)

    for k in range(len(stops)):
        routing.AddDisjunction([manager.NodeToIndex(n_depots + k)], 10_000_000)

    params = pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy = routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
    params.local_search_metaheuristic = routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.FromMilliseconds(int(seconds * 1000))
    solution = routing.SolveWithParameters(params)
    if solution is None:
        return None

    routes, visited = [], set()
    for v in range(n_vehicles):
        idx = routing.Start(v)
        nodes = []
        while not routing.IsEnd(idx):
            node = manager.IndexToNode(idx)
            if node >= n_depots:
                nodes.append(node - n_depots)
                visited.add(node - n_depots)
            idx = solution.Value(routing.NextVar(idx))
        routes.append({"truck": vehicle_truck[v], "trip": v % trips + 1, "depot": starts[v], "stops": nodes})
    dropped = [k for k in range(len(stops)) if k not in visited]
    return routes, dropped, depot_of_truck


# ------------------------------------------------------------------ fallback heuristic
def _tour_km(km, nodes):
    return sum(km[nodes[i]][nodes[i + 1]] for i in range(len(nodes) - 1))


def _nearest_neighbour(km, depot, members):
    order, here, left = [], depot, list(members)
    while left:
        nxt = min(left, key=lambda m: km[here][m])
        order.append(nxt)
        left.remove(nxt)
        here = nxt
    return order


def _two_opt(km, depot, order, rounds=40):
    best, best_len = order[:], _tour_km(km, [depot, *order, depot])
    for _ in range(rounds):
        improved = False
        for i in range(len(best) - 1):
            for j in range(i + 1, len(best)):
                cand = best[:i] + best[i : j + 1][::-1] + best[j + 1 :]
                length = _tour_km(km, [depot, *cand, depot])
                if length < best_len - 1e-9:
                    best, best_len, improved = cand, length, True
        if not improved:
            break
    return best


def _solve_sweep(km, n_depots, stops, n_trucks, capacity, depot_pts):
    depot = depot_pts[0]
    order = sorted(range(len(stops)), key=lambda k: math.atan2(stops[k]["lat"] - depot[0], stops[k]["lon"] - depot[1]))
    per = math.ceil(len(order) / n_trucks) if order else 0
    groups, load, dropped = [[]], 0.0, []
    for k in order:
        if groups[-1] and (load + stops[k]["load_kg"] > capacity or len(groups[-1]) >= per):
            if len(groups) == n_trucks:
                dropped.append(k)
                continue
            groups.append([])
            load = 0.0
        groups[-1].append(k)
        load += stops[k]["load_kg"]
    routes = []
    for t, g in enumerate(g for g in groups if g):
        nodes = _two_opt(km, 0, _nearest_neighbour(km, 0, [n_depots + k for k in g]))
        routes.append({"truck": t, "trip": 1, "depot": 0, "stops": [n - n_depots for n in nodes]})
    return routes, dropped, [0] * n_trucks


# ------------------------------------------------------------------ public API
def plan_routes(
    forecasts: list[dict],
    threshold_pct: float = 75.0,
    n_trucks: int = 3,
    truck_capacity_kg: float = TRUCK_CAPACITY_KG,
    zone_id: str | None = None,
    risk_threshold: float = 0.5,
    trips_per_truck: int = 1,
    shift_hours: float = 8.0,
    solver_seconds: float = 2.0,
    use_ortools: bool = True,
) -> dict:
    pool, stops = _select(forecasts, threshold_pct, zone_id, risk_threshold)
    depot_pts = [(d["lat"], d["lon"]) for d in DEPOTS]
    n_depots = len(depot_pts)
    # Matrix over depots + every bin in the pool (cached), then index into it.
    pool_pts = [(f["lat"], f["lon"]) for f in pool]
    full_km, distance_source = distance_matrix(depot_pts + pool_pts)
    pos = {f["bin_id"]: n_depots + i for i, f in enumerate(pool)}
    nodes = list(range(n_depots)) + [pos[s["bin_id"]] for s in stops]
    km = [[full_km[a][b] for b in nodes] for a in nodes]

    solver = "sweep"
    result = None
    if use_ortools and HAVE_ORTOOLS and stops:
        result = _solve_ortools(km, n_depots, stops, n_trucks, trips_per_truck, truck_capacity_kg, shift_hours, solver_seconds)
        solver = "or-tools" if result else "sweep"
    if result is None:
        result = _solve_sweep(km, n_depots, stops, n_trucks, truck_capacity_kg, depot_pts)
    routes, dropped, depot_of_truck = result

    trucks = []
    for t in range(n_trucks):
        legs = [r for r in routes if r["truck"] == t and r["stops"]]
        if not legs:
            continue
        depot = depot_of_truck[t]
        stop_rows, path, distance, load, minutes = [], [], 0.0, 0.0, 0.0
        order = 0
        for leg in legs:
            seq = [depot, *[n_depots + k for k in leg["stops"]], depot]
            leg_km = _tour_km(km, seq)
            distance += leg_km
            minutes += leg_km / AVG_SPEED_KMH * 60 + SERVICE_MINUTES_PER_STOP * len(leg["stops"])
            pts = [depot_pts[depot], *[(stops[k]["lat"], stops[k]["lon"]) for k in leg["stops"]], depot_pts[depot]]
            path.extend(route_geometry(pts))
            for k in leg["stops"]:
                order += 1
                load += stops[k]["load_kg"]
                stop_rows.append({"order": order, "trip": leg["trip"], **stops[k]})
        trucks.append(
            {
                "truck_id": t + 1,
                "depot": DEPOTS[depot]["name"],
                "trips": len(legs),
                "stops": stop_rows,
                "distance_km": round(distance, 2),
                "duration_min": round(minutes),
                "load_kg": round(load, 1),
                "utilisation_pct": round(100 * load / (truck_capacity_kg * len(legs)), 1),
                "path": path,
            }
        )

    # Baseline: the same fleet driving a fixed route past every bin in the pool.
    base_km = 0.0
    if pool:
        all_idx = list(range(n_depots, n_depots + len(pool)))
        per = math.ceil(len(all_idx) / n_trucks)
        d0 = depot_pts[0]
        all_idx.sort(key=lambda i: math.atan2(pool[i - n_depots]["lat"] - d0[0], pool[i - n_depots]["lon"] - d0[1]))
        for g in range(0, len(all_idx), per):
            seq = _nearest_neighbour(full_km, 0, all_idx[g : g + per])
            base_km += _tour_km(full_km, [0, *seq, 0])

    total = sum(t["distance_km"] for t in trucks)
    saved = max(base_km - total, 0.0)
    fuel = saved * TRUCK_FUEL_L_PER_KM
    return {
        "forecast_date": forecasts[0]["forecast_date"] if forecasts else None,
        "threshold_pct": threshold_pct,
        "depot": DEPOTS[0],
        "depots": DEPOTS,
        "solver": solver,
        "distance_source": distance_source,
        "trucks": trucks,
        "bins_selected": len(stops),
        "bins_total": len(pool),
        "total_distance_km": round(total, 2),
        "baseline_distance_km": round(base_km, 2),
        "distance_saved_pct": round(100 * saved / base_km, 1) if base_km else 0.0,
        "fuel_saved_l": round(fuel, 1),
        "co2_saved_kg": round(fuel * DIESEL_CO2_KG_PER_L, 1),
        "unassigned_bins": [stops[k]["bin_id"] for k in dropped],
    }
