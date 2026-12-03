"""Distances on the Earth's surface (used by core and sim)."""

from __future__ import annotations

import math

EARTH_RADIUS_M = 6_371_000.0


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the straight-line distance over the Earth's surface in metres."""
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    half_dphi = (phi2 - phi1) / 2
    half_dlambda = math.radians(lon2 - lon1) / 2
    a = math.sin(half_dphi) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(half_dlambda) ** 2
    # min() protects asin from a value such as 1.0000000000000002.
    return 2 * EARTH_RADIUS_M * math.asin(min(1.0, math.sqrt(a)))
