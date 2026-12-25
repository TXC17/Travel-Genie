"""
Pydantic Schemas for Dynamic Group-Based Budget Estimation and Complete Trip Budget Breakdown.
"""

from typing import List, Optional, Dict, Any, Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator
from app.core.money import MAX_SAFE_BUDGET_INR, validate_budget_amount


class BudgetTierBreakdownSchema(BaseModel):
    tier_key: Literal["economical", "comfortable", "premium"]
    label: str
    total_estimated_budget: Optional[float] = None
    accommodation_cost: Optional[float] = None
    local_transport_cost: float = 0.0
    intercity_transport_cost: Optional[float] = None
    attraction_entry_cost: float = 0.0
    meal_cost: float = 0.0
    incidental_cost: float = 0.0
    per_person_total: Optional[float] = None
    per_person_per_day: Optional[float] = None
    accommodation_name: Optional[str] = None
    accommodation_id: Optional[str] = None
    accommodation_category: Optional[str] = None
    pricing_model: str = "per_room"
    units_needed: Optional[int] = None
    pricing_unit: str = "room"
    local_transport_mode: str = "auto"
    local_vehicles_needed: int = 1
    intercity_mode: Optional[str] = None
    is_partial: bool = True
    notes: List[str] = Field(default_factory=list)


class BudgetLineItemSchema(BaseModel):
    key: str
    label: str
    amount: Optional[float] = None
    status: Literal[
        "verified",
        "estimated",
        "computed",
        "unknown",
        "unselected",
        "not_applicable",
    ]
    provenance_tier: str
    is_selected: bool = True
    included_in_total: bool = True
    details: str
    formula: Optional[str] = None


class BudgetEstimateRequest(BaseModel):
    destination_id: str = Field(..., min_length=2, max_length=60)
    party_size: int = Field(default=1, ge=1, le=50, description="Number of travellers (1-50)")
    duration_days: int = Field(default=3, ge=1, le=14, description="Total trip days (1-14)")
    selected_total_budget: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=MAX_SAFE_BUDGET_INR,
        description="Total group budget in INR (never multiplied by party size)",
    )
    start_date: Optional[str] = None
    check_in_date: Optional[str] = None
    check_out_date: Optional[str] = None
    travel_month: Optional[int] = Field(default=None, ge=1, le=12)
    accommodation_category: Optional[str] = None
    selected_accommodation_id: Optional[str] = None
    preferred_transport: str = Field(default="auto")
    origin_city: Optional[str] = None
    selected_intercity_mode: Optional[str] = None
    intercity_trip_type: Literal["one_way", "round_trip"] = "one_way"
    interests: Optional[List[str]] = None
    include_meals: bool = True
    include_incidentals: bool = True
    # Optional post-itinerary inputs to prevent double-counting
    itinerary_id: Optional[str] = None
    trip_id: Optional[str] = None
    itinerary_admission_cost: Optional[float] = Field(default=None, ge=0.0)
    itinerary_local_transit_cost: Optional[float] = Field(default=None, ge=0.0)
    itinerary_total_distance_km: Optional[float] = Field(default=None, ge=0.0)
    itinerary_unknown_fee_count: Optional[int] = Field(default=None, ge=0)
    estimate_mode: Literal["pre_itinerary", "post_itinerary"] = "pre_itinerary"

    @field_validator("selected_total_budget", "itinerary_admission_cost", "itinerary_local_transit_cost", mode="before")
    @classmethod
    def validate_money(cls, v, info):
        return validate_budget_amount(v, min_value=0.0, allow_none=True, field_name=info.field_name)


class BudgetEstimateResponse(BaseModel):
    destination_id: str
    destination_name: str
    estimate_mode: Literal["pre_itinerary", "post_itinerary"]
    party_size: int
    duration_days: int
    nights: int
    currency: str = "INR"

    # Core dynamic budget tiers
    minimum_estimated_budget: Optional[float] = None
    recommended_budget: Optional[float] = None
    premium_estimated_budget: Optional[float] = None
    suggested_slider_maximum: float
    suggested_slider_step: int

    # Selected trip budget and per-person metrics
    selected_total_budget: Optional[float] = None
    budget_per_person: Optional[float] = None
    budget_per_person_per_day: Optional[float] = None

    # Active trip itemized cost components
    estimated_accommodation_cost: Optional[float] = None
    estimated_local_transport_cost: float = 0.0
    estimated_intercity_transport_cost: Optional[float] = None
    estimated_attraction_entry_cost: float = 0.0
    estimated_meal_cost: Optional[float] = None
    estimated_incidental_cost: Optional[float] = None
    estimated_total_expenditure: Optional[float] = None

    # Accommodation selection tracking (never silently deducts unselected stays)
    accommodation_is_selected: bool = False
    proposed_accommodation_cost: Optional[float] = None
    proposed_accommodation_name: Optional[str] = None
    proposed_rooms_needed: Optional[int] = None
    proposed_pricing_model: Optional[str] = None

    # Intercity selection tracking
    intercity_trip_type: Literal["one_way", "round_trip"] = "one_way"
    intercity_is_selected: bool = False
    intercity_mode_used: Optional[str] = None

    # Local transport details
    local_transport_mode: str = "auto"
    local_vehicles_needed: int = 1
    local_vehicle_capacity: int = 3
    local_billing_type: str = "per_vehicle"

    # Attraction fee transparency
    paid_attractions_count: int = 0
    free_attractions_count: int = 0
    unknown_fee_attractions_count: int = 0

    # Balance & suitability
    remaining_budget: Optional[float] = None
    budget_shortfall: Optional[float] = None
    budget_suitability: str
    estimate_completeness: Literal["complete", "partial", "insufficient_data"]
    missing_cost_components: List[str] = Field(default_factory=list)

    # Full tier cards + line items
    tiers: Dict[str, BudgetTierBreakdownSchema] = Field(default_factory=dict)
    line_items: List[BudgetLineItemSchema] = Field(default_factory=list)

    # Explanations & provenance
    warning_message: Optional[str] = None
    assumptions: List[str] = Field(default_factory=list)
    calculation_methodology: Dict[str, Any] = Field(default_factory=dict)
    provenance_information: Dict[str, Any] = Field(default_factory=dict)

    model_config = ConfigDict(from_attributes=True)
