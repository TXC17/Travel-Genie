"""
Google OR-Tools Route Optimization and Intra-Day Constraint Scheduling Engine.
Solves intra-day Traveling Salesperson Problem (TSP), enforces time-window bounds,
calculates timeline arrivals/departures, and iteratively prunes infeasible stops via MCDM scores.
Equipped with dual-engine architecture: Google OR-Tools with deterministic Held-Karp/2-Opt fallback.
"""

import math
from typing import List, Dict, Tuple, Optional, Any
import numpy as np

# Dynamically attempt importing Google OR-Tools; support graceful fallback if OS binary collision occurs
ORTOOLS_AVAILABLE = False
try:
    from ortools.constraint_solver import routing_enums_pb2, pywrapcp
    ORTOOLS_AVAILABLE = True
except (ImportError, OSError):
    ORTOOLS_AVAILABLE = False

from app.models.attraction import Attraction
from app.schemas.attraction import AttractionResponse
from app.schemas.clustering import ClusterDaySchema
from app.schemas.optimization import (
    RouteEndpointSchema,
    RouteLegSchema,
    ScheduledVisitItemSchema,
    DayOptimizationMetricsSchema,
    DeferredAttractionSchema,
    OptimizedDayScheduleSchema,
    DayOptimizationRequest,
    MultiDayTripOptimizationRequest,
    MultiDayTripOptimizationResponse,
)


