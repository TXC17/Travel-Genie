"""
Comprehensive Automated Tests for Dynamic Group-Based Budget Estimation,
Indian Currency Parsing, Group Local/Intercity Transport Costs, and Replanning Consistency.
Covers Section 17 scenarios 1–20 and 35–50.
"""

import math
import pytest
from fastapi import status
from pydantic import ValidationError

from app.algorithms.conversation import ConversationalEngine
from app.algorithms.route_optimizer import IntraDayRouteOptimizer
from app.core.money import (
    MAX_SAFE_BUDGET_INR,
    calculate_nights,
    format_inr,
    format_inr_number,
    round_inr,
    validate_budget_amount,
)
from app.models.attraction import Attraction
from app.models.trip import Trip, TripPreference
from app.models.chat import ChatSession
from app.schemas.attraction import AttractionResponse
from app.schemas.budget import BudgetEstimateRequest
from app.schemas.clustering import ClusterCentroidSchema, ClusterDaySchema
from app.schemas.optimization import DayOptimizationRequest
from app.schemas.transport import IntercityRecommendationRequest
from app.services.budget_estimation_service import (
    BudgetEstimationService,
    compute_local_transport_leg_cost,
)
from app.services.intercity_transport_service import IntercityTransportService
from app.services.pipeline_service import PlanningPipelineService
from app.utils.seed import seed_database


@pytest.fixture(autouse=True)
def _seed(db_session):
    seed_database(db_session)


# ============================================================
# 1–7. Traveller Count Scaling (1, 2, 5, 10, 19, 25, 50)
# ============================================================

@pytest.mark.parametrize("party_size", [1, 2, 5, 10, 19, 25, 50])
def test_budget_estimation_by_party_size(client, party_size):
    res = client.post(
        "/api/v1/budget/estimate",
        json={
            "destination_id": "goa",
            "party_size": party_size,
            "duration_days": 3,
            "selected_total_budget": 150000.0,
            "origin_city": "Bengaluru",
            "intercity_trip_type": "one_way",
        },
    )
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["party_size"] == party_size
    assert data["nights"] == 2
    assert data["minimum_estimated_budget"] is not None
    assert data["recommended_budget"] is not None
    assert data["premium_estimated_budget"] is not None
    assert (
        data["minimum_estimated_budget"]
        <= data["recommended_budget"]
        <= data["premium_estimated_budget"]
    )
    # Never multiply group budget by party size!
    assert data["selected_total_budget"] == 150000.0
    assert data["budget_per_person"] == round_inr(150000.0 / party_size)
    assert data["budget_per_person_per_day"] == round_inr(150000.0 / (party_size * 3))
    assert data["suggested_slider_maximum"] >= data["premium_estimated_budget"]


# ============================================================
# 8–12. High Budgets (>₹60k, >₹1L, >₹10L, ₹1 crore) & Custom Preservation
# ============================================================

@pytest.mark.parametrize("budget_val", [75_000.0, 150_000.0, 1_500_000.0, 10_000_000.0])
def test_budgets_above_60k_up_to_one_crore_supported(client, budget_val):
    res = client.post(
        "/api/v1/budget/estimate",
        json={
            "destination_id": "goa",
            "party_size": 10,
            "duration_days": 5,
            "selected_total_budget": budget_val,
        },
    )
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["selected_total_budget"] == budget_val
    assert data["suggested_slider_maximum"] >= budget_val


