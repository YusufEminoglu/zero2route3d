"""Emergency evacuation, hazard avoidance, and egress capacity routing engine."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .kinematics import haversine_distance_2d
from .routing_engine import METRES_PER_DEGREE, RouteResult3D, RoutingEngine3D, Waypoint


# An assembly point is often an open area beside the streets, so the way from a point to the street
# network of the route is part of every plan and its length is reported. Beyond this many metres
# nothing on the map says that the straight line can be walked (a river or a railway may lie
# between): such a muster point ranks behind all others and the plan carries a warning. The limit is
# a judgement, not a published value.
OFF_NETWORK_LIMIT_M = 100.0


class EvacuationRoutingError(ValueError):
    """Raised when an evacuation request has no valid destination or route."""


@dataclass
class HazardZone:
    """Geographic hazard polygon or circular danger zone with risk penalty."""

    center_lon: float
    center_lat: float
    radius_m: float
    severity_multiplier: float = 100.0  # Cost multiplier when inside hazard buffer
    hazard_type: str = "Flood / Debris"


@dataclass
class EvacuationPlan:
    """Optimal emergency evacuation route to nearest muster zone."""

    muster_point: Waypoint
    route_result: RouteResult3D
    hazard_clearance_dist_m: float
    egress_time_min: float
    risk_score: float
    # Metres from the origin and from the muster point to the nearest street of the network used.
    origin_off_network_m: float = 0.0
    muster_off_network_m: float = 0.0
    warnings: List[str] = field(default_factory=list)
    # Muster points that rank behind the others because they lie beyond OFF_NETWORK_LIMIT_M.
    ranked_last: List[str] = field(default_factory=list)

    @property
    def off_network_m(self) -> float:
        return max(self.origin_off_network_m, self.muster_off_network_m)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "muster_point": {"name": self.muster_point.name, "lon": self.muster_point.lon, "lat": self.muster_point.lat},
            "distance_km": self.route_result.statistics.total_distance_km,
            "egress_time_min": round(self.egress_time_min, 1),
            "hazard_clearance_dist_m": round(self.hazard_clearance_dist_m, 1),
            "risk_score": round(self.risk_score, 1),
            "origin_off_network_m": round(self.origin_off_network_m, 1),
            "muster_off_network_m": round(self.muster_off_network_m, 1),
            "warnings": list(self.warnings),
        }


class EvacuationRouter:
    """Computes least-risk evacuation routes avoiding dynamic hazards to designated muster points."""

    def __init__(self, routing_engine: RoutingEngine3D) -> None:
        self.engine = routing_engine
        self.hazards: List[HazardZone] = []
        self._streets: Dict[int, List[Tuple[float, float, float, float]]] = {}

    def add_hazard_zone(self, lon: float, lat: float, radius_m: float, hazard_type: str = "Debris") -> None:
        """Register a dynamic hazard zone."""
        if not math.isfinite(float(lon)) or not math.isfinite(float(lat)):
            raise EvacuationRoutingError("Hazard coordinates must be finite numbers.")
        radius = float(radius_m)
        if not math.isfinite(radius) or radius <= 0:
            raise EvacuationRoutingError("Hazard radius must be greater than zero.")
        self.hazards.append(HazardZone(lon, lat, radius, hazard_type=hazard_type))

    def calculate_evacuation_route(
        self,
        origin: Waypoint,
        muster_points: Sequence[Waypoint],
        profile_key: str = "adult",
    ) -> EvacuationPlan:
        """Find the safest evacuation path to the best accessible muster point.

        Muster points farther than ``OFF_NETWORK_LIMIT_M`` from the streets of their route are only
        chosen when no other one can be reached.
        """
        if not muster_points:
            raise EvacuationRoutingError("At least one muster point is required for evacuation routing.")

        self._streets = {}
        ranked_last: List[str] = []
        best_plan: Optional[EvacuationPlan] = None
        best_rank = (True, float("inf"))

        for muster in muster_points:
            res = self.engine.calculate_route([origin, muster], profile_key=profile_key, compute_alternatives=False)
            if not res.coordinates_3d or not res.is_network_matched:
                continue
            origin_off, muster_off = self._off_network_m(origin, muster)
            far = muster_off > OFF_NETWORK_LIMIT_M
            if far:
                ranked_last.append(f"{muster.name or 'Muster point'} ({muster_off:.0f} m)")

            # Evaluate distance to hazards along the computed path
            min_hazard_dist = float("inf")
            risk_penalty = 0.0

            for pt in res.coordinates_3d:
                for h in self.hazards:
                    d = haversine_distance_2d((pt[0], pt[1]), (h.center_lon, h.center_lat))
                    min_hazard_dist = min(min_hazard_dist, d)
                    if d < h.radius_m:
                        risk_penalty += (h.radius_m - d) * h.severity_multiplier

            total_cost = res.statistics.total_duration_min + (risk_penalty / 60.0)

            if best_plan is None or (far, total_cost) < best_rank:
                best_rank = (far, total_cost)
                best_plan = EvacuationPlan(
                    muster_point=muster,
                    route_result=res,
                    hazard_clearance_dist_m=min_hazard_dist if min_hazard_dist != float("inf") else 9999.0,
                    egress_time_min=res.statistics.total_duration_min,
                    risk_score=risk_penalty,
                    origin_off_network_m=origin_off,
                    muster_off_network_m=muster_off,
                )

        if best_plan is None:
            raise EvacuationRoutingError("No connected evacuation route was found to any muster point.")
        best_plan.ranked_last = ranked_last
        for label, metres in (
            (origin.name or "The origin", best_plan.origin_off_network_m),
            (best_plan.muster_point.name or "The muster point", best_plan.muster_off_network_m),
        ):
            if metres > OFF_NETWORK_LIMIT_M:
                best_plan.warnings.append(
                    f"{label} lies {metres:.0f} m from the nearest street of the route. That part is off the "
                    "network and drawn as a straight line: check that it can be walked (river, railway, fence)."
                )
        return best_plan

    def _off_network_m(self, origin: Waypoint, muster: Waypoint) -> Tuple[float, float]:
        """Metres from both points to the nearest street of the connected network their route uses.

        Measured to the street, not to its next node, which can be far along a long street. Street
        fragments the route does not use play no part.
        """
        engine = self.engine
        start, end = (origin.lon, origin.lat), (muster.lon, muster.lat)
        node, _end_node = engine.find_compatible_nodes(start, end)
        component = engine.component_by_node.get(node)
        if component not in self._streets:
            self._streets[component] = [
                (*engine.nodes[u][:2], *engine.nodes[v][:2])
                for u, edges in engine.adj.items()
                if engine.component_by_node.get(u) == component
                for v, _length, _slope, _meta in edges
                if u < v
            ]
        streets = self._streets[component]
        return _distance_to_lines_m(start, streets), _distance_to_lines_m(end, streets)


def _distance_to_lines_m(point: Tuple[float, float], lines: Sequence[Tuple[float, float, float, float]]) -> float:
    """Metres from a (lon, lat) point to the nearest of the straight (lon, lat, lon, lat) lines."""
    ky = METRES_PER_DEGREE
    kx = ky * math.cos(math.radians(point[1]))
    nearest = float("inf")
    for lon1, lat1, lon2, lat2 in lines:
        ax, ay = (lon1 - point[0]) * kx, (lat1 - point[1]) * ky
        dx, dy = (lon2 - lon1) * kx, (lat2 - lat1) * ky
        length2 = dx * dx + dy * dy
        t = max(0.0, min(1.0, -(ax * dx + ay * dy) / length2)) if length2 > 0 else 0.0
        nearest = min(nearest, math.hypot(ax + t * dx, ay + t * dy))
    return nearest
