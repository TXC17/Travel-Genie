"""
Route Optimization and Constraint Scheduling Pydantic Schemas.
Defines waypoint visit schedules, travel legs, optimization savings metrics,
and deferred attraction records with explicit provenance and feasibility metadata.
"""

from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import List, Optional, Dict, Any
from app.schemas.attraction import AttractionResponse
from app.schemas.clustering import ClusterDaySchema
from app.core.money import MAX_SAFE_BUDGET_INR, MIN_TRIP_BUDGET_INR, validate_budget_amount


class RouteEndpointSchema(BaseModel):
    id: str
    name: str
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    endpoint_type: str = Field(default="accommodation", description="accommodation, attraction, or transport_hub")

    model_config = ConfigDict(from_attributes=True)


class RouteLegSchema(BaseModel):
    from_attraction_id: str
    from_attraction_name: str
    to_attraction_id: str
    to_attraction_name: str
    distance_km: float
    travel_time_hours: float
    transport_mode: str
    estimated_transit_cost: float
    leg_type: str = Field(
        default="attraction_to_attraction",
        description="origin_to_first_attraction, attraction_to_attraction, or last_attraction_to_destination",
    )
    from_type: str = Field(default="attraction", description="accommodation or attraction")
    to_type: str = Field(default="attraction", description="accommodation or attraction")
    provenance_method: str = "haversine_with_road_winding_factor"
    provenance_classification: str = "computed_estimate"
    vehicles_needed: int = 1
    passengers_per_vehicle: Optional[int] = None
    billing_type: str = "per_vehicle"
    unit_cost: Optional[float] = None

    model_config = ConfigDict(from_attributes=True)


class ScheduledVisitItemSchema(BaseModel):
    attraction: AttractionResponse
    visit_order: int
    arrival_time: str = Field(..., description="Estimated arrival time (HH:MM)")
    departure_time: str = Field(..., description="Estimated departure time (HH:MM)")
    visit_duration_hours: float
    travel_time_from_prev_hours: float = 0.0
    distance_from_prev_km: float = 0.0
    item_admission_fee: Optional[float] = 0.0
    item_group_admission_fee: Optional[float] = 0.0
    admission_fee_status: str = Field(default="free", description="'free', 'paid', or 'unknown'")
    is_fee_verified: bool = Field(default=True, description="Whether admission fee is verified")
    waiting_time_hours: float = 0.0
    crowd_estimate_score: float = 0.5
    crowd_level: str = "Moderate"
    visit_notes: Optional[str] = None
    provenance_classification: str = "computed_schedule"

    model_config = ConfigDict(from_attributes=True)


class DayOptimizationMetricsSchema(BaseModel):
    original_route_distance_km: float
    optimized_route_distance_km: float
    distance_reduction_km: float
    distance_reduction_pct: float
    original_travel_time_hours: float
    optimized_travel_time_hours: float
    travel_time_reduction_hours: float
    solver_status: str = "OPTIMAL"
    objective_function: str = "minimize_total_intra_day_road_distance"

    model_config = ConfigDict(from_attributes=True)


class DeferredAttractionSchema(BaseModel):
    attraction_id: str
    attraction_name: str
    original_day_number: int
    reason: str
    violating_constraint: str = Field(
        ...,
        description="Type of constraint exceeded: daily_time_limit, opening_hours, closing_hours, or visit_duration"
    )
    mcdm_score: Optional[float] = None
    provenance_classification: str = "computed_pruning_decision"

    model_config = ConfigDict(from_attributes=True)