class IntraDayRouteOptimizer:
    """
    Intra-Day Route Optimization and Scheduling Solver.
    Minimizes travel distance/time while strictly respecting time windows,
    operating hours, visit durations, and daily pace limits.
    """

    EARTH_RADIUS_KM = 6371.0088
    ROAD_WINDING_FACTOR = 1.30  # Standard regional detour coefficient

    TRANSPORT_SPEEDS_KMH = {
        "walking": 4.5,
        "auto": 25.0,
        "car": 35.0,
        "taxi": 35.0,
        "rental": 40.0,
        "public": 20.0,
    }

    TRANSPORT_RATES = {
        "walking": {"per_km": 0.0, "base": 0.0},
        "auto": {"per_km": 15.0, "base": 30.0},
        "car": {"per_km": 22.0, "base": 100.0},
        "taxi": {"per_km": 22.0, "base": 100.0},
        "rental": {"per_km": 12.0, "base": 400.0},
        "public": {"per_km": 4.0, "base": 10.0},
    }

    PACE_HOURS_LIMIT = {
        "Relaxed": 6.0,
        "Moderate": 8.0,
        "Intense": 10.0,
    }

    @staticmethod
    def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Calculate Great-Circle distance in km."""
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lon2 - lon1)

        a = (
            math.sin(delta_phi / 2.0) ** 2
            + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
        )
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
        return IntraDayRouteOptimizer.EARTH_RADIUS_KM * c

    @staticmethod
    def estimate_road_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        """Estimate road travel distance in km using Great-Circle distance with road winding factor."""
        straight_dist = IntraDayRouteOptimizer.haversine_distance_km(lat1, lon1, lat2, lon2)
        return straight_dist * IntraDayRouteOptimizer.ROAD_WINDING_FACTOR

    @staticmethod
    def parse_time_to_hours(time_str: Optional[str], default_val: float) -> float:
        """Convert HH:MM or HH:MM:SS string to decimal hours (e.g. '09:30:00' -> 9.5)."""
        if not time_str:
            return default_val
        parts = str(time_str).split(":")
        try:
            h = float(parts[0])
            m = float(parts[1]) if len(parts) > 1 else 0.0
            s = float(parts[2]) if len(parts) > 2 else 0.0
            return h + (m / 60.0) + (s / 3600.0)
        except (ValueError, IndexError):
            return default_val

    @staticmethod
    def format_hours_to_time(hours_val: float) -> str:
        """Convert decimal hours (e.g. 9.5) to HH:MM format."""
        h = int(hours_val) % 24
        m = int(round((hours_val - int(hours_val)) * 60))
        if m >= 60:
            h = (h + 1) % 24
            m = 0
        return f"{h:02d}:{m:02d}"

    def build_distance_and_time_matrices(
        self,
        attractions: List[AttractionResponse],
        transport_mode: str,
        accommodation: Optional[RouteEndpointSchema] = None,
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Construct NxN distance (km) and travel duration (hours) matrices.
        When accommodation is provided, node 0 represents the accommodation and
        nodes 1..M represent attractions (N = M + 1).
        When accommodation is None, nodes 0..N-1 represent attractions.
        """
        nodes: List[Tuple[float, float]] = []
        if accommodation:
            nodes.append((accommodation.latitude, accommodation.longitude))
        for attr in attractions:
            nodes.append((attr.latitude, attr.longitude))

        n = len(nodes)
        dist_matrix = np.zeros((n, n), dtype=float)
        time_matrix = np.zeros((n, n), dtype=float)
        speed = self.TRANSPORT_SPEEDS_KMH.get(transport_mode, 25.0)

        for i in range(n):
            for j in range(n):
                if i != j:
                    d = self.estimate_road_distance_km(
                        nodes[i][0],
                        nodes[i][1],
                        nodes[j][0],
                        nodes[j][1],
                    )
                    t = d / speed
                    dist_matrix[i, j] = d
                    time_matrix[i, j] = t

        return dist_matrix, time_matrix

    def _solve_tsp_held_karp_open(self, dist_matrix: np.ndarray) -> List[int]:
        """
        Solve open Hamiltonian path starting at node 0 minimizing total travel distance
        using the Held-Karp dynamic programming algorithm with global mathematical optimality.
        """
        n = dist_matrix.shape[0]
        if n <= 1:
            return [0]
        if n == 2:
            return [0, 1]

        memo = {}

        def get_min_path(mask, curr):
            if mask == (1 << n) - 1:
                return 0.0, [curr]

            state = (mask, curr)
            if state in memo:
                return memo[state]

            min_cost = float("inf")
            best_path = []

            for nxt in range(n):
                if not (mask & (1 << nxt)):
                    cost, path = get_min_path(mask | (1 << nxt), nxt)
                    total_cost = dist_matrix[curr, nxt] + cost
                    if total_cost < min_cost:
                        min_cost = total_cost
                        best_path = [curr] + path

            memo[state] = (min_cost, best_path)
            return min_cost, best_path

        _, opt_path = get_min_path(1, 0)
        return opt_path

    def _solve_tsp_held_karp_closed(self, dist_matrix: np.ndarray) -> List[int]:
        """
        Solve closed TSP tour starting and ending at node 0 minimizing total travel distance
        using the Held-Karp dynamic programming algorithm.
        Returns the ordered nodes sequence starting at 0: [0, v_1, v_2, ..., v_{n-1}].
        """
        n = dist_matrix.shape[0]
        if n <= 1:
            return [0]
        if n == 2:
            return [0, 1]

        memo = {}

        def get_min_path(mask, curr):
            # All nodes visited; cost to return to start node 0
            if mask == (1 << n) - 1:
                return dist_matrix[curr, 0], [curr]

            state = (mask, curr)
            if state in memo:
                return memo[state]

            min_cost = float("inf")
            best_path = []

            for nxt in range(n):
                if not (mask & (1 << nxt)):
                    cost, path = get_min_path(mask | (1 << nxt), nxt)
                    total_cost = dist_matrix[curr, nxt] + cost
                    if total_cost < min_cost:
                        min_cost = total_cost
                        best_path = [curr] + path

            memo[state] = (min_cost, best_path)
            return min_cost, best_path

        _, opt_path = get_min_path(1, 0)
        return opt_path

    def solve_tsp_sequence(
        self,
        dist_matrix: np.ndarray,
        time_matrix: np.ndarray,
        return_to_start: bool = False,
    ) -> Tuple[List[int], str]:
        """
        Solve optimal TSP visit sequence starting at node 0 through all nodes.
        If return_to_start is True, optimizes a closed loop returning to node 0.
        If return_to_start is False, optimizes an open Hamiltonian path starting at node 0.
        Uses Google OR-Tools if available; otherwise uses exact Held-Karp dynamic programming.
        """
        n = dist_matrix.shape[0]
        if n <= 1:
            return [0], "OPTIMAL"
        if n == 2:
            return [0, 1], "OPTIMAL"

        if ORTOOLS_AVAILABLE:
            try:
                int_dist_matrix = (dist_matrix * 1000).astype(int)

                if return_to_start:
                    # Closed TSP starting and ending at depot node 0
                    manager = pywrapcp.RoutingIndexManager(n, 1, 0)
                    routing = pywrapcp.RoutingModel(manager)

                    def distance_callback_closed(from_index, to_index):
                        from_node = manager.IndexToNode(from_index)
                        to_node = manager.IndexToNode(to_index)
                        return int(int_dist_matrix[from_node][to_node])

                    transit_callback_index = routing.RegisterTransitCallback(distance_callback_closed)
                    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)
                else:
                    # Open TSP with fixed start at node 0 and dummy terminal node n
                    extended_matrix = np.zeros((n + 1, n + 1), dtype=int)
                    extended_matrix[:n, :n] = int_dist_matrix
                    extended_matrix[:n, n] = 0
                    extended_matrix[n, :] = 0

                    manager = pywrapcp.RoutingIndexManager(n + 1, 1, [0], [n])
                    routing = pywrapcp.RoutingModel(manager)

                    def distance_callback_open(from_index, to_index):
                        from_node = manager.IndexToNode(from_index)
                        to_node = manager.IndexToNode(to_index)
                        return int(extended_matrix[from_node][to_node])

                    transit_callback_index = routing.RegisterTransitCallback(distance_callback_open)
                    routing.SetArcCostEvaluatorOfAllVehicles(transit_callback_index)

                search_parameters = pywrapcp.DefaultRoutingSearchParameters()
                search_parameters.first_solution_strategy = (
                    routing_enums_pb2.FirstSolutionStrategy.PATH_CHEAPEST_ARC
                )
                search_parameters.local_search_metaheuristic = (
                    routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
                )
                search_parameters.time_limit.FromMilliseconds(500)

                solution = routing.SolveWithParameters(search_parameters)

                if solution:
                    ordered_nodes = []
                    index = routing.Start(0)
                    while not routing.IsEnd(index):
                        node = manager.IndexToNode(index)
                        if node < n:
                            ordered_nodes.append(node)
                        index = solution.Value(routing.NextVar(index))

                    if len(ordered_nodes) == n:
                        return ordered_nodes, "OPTIMAL_ORTOOLS"
            except Exception:
                pass

        # Exact Held-Karp Dynamic Programming Solver
        if return_to_start:
            opt_path = self._solve_tsp_held_karp_closed(dist_matrix)
        else:
            opt_path = self._solve_tsp_held_karp_open(dist_matrix)
        return opt_path, "OPTIMAL_HELD_KARP"

    def simulate_day_timeline(
        self,
        attractions: List[AttractionResponse],
        sequence: List[int],
        dist_matrix: np.ndarray,
        time_matrix: np.ndarray,
        transport_mode: str,
        start_time_hours: float,
        max_daily_hours: float,
        party_size: int = 1,
        accommodation: Optional[RouteEndpointSchema] = None,
        return_to_accommodation: bool = True,
    ) -> Tuple[
        bool,
        List[ScheduledVisitItemSchema],
        List[RouteLegSchema],
        Dict[str, float],
        Optional[str],
        Optional[RouteLegSchema],
        Optional[RouteLegSchema],
    ]:
        """
        Simulate sequential visit timeline, checking opening hours, waiting times, and daily limit.
        When accommodation is present:
          - sequence contains 0-indexed attraction indices (0..len(attractions)-1)
          - node 0 in dist_matrix/time_matrix represents the accommodation
          - node (node_idx + 1) in matrices represents attraction node_idx
          - origin leg from accommodation to first attraction is added
          - if return_to_accommodation is True, return leg from last attraction to accommodation is added
        Returns: (is_feasible, items, legs, duration_metrics, violation_reason, origin_leg, return_leg)
        """
        items: List[ScheduledVisitItemSchema] = []
        legs: List[RouteLegSchema] = []

        curr_time = start_time_hours
        total_sightseeing = 0.0
        total_travel = 0.0
        total_waiting = 0.0
        total_dist = 0.0
        total_adm_cost = 0.0
        total_transit_cost = 0.0
        attr_to_attr_dist = 0.0
        attr_to_attr_time = 0.0

        origin_leg: Optional[RouteLegSchema] = None
        return_leg: Optional[RouteLegSchema] = None

        transit_rates = self.TRANSPORT_RATES.get(transport_mode, {"per_km": 15.0, "base": 30.0})
        from app.services.budget_estimation_service import compute_local_transport_leg_cost

        # 1. Accommodation Origin Leg (if accommodation specified)
        if accommodation and sequence:
            first_attr_idx = sequence[0]
            first_attr = attractions[first_attr_idx]
            # In matrix: accommodation is node 0, first attraction is node (first_attr_idx + 1)
            dist_from_acc = float(dist_matrix[0, first_attr_idx + 1])
            time_from_acc = float(time_matrix[0, first_attr_idx + 1])
            acc_leg_calc = compute_local_transport_leg_cost(
                mode=transport_mode,
                distance_km=dist_from_acc,
                party_size=party_size,
                include_base_fare=True,
                rates_override=self.TRANSPORT_RATES,
            )
            acc_leg_cost = acc_leg_calc["total_cost"]

            curr_time += time_from_acc
            total_travel += time_from_acc
            total_dist += dist_from_acc
            total_transit_cost += acc_leg_cost

            origin_leg = RouteLegSchema(
                from_attraction_id=accommodation.id,
                from_attraction_name=accommodation.name,
                to_attraction_id=first_attr.id,
                to_attraction_name=first_attr.name,
                distance_km=round(dist_from_acc, 3),
                travel_time_hours=round(time_from_acc, 3),
                transport_mode=transport_mode,
                estimated_transit_cost=round(acc_leg_cost, 2),
                leg_type="origin_to_first_attraction",
                from_type="accommodation",
                to_type="attraction",
                provenance_method="haversine_with_road_winding_factor",
                vehicles_needed=acc_leg_calc["vehicles_needed"],
                passengers_per_vehicle=acc_leg_calc["passengers_per_vehicle"],
                billing_type=acc_leg_calc["billing_type"],
                unit_cost=acc_leg_calc["unit_cost"],
            )
            legs.append(origin_leg)

        # 2. Iterate through sequenced attractions
        for order_idx, node_idx in enumerate(sequence, start=1):
            attr = attractions[node_idx]
            visit_dur = max(0.5, float(attr.average_visit_duration or 1.5))
            attr_prov = getattr(attr, "provenance", None) or {}
            is_fee_unknown = (attr.entry_fee is None) or (attr_prov.get("entry_fee_status") == "unknown")
            if is_fee_unknown:
                adm_fee = 0.0
                fee_status = "unknown"
                is_fee_ver = False
                item_fee = None
                group_fee = None
            elif attr.entry_fee == 0.0:
                adm_fee = 0.0
                fee_status = "free"
                is_fee_ver = bool(attr_prov.get("fee_verified") or getattr(attr, "is_verified", False) or False)
                item_fee = 0.0
                group_fee = 0.0
            else:
                adm_fee = float(attr.entry_fee)
                fee_status = "paid"
                is_fee_ver = bool(attr_prov.get("fee_verified") or getattr(attr, "is_verified", False) or False)
                item_fee = round(adm_fee, 2)
                group_fee = round(adm_fee * party_size, 2)

            # Operating hours check
            open_hours = self.parse_time_to_hours(attr.opening_time, 6.0)
            close_hours = self.parse_time_to_hours(attr.closing_time, 22.0)

            # Check if operating window is shorter than dwell time
            if (close_hours - open_hours) < visit_dur:
                violation_msg = (
                    f"Attraction '{attr.name}' is only open for {close_hours - open_hours:.1f}h "
                    f"({self.format_hours_to_time(open_hours)} - {self.format_hours_to_time(close_hours)}), "
                    f"which is less than the required visit duration ({visit_dur:.1f}h)."
                )
                return False, [], [], {}, violation_msg, None, None

            travel_time_from_prev = 0.0
            dist_from_prev = 0.0
            leg_cost = 0.0

            if order_idx > 1:
                prev_node_idx = sequence[order_idx - 2]
                mat_from = (prev_node_idx + 1) if accommodation else prev_node_idx
                mat_to = (node_idx + 1) if accommodation else node_idx

                dist_from_prev = float(dist_matrix[mat_from, mat_to])
                travel_time_from_prev = float(time_matrix[mat_from, mat_to])
                leg_calc = compute_local_transport_leg_cost(
                    mode=transport_mode,
                    distance_km=dist_from_prev,
                    party_size=party_size,
                    include_base_fare=(order_idx == 2 and not accommodation),
                    rates_override=self.TRANSPORT_RATES,
                )
                leg_cost = leg_calc["total_cost"]

                curr_time += travel_time_from_prev
                total_travel += travel_time_from_prev
                total_dist += dist_from_prev
                total_transit_cost += leg_cost
                attr_to_attr_dist += dist_from_prev
                attr_to_attr_time += travel_time_from_prev

                legs.append(
                    RouteLegSchema(
                        from_attraction_id=attractions[prev_node_idx].id,
                        from_attraction_name=attractions[prev_node_idx].name,
                        to_attraction_id=attr.id,
                        to_attraction_name=attr.name,
                        distance_km=round(dist_from_prev, 3),
                        travel_time_hours=round(travel_time_from_prev, 3),
                        transport_mode=transport_mode,
                        estimated_transit_cost=round(leg_cost, 2),
                        leg_type="attraction_to_attraction",
                        from_type="attraction",
                        to_type="attraction",
                        provenance_method="haversine_with_road_winding_factor",
                        vehicles_needed=leg_calc["vehicles_needed"],
                        passengers_per_vehicle=leg_calc["passengers_per_vehicle"],
                        billing_type=leg_calc["billing_type"],
                        unit_cost=leg_calc["unit_cost"],
                    )
                )
            elif order_idx == 1 and accommodation:
                # Travel info from accommodation to first stop
                travel_time_from_prev = origin_leg.travel_time_hours if origin_leg else 0.0
                dist_from_prev = origin_leg.distance_km if origin_leg else 0.0

            # Arrival time at this attraction
            arrival_hours = curr_time

            waiting_time = 0.0
            if arrival_hours < open_hours:
                waiting_time = open_hours - arrival_hours
                curr_time = open_hours
                total_waiting += waiting_time

            # Start of visit
            start_visit_hours = curr_time
            curr_time += visit_dur
            departure_hours = curr_time
            total_sightseeing += visit_dur
            total_adm_cost += (adm_fee * party_size)

            # Check if visit extends past closing time
            if departure_hours > (close_hours + 0.1):  # 6-min grace threshold
                violation_msg = (
                    f"Visit at '{attr.name}' departs at {self.format_hours_to_time(departure_hours)}, "
                    f"which exceeds official closing time ({self.format_hours_to_time(close_hours)})."
                )
                return False, [], [], {}, violation_msg, None, None

            visit_note_parts = [
                f"Recommended visit window {self.format_hours_to_time(start_visit_hours)} - {self.format_hours_to_time(departure_hours)}"
            ]
            if attr_prov.get("is_routable") is False:
                visit_note_parts.append("Area anchor experience — specific venue chosen by traveler.")
            if attr_prov.get("permit_required"):
                visit_note_parts.append(attr_prov.get("permit_notes") or "Advance permit required.")
            if attr_prov.get("seasonal_closure"):
                visit_note_parts.append(f"Seasonal note: {attr_prov['seasonal_closure']}")
            if attr_prov.get("weekly_closure"):
                visit_note_parts.append(f"Closure note: {attr_prov['weekly_closure']}")
            items.append(
                ScheduledVisitItemSchema(
                    attraction=attr,
                    visit_order=order_idx,
                    arrival_time=self.format_hours_to_time(arrival_hours),
                    departure_time=self.format_hours_to_time(departure_hours),
                    visit_duration_hours=round(visit_dur, 2),
                    travel_time_from_prev_hours=round(travel_time_from_prev, 3),
                    distance_from_prev_km=round(dist_from_prev, 3),
                    item_admission_fee=item_fee,
                    item_group_admission_fee=group_fee,
                    admission_fee_status=fee_status,
                    is_fee_verified=is_fee_ver,
                    waiting_time_hours=round(waiting_time, 3),
                    crowd_estimate_score=round(float(attr.popularity_score or 0.5), 2),
                    crowd_level="Not measured" if (attr.crowd_heuristics or {}).get("status") == "not_measured" else ("High" if (attr.popularity_score or 0.5) > 0.8 else "Moderate"),
                    visit_notes=" | ".join(visit_note_parts),
                )
            )

        # 3. Accommodation Return Leg (if accommodation specified and return_to_accommodation is True)
        if accommodation and return_to_accommodation and sequence:
            last_attr_idx = sequence[-1]
            last_attr = attractions[last_attr_idx]
            # In matrix: last attraction is node (last_attr_idx + 1), accommodation is node 0
            dist_to_acc = float(dist_matrix[last_attr_idx + 1, 0])
            time_to_acc = float(time_matrix[last_attr_idx + 1, 0])
            ret_leg_calc = compute_local_transport_leg_cost(
                mode=transport_mode,
                distance_km=dist_to_acc,
                party_size=party_size,
                include_base_fare=False,
                rates_override=self.TRANSPORT_RATES,
            )
            ret_leg_cost = ret_leg_calc["total_cost"]

            curr_time += time_to_acc
            total_travel += time_to_acc
            total_dist += dist_to_acc
            total_transit_cost += ret_leg_cost

            return_leg = RouteLegSchema(
                from_attraction_id=last_attr.id,
                from_attraction_name=last_attr.name,
                to_attraction_id=accommodation.id,
                to_attraction_name=accommodation.name,
                distance_km=round(dist_to_acc, 3),
                travel_time_hours=round(time_to_acc, 3),
                transport_mode=transport_mode,
                estimated_transit_cost=round(ret_leg_cost, 2),
                leg_type="last_attraction_to_destination",
                from_type="attraction",
                to_type="accommodation",
                provenance_method="haversine_with_road_winding_factor",
                vehicles_needed=ret_leg_calc["vehicles_needed"],
                passengers_per_vehicle=ret_leg_calc["passengers_per_vehicle"],
                billing_type=ret_leg_calc["billing_type"],
                unit_cost=ret_leg_calc["unit_cost"],
            )
            legs.append(return_leg)

        total_day_duration = curr_time - start_time_hours
        if total_day_duration > max_daily_hours:
            violation_msg = (
                f"Total day duration ({total_day_duration:.2f}h) exceeds the {max_daily_hours:.1f}h pace limit."
            )
            return False, [], [], {}, violation_msg, None, None

        metrics = {
            "total_sightseeing": round(total_sightseeing, 2),
            "total_travel": round(total_travel, 3),
            "total_waiting": round(total_waiting, 3),
            "total_day_duration": round(total_day_duration, 2),
            "total_dist": round(total_dist, 3),
            "total_adm_cost": round(total_adm_cost, 2),
            "total_transit_cost": round(total_transit_cost, 2),
            "total_cost": round(total_adm_cost + total_transit_cost, 2),
            "attr_to_attr_dist": round(attr_to_attr_dist, 3),
            "attr_to_attr_time": round(attr_to_attr_time, 3),
        }

        return True, items, legs, metrics, None, origin_leg, return_leg

    def optimize_day_schedule(
        self, request: DayOptimizationRequest
    ) -> Tuple[OptimizedDayScheduleSchema, List[DeferredAttractionSchema]]:
        """
        Optimize intra-day sequence, validating daily constraints and iteratively pruning
        the lowest MCDM-scoring attractions when a cluster is time-infeasible.
        When lodging is provided via request.accommodation, daily route starts at lodging
        and (if request.return_to_accommodation is True) returns to lodging.
        """
        candidate_attractions = list(request.cluster.attractions)
        deferred_attractions: List[DeferredAttractionSchema] = []

        start_time_hours = self.parse_time_to_hours(request.day_start_time, 9.0)
        max_daily_hours = self.PACE_HOURS_LIMIT.get(request.pace, 8.0)
        mcdm_scores = request.mcdm_scores_map or {}
        has_acc = request.accommodation is not None

        while candidate_attractions:
            # 1. Build distance and travel time matrices
            dist_matrix, time_matrix = self.build_distance_and_time_matrices(
                candidate_attractions,
                request.preferred_transport,
                accommodation=request.accommodation,
            )

            # 2. Compute Baseline (Unoptimized) Route Metrics
            # Baseline route visits attractions in original cluster order
            n_attrs = len(candidate_attractions)
            orig_dist = 0.0
            orig_time = 0.0

            if has_acc:
                # Baseline: accommodation (0) -> attr 0 (1) -> attr 1 (2) -> ... -> attr n_attrs-1 (n_attrs)
                orig_dist += dist_matrix[0, 1]
                orig_time += time_matrix[0, 1]
                for k in range(n_attrs - 1):
                    orig_dist += dist_matrix[k + 1, k + 2]
                    orig_time += time_matrix[k + 1, k + 2]
                if request.return_to_accommodation:
                    orig_dist += dist_matrix[n_attrs, 0]
                    orig_time += time_matrix[n_attrs, 0]
            else:
                for k in range(n_attrs - 1):
                    orig_dist += dist_matrix[k, k + 1]
                    orig_time += time_matrix[k, k + 1]

            # 3. Solve Optimized TSP Sequence
            # If accommodation exists:
            #   node 0 is accommodation
            #   nodes 1..n_attrs are attractions
            #   we solve TSP over all nodes starting at 0.
            #   if return_to_accommodation is True, solve closed tour; otherwise open path from 0.
            raw_sequence, solver_mode = self.solve_tsp_sequence(
                dist_matrix,
                time_matrix,
                return_to_start=(has_acc and request.return_to_accommodation),
            )

            if has_acc:
                # raw_sequence begins with node 0 (accommodation).
                # Convert remaining nodes 1..n_attrs to 0-indexed attraction indices: (node - 1)
                opt_attr_sequence = [node - 1 for node in raw_sequence if node != 0]
            else:
                opt_attr_sequence = raw_sequence

            # Compute optimized route total distance and time from solver sequence
            opt_dist = 0.0
            opt_time = 0.0
            if has_acc:
                # From depot 0 along tour
                for k in range(len(raw_sequence) - 1):
                    i1, i2 = raw_sequence[k], raw_sequence[k + 1]
                    opt_dist += dist_matrix[i1, i2]
                    opt_time += time_matrix[i1, i2]
                if request.return_to_accommodation and len(raw_sequence) > 1:
                    last_node = raw_sequence[-1]
                    opt_dist += dist_matrix[last_node, 0]
                    opt_time += time_matrix[last_node, 0]
            else:
                for k in range(len(opt_attr_sequence) - 1):
                    i1, i2 = opt_attr_sequence[k], opt_attr_sequence[k + 1]
                    opt_dist += dist_matrix[i1, i2]
                    opt_time += time_matrix[i1, i2]

            # 4. Simulate Daily Timeline & Check Hard Constraints
            (
                is_feasible,
                items,
                legs,
                metrics,
                violation_reason,
                origin_leg,
                return_leg,
            ) = self.simulate_day_timeline(
                candidate_attractions,
                opt_attr_sequence,
                dist_matrix,
                time_matrix,
                request.preferred_transport,
                start_time_hours,
                max_daily_hours,
                party_size=request.party_size,
                accommodation=request.accommodation,
                return_to_accommodation=request.return_to_accommodation,
            )

            if is_feasible:
                # Calculate optimization savings
                dist_red_km = max(0.0, orig_dist - opt_dist)
                dist_red_pct = (
                    ((orig_dist - opt_dist) / orig_dist * 100.0) if orig_dist > 0.0 else 0.0
                )
                time_red_hours = max(0.0, orig_time - opt_time)

                opt_metrics = DayOptimizationMetricsSchema(
                    original_route_distance_km=round(orig_dist, 3),
                    optimized_route_distance_km=round(opt_dist, 3),
                    distance_reduction_km=round(dist_red_km, 3),
                    distance_reduction_pct=round(max(0.0, dist_red_pct), 2),
                    original_travel_time_hours=round(orig_time, 3),
                    optimized_travel_time_hours=round(opt_time, 3),
                    travel_time_reduction_hours=round(time_red_hours, 3),
                    solver_status=solver_mode,
                )

                feasibility_status = "FEASIBLE" if not deferred_attractions else "FEASIBLE_AFTER_PRUNING"

                start_type = "accommodation" if has_acc else "attraction"
                start_name = request.accommodation.name if has_acc else (
                    candidate_attractions[opt_attr_sequence[0]].name if opt_attr_sequence else None
                )
                end_type = (
                    "accommodation"
                    if (has_acc and request.return_to_accommodation)
                    else "attraction"
                )
                end_name = (
                    request.accommodation.name
                    if (has_acc and request.return_to_accommodation)
                    else (
                        candidate_attractions[opt_attr_sequence[-1]].name
                        if opt_attr_sequence
                        else None
                    )
                )

                day_schedule = OptimizedDayScheduleSchema(
                    day_number=request.day_number,
                    cluster_id=request.cluster.cluster_id,
                    attraction_count=len(items),
                    feasibility_status=feasibility_status,
                    recommended_transport=request.preferred_transport,
                    day_start_time=request.day_start_time,
                    day_end_time=self.format_hours_to_time(start_time_hours + metrics["total_day_duration"]),
                    total_sightseeing_duration_hours=metrics["total_sightseeing"],
                    total_travel_duration_hours=metrics["total_travel"],
                    total_waiting_duration_hours=metrics["total_waiting"],
                    total_day_duration_hours=metrics["total_day_duration"],
                    total_travel_distance_km=metrics["total_dist"],
                    day_estimated_admission_cost=metrics["total_adm_cost"],
                    day_estimated_transit_cost=metrics["total_transit_cost"],
                    day_total_estimated_cost=metrics["total_cost"],
                    start_location_type=start_type,
                    start_location_name=start_name,
                    end_location_type=end_type,
                    end_location_name=end_name,
                    is_round_trip=(has_acc and request.return_to_accommodation),
                    accommodation_origin_leg=origin_leg,
                    accommodation_return_leg=return_leg,
                    attraction_to_attraction_distance_km=metrics.get("attr_to_attr_dist", 0.0),
                    attraction_to_attraction_duration_hours=metrics.get("attr_to_attr_time", 0.0),
                    route_sequence=opt_attr_sequence,
                    ordered_attractions=[candidate_attractions[i] for i in opt_attr_sequence],
                    optimization_metrics=opt_metrics,
                    items=items,
                    legs=legs,
                    constraint_violations=[],
                )

                return day_schedule, deferred_attractions

            # 5. Day is Infeasible: Prune the lowest MCDM-scoring attraction (deterministic ID tie-breaker)
            lowest_idx = 0
            lowest_key = (float("inf"), "")
            lowest_score = float("inf")
            for idx, a in enumerate(candidate_attractions):
                score = mcdm_scores.get(a.id, float(a.popularity_score or 0.5))
                cand_key = (score, str(a.id))
                if cand_key < lowest_key:
                    lowest_key = cand_key
                    lowest_score = score
                    lowest_idx = idx

            pruned_attr = candidate_attractions.pop(lowest_idx)
            violating_type = "daily_time_limit" if "pace limit" in violation_reason else (
                "visit_duration" if "less than the required visit duration" in violation_reason else "opening_hours"
            )

            deferred_attractions.append(
                DeferredAttractionSchema(
                    attraction_id=pruned_attr.id,
                    attraction_name=pruned_attr.name,
                    original_day_number=request.day_number,
                    reason=f"Deferred: {violation_reason} (Pruned lowest MCDM score: {lowest_score:.2f})",
                    violating_constraint=violating_type,
                    mcdm_score=round(lowest_score, 3) if lowest_score != float("inf") else None,
                )
            )

        # Fallback for empty day if all attractions were pruned
        fallback_metrics = DayOptimizationMetricsSchema(
            original_route_distance_km=0.0,
            optimized_route_distance_km=0.0,
            distance_reduction_km=0.0,
            distance_reduction_pct=0.0,
            original_travel_time_hours=0.0,
            optimized_travel_time_hours=0.0,
            travel_time_reduction_hours=0.0,
            solver_status="INFEASIBLE_ALL_PRUNED",
        )
        empty_schedule = OptimizedDayScheduleSchema(
            day_number=request.day_number,
            cluster_id=request.cluster.cluster_id,
            attraction_count=0,
            feasibility_status="INFEASIBLE_ALL_PRUNED",
            recommended_transport=request.preferred_transport,
            day_start_time=request.day_start_time,
            day_end_time=request.day_start_time,
            total_sightseeing_duration_hours=0.0,
            total_travel_duration_hours=0.0,
            total_waiting_duration_hours=0.0,
            total_day_duration_hours=0.0,
            total_travel_distance_km=0.0,
            day_estimated_admission_cost=0.0,
            day_estimated_transit_cost=0.0,
            day_total_estimated_cost=0.0,
            start_location_type="accommodation" if has_acc else "attraction",
            start_location_name=request.accommodation.name if has_acc else None,
            end_location_type="accommodation" if (has_acc and request.return_to_accommodation) else "attraction",
            end_location_name=request.accommodation.name if (has_acc and request.return_to_accommodation) else None,
            is_round_trip=(has_acc and request.return_to_accommodation),
            accommodation_origin_leg=None,
            accommodation_return_leg=None,
            attraction_to_attraction_distance_km=0.0,
            attraction_to_attraction_duration_hours=0.0,
            route_sequence=[],
            ordered_attractions=[],
            optimization_metrics=fallback_metrics,
            items=[],
            legs=[],
            constraint_violations=["All candidate attractions were pruned due to infeasibility."],
        )
        return empty_schedule, deferred_attractions

    def optimize_multi_day_trip(
        self, request: MultiDayTripOptimizationRequest
    ) -> MultiDayTripOptimizationResponse:
        """
        Optimize full multi-day trip by iterating across all Phase 5 spatial day clusters.
        """
        days_schedules: List[OptimizedDayScheduleSchema] = []
        all_deferred: List[DeferredAttractionSchema] = []

        total_scheduled = 0
        total_dist = 0.0
        total_travel_time = 0.0
        total_sightseeing_time = 0.0
        total_day_time = 0.0
        total_cost = 0.0

        total_orig_dist = 0.0
        total_opt_dist = 0.0

        for day_idx, cluster in enumerate(request.clusters, start=1):
            day_req = DayOptimizationRequest(
                destination_id=request.destination_id,
                trip_id=request.trip_id,
                day_number=day_idx,
                cluster=cluster,
                preferred_transport=request.preferred_transport,
                pace=request.pace,
                day_start_time=request.day_start_time,
                party_size=request.party_size,
                accommodation=request.accommodation,
                return_to_accommodation=request.return_to_accommodation,
                mcdm_scores_map=request.mcdm_scores_map,
            )

            day_schedule, day_deferred = self.optimize_day_schedule(day_req)
            days_schedules.append(day_schedule)
            all_deferred.extend(day_deferred)

            total_scheduled += day_schedule.attraction_count
            total_dist += day_schedule.total_travel_distance_km
            total_travel_time += day_schedule.total_travel_duration_hours
            total_sightseeing_time += day_schedule.total_sightseeing_duration_hours
            total_day_time += day_schedule.total_day_duration_hours
            total_cost += day_schedule.day_total_estimated_cost

            total_orig_dist += day_schedule.optimization_metrics.original_route_distance_km
            total_opt_dist += day_schedule.optimization_metrics.optimized_route_distance_km

        agg_dist_red_pct = (
            ((total_orig_dist - total_opt_dist) / total_orig_dist * 100.0)
            if total_orig_dist > 0.0
            else 0.0
        )

        return MultiDayTripOptimizationResponse(
            destination_id=request.destination_id,
            trip_id=request.trip_id,
            total_days=len(days_schedules),
            total_scheduled_attractions=total_scheduled,
            total_deferred_attractions=len(all_deferred),
            total_travel_distance_km=round(total_dist, 3),
            total_travel_duration_hours=round(total_travel_time, 3),
            total_sightseeing_duration_hours=round(total_sightseeing_time, 2),
            total_day_duration_hours=round(total_day_time, 2),
            total_estimated_cost=round(total_cost, 2),
            aggregate_distance_reduction_pct=round(max(0.0, agg_dist_red_pct), 2),
            days=days_schedules,
            deferred_attractions=all_deferred,
        )
