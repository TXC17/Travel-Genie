"""
Comprehensive Automated Tests for Large-Group Accommodation Recommendations,
Multi-Room & Per-Bed Calculations, Empty/Insufficient Budget Cases A–H,
Ranking Integrity, and Hotel-Based Centrality Preservation.
Covers Section 17 scenarios 21–34.
"""

import math
import pytest
from fastapi import status

from app.models.accommodation import Accommodation
from app.models.destination import Destination
from app.schemas.accommodation import AccommodationRecommendationRequest
from app.services.accommodation_service import AccommodationService
from app.utils.seed import seed_database


@pytest.fixture(autouse=True)
def _seed(db_session):
    seed_database(db_session)


# ============================================================
# 21–23. Goa 19 Travellers at ₹60k, ₹1.5L, and ₹5L (2 nights)
# ============================================================

def test_goa_19_travellers_60k_no_silent_empty_and_sensible_ranking(client):
    res = client.post(
        "/api/v1/accommodations/recommendations",
        json={
            "destination_id": "goa",
            "check_in_date": "2026-11-01",
            "check_out_date": "2026-11-03",  # 2 nights (3-day trip)
            "party_size": 19,
            "total_budget": 60_000.0,
        },
    )
    assert res.status_code == status.HTTP_200_OK
    data = res.json()
    assert data["nights"] == 2
    assert data["budget_context"]["standard_double_rooms_estimate"] == 10
    assert len(data["recommendations"]) >= 10
    assert data["result_status"] in ("INSUFFICIENT_BUDGET", "SUFFICIENT_BUDGET")
    assert data["lowest_cost_option"] is not None
    assert data["lowest_cost_option"]["total_cost"] <= 30_000.0
    assert data["lowest_cost_option"]["is_within_total_budget"] is True
    # Top recommendation MUST fit within the ₹60k total group budget, NOT the ₹3.9L Taj resort!
    assert data["recommendations"][0]["is_within_total_budget"] is True
    taj = next(r for r in data["recommendations"] if r["accommodation"]["id"] == "goa-taj-fort-aguada-resort")
    assert taj["is_within_total_budget"] is False
    assert data["recommendations"][0]["accommodation"]["id"] != "goa-taj-fort-aguada-resort"
    assert "confirm" in data["availability_disclaimer"].lower()


def test_goa_19_travellers_150k_and_500k(client):
    r150 = client.post(
        "/api/v1/accommodations/recommendations",
        json={
            "destination_id": "goa",
            "check_in_date": "2026-11-01",
            "check_out_date": "2026-11-03",
            "party_size": 19,
            "total_budget": 150_000.0,
        },
    ).json()
    assert r150["result_status"] == "SUFFICIENT_BUDGET"
    assert r150["within_budget_count"] >= 3
    assert r150["within_budget_count"] == sum(1 for r in r150["recommendations"] if r["is_within_total_budget"])

    r500 = client.post(
        "/api/v1/accommodations/recommendations",
        json={
            "destination_id": "goa",
            "check_in_date": "2026-11-01",
            "check_out_date": "2026-11-03",
            "party_size": 19,
            "total_budget": 500_000.0,
        },
    ).json()
    assert r500["result_status"] == "SUFFICIENT_BUDGET"
    assert r500["within_budget_count"] >= 5
    assert r500["within_budget_count"] == sum(1 for r in r500["recommendations"] if r["is_within_total_budget"])


# ============================================================
# 24. Multiple-Room Calculation Across Capacities 2, 3, 4, 5, 6
# ============================================================

@pytest.mark.parametrize(
    "cap,expected_rooms",
    [(2, 10), (3, 7), (4, 5), (5, 4), (6, 4)],
)
def test_multiple_room_calculation_19_travellers(db_session, cap, expected_rooms):
    acc = Accommodation(
        id=f"test-cap-{cap}",
        destination_id="goa",
        name=f"Cap {cap} Hotel",
        accommodation_type="hotel",
        description="Capacity fixture",
        latitude=15.50,
        longitude=73.83,
        price_per_night=2000.0,
        currency="INR",
        rating=4.2,
        room_capacity=cap,
        amenities=["WiFi"],
        is_verified=True,
        provenance={"category": "Moderate / Mid-Range"},
        is_active=True,
    )
    db_session.add(acc)
    db_session.commit()

    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="goa",
            check_in_date="2026-11-01",
            check_out_date="2026-11-03",
            party_size=19,
            total_budget=500_000.0,
        ),
    )
    match = next(r for r in res.recommendations if r.accommodation.id == f"test-cap-{cap}")
    assert match.rooms_needed == expected_rooms
    assert match.total_cost == expected_rooms * 2000.0 * 2
    assert match.stay_cost_per_traveler == round(match.total_cost / 19, 2)