class OptimizedDayScheduleSchema(BaseModel):
    day_number: int
    date: Optional[str] = None
    cluster_id: int
    attraction_count: int
    feasibility_status: str = Field(
        default="FEASIBLE",
        description="FEASIBLE, FEASIBLE_AFTER_PRUNING, or INFEASIBLE_ALL_PRUNED"
    )
    recommended_transport: str = "auto"
    day_start_time: str = "09:00"
    day_end_time: str = "17:00"
    total_sightseeing_duration_hours: float
    total_travel_duration_hours: float
    total_waiting_duration_hours: float
    total_day_duration_hours: float
    total_travel_distance_km: float
    day_estimated_admission_cost: float
    day_estimated_transit_cost: float
    day_total_estimated_cost: float
    start_location_type: str = Field(default="attraction", description="accommodation or attraction")
    start_location_name: Optional[str] = None
    end_location_type: str = Field(default="attraction", description="accommodation or attraction")
    end_location_name: Optional[str] = None
    is_round_trip: bool = False
    accommodation_origin_leg: Optional[RouteLegSchema] = None
    accommodation_return_leg: Optional[RouteLegSchema] = None
    attraction_to_attraction_distance_km: float = 0.0
    attraction_to_attraction_duration_hours: float = 0.0
    route_sequence: List[int] = Field(default_factory=list, description="0-indexed visit permutation order")
    ordered_attractions: List[AttractionResponse] = Field(default_factory=list, description="Sequenced attractions")
    optimization_metrics: DayOptimizationMetricsSchema
    items: List[ScheduledVisitItemSchema] = Field(default_factory=list)
    legs: List[RouteLegSchema] = Field(default_factory=list)
    constraint_violations: List[str] = Field(default_factory=list)
    provenance_metadata: Dict[str, Any] = Field(
        default_factory=lambda: {
            "distance_model": "haversine_with_road_winding_factor",
            "road_winding_factor": 1.30,
            "provenance_classification": "computed_estimate",
        }
    )

    model_config = ConfigDict(from_attributes=True)


class DayOptimizationRequest(BaseModel):
    destination_id: str
    trip_id: Optional[str] = None
    day_number: int = 1
    cluster: ClusterDaySchema
    preferred_transport: str = Field(default="auto", description="walking, auto, car, taxi, rental, public")
    pace: str = Field(default="Moderate", description="Relaxed (6h limit), Moderate (8h limit), Intense (10h limit)")
    day_start_time: str = Field(default="09:00", description="Start time in HH:MM")
    party_size: int = Field(default=1, ge=1, le=50, description="Traveling party size for group admission costs")
    accommodation: Optional[RouteEndpointSchema] = Field(
        default=None,
        description="Optional lodging endpoint for daily route origin and return",
    )
    return_to_accommodation: bool = Field(
        default=True,
        description="Whether route returns to lodging at day end",
    )
    mcdm_scores_map: Optional[Dict[str, float]] = Field(
        default=None,
        description="Optional precomputed MCDM score per attraction ID for priority pruning"
    )

    model_config = ConfigDict(from_attributes=True)


class MultiDayTripOptimizationRequest(BaseModel):
    destination_id: str
    trip_id: Optional[str] = None
    clusters: List[ClusterDaySchema]
    start_date: str = Field(default="2026-11-01", description="Trip start date (YYYY-MM-DD)")
    preferred_transport: str = Field(default="auto")
    pace: str = Field(default="Moderate")
    day_start_time: str = Field(default="09:00")
    total_budget: float = Field(default=15000.0, ge=MIN_TRIP_BUDGET_INR, le=MAX_SAFE_BUDGET_INR)
    party_size: int = Field(default=1, ge=1, le=50)
    accommodation: Optional[RouteEndpointSchema] = Field(
        default=None,
        description="Optional lodging endpoint for daily route origin and return",
    )
    return_to_accommodation: bool = Field(
        default=True,
        description="Whether daily route returns to lodging at day end",
    )
    mcdm_scores_map: Optional[Dict[str, float]] = Field(default=None)

    @field_validator("total_budget", mode="before")
    @classmethod
    def validate_total_budget(cls, v):
        return validate_budget_amount(v, min_value=MIN_TRIP_BUDGET_INR, allow_none=False, field_name="total_budget")

    model_config = ConfigDict(from_attributes=True)


class MultiDayTripOptimizationResponse(BaseModel):
    destination_id: str
    trip_id: Optional[str] = None
    total_days: int
    total_scheduled_attractions: int
    total_deferred_attractions: int
    total_travel_distance_km: float
    total_travel_duration_hours: float
    total_sightseeing_duration_hours: float
    total_day_duration_hours: float
    total_estimated_cost: float
    aggregate_distance_reduction_pct: float
    days: List[OptimizedDayScheduleSchema] = Field(default_factory=list)
    deferred_attractions: List[DeferredAttractionSchema] = Field(default_factory=list)
    provenance_metadata: Dict[str, Any] = Field(
        default_factory=lambda: {
            "distance_model": "haversine_with_road_winding_factor",
            "road_winding_factor": 1.30,
            "solver": "google_ortools_with_held_karp_fallback",
            "provenance_classification": "computed_estimate",
        }
    )

    model_config = ConfigDict(from_attributes=True)