def test_trip_creation_persists_one_crore_group_budget(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "crore_user@example.com", "password": "SecurePassword123!", "full_name": "Crore Tester"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    create_res = client.post(
        "/api/v1/trips",
        json={
            "destination_id": "goa",
            "title": "Corporate Retreat",
            "start_date": "2026-12-01",
            "end_date": "2026-12-05",
            "party_size": 50,
            "total_budget": 10_000_000.0,
        },
        headers=headers,
    )
    assert create_res.status_code == status.HTTP_201_CREATED
    tid = create_res.json()["id"]
    get_res = client.get(f"/api/v1/trips/{tid}", headers=headers)
    assert get_res.status_code == status.HTTP_200_OK
    assert get_res.json()["total_budget"] == 10_000_000.0
    assert get_res.json()["party_size"] == 50


# ============================================================
# 13. Invalid Monetary Values Rejected
# ============================================================

@pytest.mark.parametrize("bad_val", [-100.0, -1, float("nan"), float("inf"), float("-inf"), "abc", True, MAX_SAFE_BUDGET_INR + 1])
def test_invalid_monetary_values_rejected(bad_val):
    with pytest.raises(ValueError):
        validate_budget_amount(bad_val, min_value=0.0, allow_none=False)


def test_api_rejects_negative_budget(client):
    res = client.post(
        "/api/v1/budget/estimate",
        json={"destination_id": "goa", "party_size": 2, "duration_days": 3, "selected_total_budget": -500},
    )
    assert res.status_code == 422


# ============================================================
# 14–16. Duration, Traveller & Destination Scaling
# ============================================================

def test_dynamic_budget_scales_with_duration_and_party_and_destination(db_session):
    svc = BudgetEstimationService()
    r_3d = svc.estimate_budget(db_session, BudgetEstimateRequest(destination_id="goa", party_size=2, duration_days=3))
    r_5d = svc.estimate_budget(db_session, BudgetEstimateRequest(destination_id="goa", party_size=2, duration_days=5))
    r_19p = svc.estimate_budget(db_session, BudgetEstimateRequest(destination_id="goa", party_size=19, duration_days=3))
    r_hampi = svc.estimate_budget(db_session, BudgetEstimateRequest(destination_id="hampi", party_size=2, duration_days=3))

    assert r_5d.nights == 4 and r_3d.nights == 2
    assert r_5d.minimum_estimated_budget > r_3d.minimum_estimated_budget
    assert r_19p.minimum_estimated_budget > r_3d.minimum_estimated_budget
    assert r_hampi.recommended_budget != r_3d.recommended_budget


# ============================================================
# 17–18. Missing Destination Pricing & Incomplete Estimates
# ============================================================

def test_missing_destination_accommodation_produces_insufficient_data(db_session):
    from app.models.destination import Destination
    db_session.add(
        Destination(
            id="ghost_town_test",
            name="Ghost Town Test",
            state="Nowhere",
            description="No hotels test fixture",
            latitude=15.0,
            longitude=75.0,
            best_season="Nov",
            is_active=True,
        )
    )
    db_session.commit()

    svc = BudgetEstimationService()
    res = svc.estimate_budget(
        db_session,
        BudgetEstimateRequest(destination_id="ghost_town_test", party_size=4, duration_days=3, selected_total_budget=20000),
    )
    assert res.estimate_completeness == "insufficient_data"
    assert res.budget_suitability == "Insufficient Data"
    assert res.minimum_estimated_budget is None
    assert "accommodation" in res.missing_cost_components


def test_partial_estimate_when_origin_missing(db_session):
    svc = BudgetEstimationService()
    res = svc.estimate_budget(
        db_session,
        BudgetEstimateRequest(destination_id="goa", party_size=4, duration_days=3, selected_total_budget=50000),
    )
    assert res.estimate_completeness == "partial"
    assert "intercity_transport" in res.missing_cost_components
    assert res.estimated_intercity_transport_cost is None


# ============================================================
# 19–20. Indian Currency Formatting & Rounding Consistency
# ============================================================

@pytest.mark.parametrize(
    "amount,expected",
    [
        (0, "₹0"),
        (60000, "₹60,000"),
        (100000, "₹1,00,000"),
        (150000, "₹1,50,000"),
        (500000, "₹5,00,000"),
        (1000000, "₹10,00,000"),
        (10000000, "₹1,00,00,000"),
        (-12500.5, "-₹12,500.50"),
    ],
)
def test_indian_currency_formatting(amount, expected):
    assert format_inr(amount) == expected


def test_monetary_rounding_consistency():
    assert round_inr(100.005) == 100.01  # ROUND_HALF_UP
    assert round_inr(19.994) == 19.99
    assert format_inr_number(150000) == "1,50,000"
    assert calculate_nights(1) == 0
    assert calculate_nights(2) == 1
    assert calculate_nights(3) == 2
    assert calculate_nights(5) == 4
    assert calculate_nights(7) == 6
    assert calculate_nights(3, check_in_date="2026-11-01", check_out_date="2026-11-05") == 4


# ============================================================
# 35–40. Group Local & Intercity Transportation Costs
# ============================================================

def test_local_transport_multiple_vehicles_and_public_per_person():
    # Auto capacity = 3 -> 19 travellers need 7 autos
    auto = compute_local_transport_leg_cost("auto", 10.0, party_size=19, include_base_fare=True)
    assert auto["vehicles_needed"] == 7
    assert auto["billing_type"] == "per_vehicle"
    assert auto["unit_cost"] == 180.0  # 30 + 10*15
    assert auto["total_cost"] == 1260.0  # 7 * 180

    # Car capacity = 4 -> 19 travellers need 5 cars
    car = compute_local_transport_leg_cost("car", 10.0, party_size=19, include_base_fare=True)
    assert car["vehicles_needed"] == 5
    assert car["total_cost"] == round_inr(5 * (100 + 220))

    # Taxi capacity = 6 -> 19 travellers need 4 taxis
    taxi = compute_local_transport_leg_cost("taxi", 10.0, party_size=19, include_base_fare=True)
    assert taxi["vehicles_needed"] == 4

    # Public transit = per person -> 19 tickets
    pub = compute_local_transport_leg_cost("public", 10.0, party_size=19, include_base_fare=True)
    assert pub["billing_type"] == "per_person"
    assert pub["vehicles_needed"] == 19
    assert pub["total_cost"] == round_inr(19 * (10 + 40))

    # Walking = free
    walk = compute_local_transport_leg_cost("walking", 2.0, party_size=19)
    assert walk["total_cost"] == 0.0


def test_route_optimizer_scales_local_transit_for_19_travellers():
    opt = IntraDayRouteOptimizer()
    attrs = [
        AttractionResponse(
            id="a1", destination_id="goa", category="coastal", name="A1", description="A1",
            latitude=15.50, longitude=73.83, average_visit_duration=1.0, entry_fee=0.0,
            popularity_score=0.8, rating=4.5, opening_time="06:00:00", closing_time="22:00:00",
        ),
        AttractionResponse(
            id="a2", destination_id="goa", category="coastal", name="A2", description="A2",
            latitude=15.55, longitude=73.76, average_visit_duration=1.0, entry_fee=0.0,
            popularity_score=0.8, rating=4.5, opening_time="06:00:00", closing_time="22:00:00",
        ),
    ]
    cluster = ClusterDaySchema(
        day_number=1, cluster_id=0, attraction_count=2,
        centroid=ClusterCentroidSchema(latitude=15.525, longitude=73.795),
        avg_distance_to_centroid_km=5.0, max_distance_to_centroid_km=5.0, dispersion_km=10.0,
        attractions=attrs,
    )
    sched_1, _ = opt.optimize_day_schedule(DayOptimizationRequest(destination_id="goa", cluster=cluster, preferred_transport="auto", party_size=1))
    sched_19, _ = opt.optimize_day_schedule(DayOptimizationRequest(destination_id="goa", cluster=cluster, preferred_transport="auto", party_size=19))
    assert sched_19.legs[0].vehicles_needed == 7
    assert sched_19.day_estimated_transit_cost == pytest.approx(sched_1.day_estimated_transit_cost * 7, abs=0.1)


def test_intercity_one_way_vs_round_trip_and_island_rules():
    ts = IntercityTransportService()
    ow = ts.get_recommendations(IntercityRecommendationRequest(origin="Bengaluru", destination="goa", party_size=19, trip_type="one_way"))
    rt = ts.get_recommendations(IntercityRecommendationRequest(origin="Bengaluru", destination="goa", party_size=19, trip_type="round_trip"))
    ow_car = next(o for o in ow.options if o.transport_mode.value == "car")
    rt_car = next(o for o in rt.options if o.transport_mode.value == "car")
    assert ow_car.vehicles_needed == 5
    assert rt_car.trip_type == "round_trip"
    assert rt_car.estimated_total_cost == pytest.approx(ow_car.estimated_total_cost * 2, abs=0.01)

    # Island rule preserved for Sri Vijaya Puram (Port Blair)
    isl = ts.get_recommendations(IntercityRecommendationRequest(origin="Bengaluru", destination="port blair", party_size=5))
    isl_map = {o.transport_mode.value: o for o in isl.options}
    assert not isl_map["car"].is_available
    assert not isl_map["bus"].is_available
    assert not isl_map["train"].is_available
    assert isl_map["flight"].is_available


def test_post_itinerary_prevents_double_counting(db_session):
    svc = BudgetEstimationService()
    res = svc.estimate_budget(
        db_session,
        BudgetEstimateRequest(
            destination_id="goa",
            party_size=19,
            duration_days=3,
            selected_total_budget=150000,
            estimate_mode="post_itinerary",
            itinerary_admission_cost=9500.0,
            itinerary_local_transit_cost=3848.60,
            itinerary_total_distance_km=32.65,
            include_meals=False,
            include_incidentals=False,
        ),
    )
    assert res.estimated_attraction_entry_cost == 9500.0
    assert res.estimated_local_transport_cost == 3848.60
    # Unselected accommodation MUST NOT be silently deducted post-itinerary!
    assert res.accommodation_is_selected is False
    assert res.estimated_accommodation_cost is None
    assert "unselected_accommodation" in res.missing_cost_components
    assert res.estimated_total_expenditure == round_inr(9500.0 + 3848.60)


# ============================================================
# 41–50. Admissions, Chatbot Indian Currency, Replanning, Persistence, Leisure Days
# ============================================================

def test_group_admission_cost_and_unknown_fees_preserved(db_session):
    opt = IntraDayRouteOptimizer()
    known_paid = AttractionResponse(
        id="paid_1", destination_id="goa", category="heritage", name="Paid Fort", description="d",
        latitude=15.50, longitude=73.83, average_visit_duration=1.0, entry_fee=200.0,
        popularity_score=0.9, rating=4.5, opening_time="08:00:00", closing_time="18:00:00",
    )
    unknown_fee = AttractionResponse(
        id="unk_1", destination_id="goa", category="heritage", name="Unverified Spot", description="d",
        latitude=15.501, longitude=73.831, average_visit_duration=1.0, entry_fee=None,
        popularity_score=0.8, rating=None, opening_time="08:00:00", closing_time="18:00:00",
        provenance={"entry_fee_status": "unknown"},
    )
    cluster = ClusterDaySchema(
        day_number=1, cluster_id=0, attraction_count=2,
        centroid=ClusterCentroidSchema(latitude=15.50, longitude=73.83),
        avg_distance_to_centroid_km=0.1, max_distance_to_centroid_km=0.1, dispersion_km=0.1,
        attractions=[known_paid, unknown_fee],
    )
    sched, _ = opt.optimize_day_schedule(DayOptimizationRequest(destination_id="goa", cluster=cluster, party_size=19))
    by_id = {it.attraction.id: it for it in sched.items}
    assert by_id["paid_1"].item_group_admission_fee == 3800.0
    assert by_id["unk_1"].admission_fee_status == "unknown"
    assert by_id["unk_1"].item_admission_fee is None
    assert by_id["unk_1"].item_group_admission_fee is None


@pytest.mark.parametrize(
    "text,expected_budget,expected_party,expected_days",
    [
        ("Plan a trip to Goa for 19 people with a budget of 1.5 lakh.", 150_000.0, 19, None),
        ("Increase my budget to 2 lakhs.", 200_000.0, None, None),
        ("Change the group size to 25 people.", None, 25, None),
        ("Plan a luxury trip for 20 people with ₹5,00,000.", 500_000.0, 20, None),
        ("Reduce the trip budget to 80k.", 80_000.0, None, None),
        ("Plan a trip with a budget of 1 crore.", 10_000_000.0, None, None),
        ("Budget is 1L for 3 days in Jaipur", 100_000.0, None, 3),
        ("Plan 3 days in Goa with 10 lakh budget", 1_000_000.0, None, 3),
    ],
)
def test_chatbot_indian_currency_and_party_parsing(text, expected_budget, expected_party, expected_days):
    eng = ConversationalEngine()
    c = eng.extract_constraints(text)
    assert c.total_budget == expected_budget
    assert c.party_size == expected_party
    assert c.duration_days == expected_days


def test_chatbot_replanning_5_to_19_and_2_lakhs_syncs_trip_and_clears_hotel_on_dest_change(client, db_session):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "chat_group@example.com", "password": "SecurePassword123!", "full_name": "Group Chat"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    sess_id = client.post("/api/v1/chat/sessions", json={"title": "Group Plan"}, headers=headers).json()["id"]

    t1 = client.post(
        f"/api/v1/chat/sessions/{sess_id}/messages",
        json={"content": "Plan a 3-day Goa trip for 5 people with ₹60,000 budget."},
        headers=headers,
    )
    assert t1.status_code == 200
    trip_id = t1.json()["itinerary"]["trip_id"]

    # Ask budget Q&A without altering state
    q_min = client.post(
        f"/api/v1/chat/sessions/{sess_id}/messages",
        json={"content": "What is the minimum budget required for this trip?"},
        headers=headers,
    )
    assert q_min.status_code == 200 and q_min.json()["is_clarification"] is True
    assert "Minimum Estimated" in q_min.json()["content"]

    # Replan to 19 travellers and 2 lakhs
    t2 = client.post(
        f"/api/v1/chat/sessions/{sess_id}/messages",
        json={"content": "Change the group size to 19 people and increase my budget to 2 lakhs."},
        headers=headers,
    )
    assert t2.status_code == 200
    assert t2.json()["itinerary"]["trip_id"] == trip_id
    trip = db_session.query(Trip).filter(Trip.id == trip_id).first()
    assert trip.party_size == 19
    assert trip.total_budget == 200_000.0
    assert db_session.query(TripPreference).filter(TripPreference.trip_id == trip_id).count() == 1

    # Assign a Goa hotel, then switch destination -> must clear incompatible Goa hotel!
    trip.selected_accommodation_id = "goa-old-quarter-hostel"
    db_session.commit()
    t3 = client.post(
        f"/api/v1/chat/sessions/{sess_id}/messages",
        json={"content": "Actually change destination to Hampi for 3 days."},
        headers=headers,
    )
    assert t3.status_code == 200
    db_session.refresh(trip)
    assert trip.destination_id == "hampi"
    assert trip.selected_accommodation_id is None


def test_large_group_itinerary_generation_and_leisure_day_preservation(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "large_itin@example.com", "password": "SecurePassword123!", "full_name": "Large Itin"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    res = client.post(
        "/api/v1/trips/generate-itinerary",
        json={
            "destination_id": "dandeli",
            "duration_days": 12,
            "total_budget": 500_000.0,
            "party_size": 25,
            "interests": ["adventure"],
            "pace": "Moderate",
            "preferred_transport": "auto",
            "travel_month": 11,
            "start_date": "2026-11-01",
        },
        headers=headers,
    )
    assert res.status_code == 201
    data = res.json()
    assert data["itinerary"]["total_days"] == 12
    leisure = [d for d in data["itinerary"]["days"] if d["feasibility_status"] == "LEISURE_DAY"]
    assert len(leisure) > 0
    # Reopen saved trip confirms persistence
    get_res = client.get(f"/api/v1/trips/{data['trip_id']}", headers=headers)
    assert get_res.status_code == 200
    assert get_res.json()["party_size"] == 25
    assert get_res.json()["total_budget"] == 500_000.0
