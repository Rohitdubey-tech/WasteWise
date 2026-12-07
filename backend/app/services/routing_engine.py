"""Road distances and route shapes.

Uses an OSRM server (default: the public demo server) for the road-distance
matrix between depots and bins, and for the drawn route geometry. Bins don't
move, so the full matrix is fetched once and cached on disk. If OSRM can't be
reached (or ROUTING_PROVIDER=straight), distances fall back to straight-line km
x ROAD_DISTANCE_FACTOR and routes are drawn as straight segments.
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import threading
from pathlib import Path

import requests

from app.config import BACKEND_DIR, OSRM_URL, ROAD_DISTANCE_FACTOR, ROUTING_PROVIDER

log = logging.getLogger("wastewise.routing")
CACHE_DIR = BACKEND_DIR / "cache"
MAX_TABLE = 90  # coordinates per OSRM table request (public server limit is 100)
_lock = threading.Lock()
_geometry_cache: dict[str, list] = {}

Point = tuple[float, float]  # (lat, lon)


def haversine_km(a: Point, b: Point) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def _straight_matrix(points: list[Point]) -> list[list[float]]:
    return [[haversine_km(a, b) * ROAD_DISTANCE_FACTOR for b in points] for a in points]


def _coords(points: list[Point]) -> str:
    return ";".join(f"{lon:.6f},{lat:.6f}" for lat, lon in points)


def _osrm_matrix(points: list[Point]) -> list[list[float]]:
    n = len(points)
    half = MAX_TABLE // 2
    blocks = [list(range(i, min(i + half, n))) for i in range(0, n, half)]
    km = [[0.0] * n for _ in range(n)]
    for src in blocks:
        for dst in blocks:
            idx = sorted(set(src) | set(dst))
            pos = {g: i for i, g in enumerate(idx)}
            r = requests.get(
                f"{OSRM_URL}/table/v1/driving/{_coords([points[i] for i in idx])}",
                params={
                    "annotations": "distance",
                    "sources": ";".join(str(pos[i]) for i in src),
                    "destinations": ";".join(str(pos[j]) for j in dst),
                },
                timeout=20,
            )
            r.raise_for_status()
            data = r.json()
            if data.get("code") != "Ok":
                raise RuntimeError(data.get("message", "OSRM error"))
            for a, row in zip(src, data["distances"]):
                for b, meters in zip(dst, row):
                    km[a][b] = (meters if meters is not None else haversine_km(points[a], points[b]) * 1000 * ROAD_DISTANCE_FACTOR) / 1000
    return km


def distance_matrix(points: list[Point]) -> tuple[list[list[float]], str]:
    """km between every pair of points, and the source ("road" or "straight-line")."""
    if ROUTING_PROVIDER != "osrm":
        return _straight_matrix(points), "straight-line"
    key = hashlib.sha1(_coords(points).encode()).hexdigest()[:16]
    path = CACHE_DIR / f"osrm_matrix_{key}.json"
    with _lock:
        if path.exists():
            return json.loads(path.read_text()), "road"
        try:
            km = _osrm_matrix(points)
        except (requests.RequestException, RuntimeError, ValueError, KeyError) as exc:
            log.warning("OSRM matrix unavailable, using straight-line distances: %s", exc)
            return _straight_matrix(points), "straight-line"
        CACHE_DIR.mkdir(exist_ok=True)
        path.write_text(json.dumps(km))
        return km, "road"


def route_geometry(stops: list[Point]) -> list[Point]:
    """Road-following polyline through the stops (falls back to straight segments)."""
    if ROUTING_PROVIDER != "osrm" or len(stops) < 2:
        return stops
    key = _coords(stops)
    if key in _geometry_cache:
        return _geometry_cache[key]
    try:
        r = requests.get(
            f"{OSRM_URL}/route/v1/driving/{key}",
            params={"overview": "full", "geometries": "geojson"},
            timeout=15,
        )
        r.raise_for_status()
        data = r.json()
        line = [(lat, lon) for lon, lat in data["routes"][0]["geometry"]["coordinates"]]
    except (requests.RequestException, KeyError, IndexError, ValueError) as exc:
        log.warning("OSRM route unavailable, drawing straight segments: %s", exc)
        return stops
    if len(_geometry_cache) > 256:
        _geometry_cache.clear()
    _geometry_cache[key] = line
    return line