# ============================================================
# 25. Per-Bed Pricing Calculation
# ============================================================

def test_per_bed_dorm_pricing_calculation(db_session):
    dorm = Accommodation(
        id="test-per-bed-dorm",
        destination_id="goa",
        name="Test Backpacker Dorm",
        accommodation_type="hostel",
        description="Per-bed dorm fixture",
        latitude=15.499,
        longitude=73.829,
        price_per_night=1200.0,
        currency="INR",
        rating=4.3,
        room_capacity=6,
        amenities=["WiFi", "Lockers"],
        is_verified=False,
        provenance={
            "category": "Ultra-Budget",
            "pricing_model": "per_bed",
            "price_per_bed": 600.0,
        },
        is_active=True,
    )
    db_session.add(dorm)
    db_session.commit()

    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="goa",
            check_in_date="2026-11-01",
            check_out_date="2026-11-03",
            party_size=19,
            total_budget=100_000.0,
        ),
    )
    item = next(r for r in res.recommendations if r.accommodation.id == "test-per-bed-dorm")
    assert item.pricing_model == "per_bed"
    assert item.pricing_unit == "bed"
    assert item.beds_needed == 19
    assert item.total_cost == 19 * 600.0 * 2


# ============================================================
# 26. Verified Total Property Capacity Restriction
# ============================================================

def test_verified_total_capacity_restricts_oversized_groups(db_session):
    small_villa = Accommodation(
        id="test-small-villa",
        destination_id="goa",
        name="Boutique 8-Guest Villa",
        accommodation_type="homestay",
        description="Max 8 guests total",
        latitude=15.50,
        longitude=73.83,
        price_per_night=1000.0,
        currency="INR",
        rating=4.9,
        room_capacity=2,
        amenities=["WiFi", "Pool"],
        is_verified=True,
        provenance={"category": "Ultra-Budget", "verified_total_capacity": 8},
        is_active=True,
    )
    db_session.add(small_villa)
    db_session.commit()

    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="goa",
            check_in_date="2026-11-01",
            check_out_date="2026-11-03",
            party_size=19,
            total_budget=200_000.0,
        ),
    )
    villa = next(r for r in res.recommendations if r.accommodation.id == "test-small-villa")
    assert villa.can_accommodate_group is False
    assert villa.verified_total_capacity == 8
    # Must be sorted after eligible properties
    assert res.recommendations[-1].accommodation.id == "test-small-villa"
    assert res.lowest_cost_option.accommodation.id != "test-small-villa"


# ============================================================
# 27–34. Alternatives, Empty Inventory, Missing Category, 1-Day, Disclaimer, Centroid, Persistence, Category Switch
# ============================================================

def test_no_inventory_destination_returns_honest_empty_status(db_session):
    db_session.add(
        Destination(
            id="empty_dest_acc",
            name="Empty Dest",
            state="Nowhere",
            description="No stays",
            latitude=14.0,
            longitude=76.0,
            best_season="Nov",
            is_active=True,
        )
    )
    db_session.commit()

    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="empty_dest_acc",
            check_in_date="2026-11-01",
            check_out_date="2026-11-03",
            party_size=10,
            total_budget=50_000.0,
        ),
    )
    assert res.recommendations == []
    assert res.result_status == "NO_INVENTORY"
    assert "unavailable" in res.status_message.lower()


