"""
Recommendation and MCDM Scoring Pydantic Schemas.
"""

from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import List, Dict, Optional, Any
from app.schemas.attraction import AttractionResponse
from app.core.money import MAX_SAFE_BUDGET_INR, MIN_TRIP_BUDGET_INR, validate_budget_amount


class MCDMWeightsSchema(BaseModel):
    weight_interest: float = Field(default=0.35, ge=0.0, le=1.0)
    weight_season: float = Field(default=0.25, ge=0.0, le=1.0)
    weight_popularity: float = Field(default=0.15, ge=0.0, le=1.0)
    weight_rating: float = Field(default=0.15, ge=0.0, le=1.0)
    weight_budget: float = Field(default=0.10, ge=0.0, le=1.0)

    model_config = ConfigDict(from_attributes=True)


class ScoreBreakdown(BaseModel):
    interest_score: float
    season_score: float
    popularity_score: float
    rating_score: float
    budget_score: float
    composite_score: float
    reason: str


class ScoredAttractionResponse(BaseModel):
    attraction: AttractionResponse
    composite_score: float
    rank: int
    breakdown: ScoreBreakdown
    weights_used: MCDMWeightsSchema

    model_config = ConfigDict(from_attributes=True)


class RecommendationRequest(BaseModel):
    destination_id: str
    travel_month: int = Field(..., ge=1, le=12, description="Month of travel (1-12)")
    interests: List[str] = Field(default=["nature", "heritage"])
    total_budget: float = Field(default=15000.0, ge=MIN_TRIP_BUDGET_INR, le=MAX_SAFE_BUDGET_INR)
    number_of_days: int = Field(default=3, ge=1, le=14)
    party_size: int = Field(default=1, ge=1, le=50)
    custom_weights: Optional[MCDMWeightsSchema] = None

    @field_validator("total_budget", mode="before")
    @classmethod
    def validate_total_budget(cls, v):
        return validate_budget_amount(v, min_value=MIN_TRIP_BUDGET_INR, allow_none=False, field_name="total_budget")


class DestinationSeasonalComparisonItem(BaseModel):
    destination_id: str
    destination_name: str
    state: str
    month: int
    month_name: str
    suitability_score: float
    climate_type: str
    rainfall_level: str
    crowd_demand: str
    water_sports_available: bool
    advisory_notice: Optional[str] = None
    is_recommended: bool


class SeasonalComparisonResponse(BaseModel):
    selected_destination_id: Optional[str] = None
    travel_month: int
    travel_month_name: str
    destinations_ranked: List[DestinationSeasonalComparisonItem]
    better_alternatives_available: bool
    recommendation_summary: str
