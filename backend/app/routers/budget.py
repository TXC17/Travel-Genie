"""
Dynamic Group-Based Budget Estimation Endpoints.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.database.session import get_db
from app.schemas.budget import BudgetEstimateRequest, BudgetEstimateResponse
from app.services.budget_estimation_service import BudgetEstimationService

router = APIRouter(prefix="/budget", tags=["Budget Estimation"])
budget_service = BudgetEstimationService()


@router.post(
    "/estimate",
    response_model=BudgetEstimateResponse,
    status_code=status.HTTP_200_OK,
    summary="Compute Dynamic Group Budget Estimates (Pre- or Post-Itinerary)",
)
def estimate_trip_budget(
    request: BudgetEstimateRequest,
    db: Session = Depends(get_db),
):
    """
    Deterministically estimate minimum, recommended, and premium total group budgets,
    per-person metrics, adaptive slider ceiling, itemized breakdown, and provenance.
    """
    return budget_service.estimate_budget(db=db, request=request)