def test_missing_category_on_single_property_destination(client, db_session):
    # Use a synthetic single-category destination fixture since all 36 real destinations now include Ultra-Budget stays
    db_session.add(
        Destination(
            id="single_cat_lux_dest",
            name="Single Category Dest",
            state="Test State",
            description="Only Ultra-Luxury stay",
            latitude=19.0,
            longitude=73.0,
            best_season="Nov",
            is_active=True,
        )
    )
    db_session.add(
        Accommodation(
            id="single-cat-lux-hotel",
            destination_id="single_cat_lux_dest",
            name="Sole Luxury Property",
            accommodation_type="resort",
            description="Fixture",
            latitude=19.01,
            longitude=73.01,
            price_per_night=20000.0,
            currency="INR",
            rating=4.5,
            room_capacity=2,
            amenities=["Spa"],
            is_verified=True,
            provenance={"category": "Ultra-Luxury"},
            is_active=True,
        )
    )
    db_session.commit()

    res = client.post(
        "/api/v1/accommodations/recommendations",
        json={
            "destination_id": "single_cat_lux_dest",
            "check_in_date": "2026-11-01",
            "check_out_date": "2026-11-03",
            "party_size": 2,
            "total_budget": 30_000.0,
            "category": "ultra_budget",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["recommendations"] == []
    assert data["result_status"] == "NO_CATEGORY_MATCH"
    assert "no verified properties" in data["status_message"].lower()


def test_one_day_trip_has_zero_nights_in_budget_service(client):
    res = client.post(
        "/api/v1/budget/estimate",
        json={
            "destination_id": "hampi",
            "party_size": 1,
            "duration_days": 1,
            "selected_total_budget": 5000.0,
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["nights"] == 0
    assert data["estimated_accommodation_cost"] == 0.0
    acc_line = next(l for l in data["line_items"] if l["key"] == "accommodation")
    assert acc_line["status"] == "not_applicable"


def test_unknown_room_availability_and_activity_centroid_preserved(db_session):
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="goa",
            check_in_date="2026-11-01",
            check_out_date="2026-11-03",
            party_size=19,
            total_budget=250_000.0,
            itinerary_days=[
                {
                    "day_number": 1,
                    "items": [
                        {"visit_order": 1, "attraction": {"name": "Fontainhas", "latitude": 15.4989, "longitude": 73.8311}},
                        {"visit_order": 2, "attraction": {"name": "Miramar", "latitude": 15.4822, "longitude": 73.8065}},
                    ],
                }
            ],
        ),
    )
    assert res.is_itinerary_aware is True
    assert res.activity_center_coordinates is not None
    for r in res.recommendations:
        assert r.can_accommodate_group is None  # unknown total inventory
        assert "must be confirmed" in r.availability_disclaimer.lower()
        assert r.estimated_distance_to_activity_center_km is not None


def test_category_switching_for_large_group_50_travellers(client):
    for cat, expected_label in [
        ("all", "All Stays"),
        ("ultra_budget", "Ultra-Budget"),
        ("moderate", "Moderate / Mid-Range"),
        ("ultra_luxury", "Ultra-Luxury"),
    ]:
        res = client.post(
            "/api/v1/accommodations/recommendations",
            json={
                "destination_id": "goa",
                "check_in_date": "2026-11-01",
                "check_out_date": "2026-11-03",
                "party_size": 50,
                "total_budget": 1_000_000.0,
                "category": cat,
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["budget_context"]["selected_category"] == expected_label
        assert len(data["recommendations"]) > 0
        for rec in data["recommendations"]:
            assert rec["rooms_needed"] == math.ceil(50 / rec["accommodation"]["room_capacity"])


def test_hotel_selection_persistence_large_group(client):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "hotel_grp@example.com", "password": "SecurePassword123!", "full_name": "Hotel Group"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    gen = client.post(
        "/api/v1/trips/generate-itinerary",
        json={
            "destination_id": "goa",
            "duration_days": 3,
            "total_budget": 200_000.0,
            "party_size": 19,
            "interests": ["beach"],
            "pace": "Moderate",
            "preferred_transport": "auto",
            "travel_month": 11,
            "start_date": "2026-11-01",
            "selected_accommodation_id": "goa-old-quarter-hostel",
        },
        headers=headers,
    )
    assert gen.status_code == 201
    trip_id = gen.json()["trip_id"]
    detail = client.get(f"/api/v1/trips/{trip_id}", headers=headers).json()
    assert detail["selected_accommodation_id"] == "goa-old-quarter-hostel"
    assert detail["party_size"] == 19
    assert detail["total_budget"] == 200_000.0
    assert detail["end_date"] == "2026-11-03"
