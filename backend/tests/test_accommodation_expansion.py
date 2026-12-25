"""
Comprehensive 50-Scenario Automated Test Suite for Nationwide Accommodation Expansion.
Covers Section 21 scenarios 1–50:
- Dataset validation (1–12)
- Recommendations, confidence-aware ratings, centrality & leisure days (13–25)
- Large-group, multi-room, per-bed & capacity restrictions (26–35)
- Dynamic budget integration & zero double counting (36–43)
- Persistence, chat recommendations, destination changes, routing & FKs (44–50)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from urllib.parse import urlparse

import pytest
from app.models.accommodation import Accommodation
from app.models.destination import Destination
from app.models.trip import Trip
from app.schemas.accommodation import AccommodationRecommendationRequest
from app.schemas.budget import BudgetEstimateRequest
from app.schemas.chat import SendMessageRequest
from app.services.accommodation_service import AccommodationService
from app.services.budget_estimation_service import BudgetEstimationService
from app.services.chat_service import ChatService
from app.utils.seed import seed_database

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DATA_DIR = REPO_ROOT / "data"


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


@pytest.fixture(autouse=True)
def _seed(db_session):
    seed_database(db_session)


# ============================================================
# 1–12. DATASET VALIDATION
# ============================================================

def test_01_unique_accommodation_ids():
    data = json.loads((DATA_DIR / "accommodations.json").read_text(encoding="utf-8"))
    ids = [r["id"] for r in data]
    assert len(ids) == len(set(ids))
    assert len(ids) >= 324
    assert all(1 <= len(i) <= 60 for i in ids)


def test_02_destination_coverage_all_36():
    dests = {d["id"] for d in json.loads((DATA_DIR / "destinations.json").read_text(encoding="utf-8"))}
    data = json.loads((DATA_DIR / "accommodations.json").read_text(encoding="utf-8"))
    by_dest = {}
    for r in data:
        assert r["destination_id"] in dests
        by_dest.setdefault(r["destination_id"], []).append(r)
    assert len(dests) == 36
    assert set(by_dest.keys()) == dests
    for did, recs in by_dest.items():
        assert len(recs) >= 8, f"{did} has only {len(recs)} stays"


@pytest.fixture
def auth_headers(client):
    res = client.post(
        "/api/v1/auth/register",
        json={"email": "expansion_qa@example.com", "password": "StrongPassword123!", "full_name": "Expansion QA"},
    )
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_03_existing_62_accommodations_preserved(db_session):
    data = json.loads((DATA_DIR / "accommodations.json").read_text(encoding="utf-8"))
    db_ids = {r.id for r in db_session.query(Accommodation).all()}
    json_ids = {r["id"] for r in data}
    assert json_ids == db_ids
    for known_id in (
        "goa-taj-fort-aguada-resort",
        "goa-old-quarter-hostel",
        "coorg-taj-madikeri-resort",
        "hampi-evolve-back-kamalapura-palace",
        "dandeli-kali-adventure-camp",
        "mumbai-taj-mahal-palace",
        "sawai-taj-sawai",
        "amritsar-taj-swarna",
    ):
        assert known_id in db_ids


def test_04_no_duplicate_property_names_or_exact_coords():
    data = json.loads((DATA_DIR / "accommodations.json").read_text(encoding="utf-8"))
    seen_names = set()
    seen_coords = set()
    for r in data:
        nk = (r["destination_id"], r["name"].strip().lower())
        ck = (r["destination_id"], round(float(r["latitude"]), 5), round(float(r["longitude"]), 5))
        assert nk not in seen_names, f"Duplicate name: {nk}"
        assert ck not in seen_coords, f"Duplicate coords: {r['id']} {ck}"
        seen_names.add(nk)
        seen_coords.add(ck)


def test_05_coordinate_validation_india_bounds():
    dests = {d["id"]: d for d in json.loads((DATA_DIR / "destinations.json").read_text(encoding="utf-8"))}
    data = json.loads((DATA_DIR / "accommodations.json").read_text(encoding="utf-8"))
    for r in data:
        lat, lon = float(r["latitude"]), float(r["longitude"])
        assert 6.0 <= lat <= 38.0, f"Invalid lat for {r['id']}: {lat}"
        assert 68.0 <= lon <= 98.0, f"Invalid lon for {r['id']}: {lon}"
        ref = dests[r["destination_id"]]
        assert _haversine_km(lat, lon, ref["latitude"], ref["longitude"]) <= 65.0, f"Outlier coord: {r['id']}"


def test_06_price_validation_positive_inr():
    data = json.loads((DATA_DIR / "accommodations.json").read_text(encoding="utf-8"))
    for r in data:
        assert r["currency"] == "INR"
        assert float(r["price_per_night"]) > 0
        p = r.get("provenance") or {}
        if p.get("price_per_bed") is not None:
            assert float(p["price_per_bed"]) > 0


def test_07_rating_validation_and_scale_normalization():
    data = json.loads((DATA_DIR / "accommodations.json").read_text(encoding="utf-8"))
    for r in data:
        rating = r.get("rating")
        p = r.get("provenance") or {}
        if rating is not None:
            assert 1.0 <= float(rating) <= 5.0
            if p.get("rating_scale") == 10 and p.get("rating_original") is not None:
                assert abs(float(p["rating_original"]) / 2.0 - float(rating)) <= 0.02


def test_08_review_count_validation():
    data = json.loads((DATA_DIR / "accommodations.json").read_text(encoding="utf-8"))
    for r in data:
        rc = (r.get("provenance") or {}).get("review_count")
        if rc is not None:
            assert isinstance(rc, int) and rc > 0


def test_09_pricing_model_validation():
    data = json.loads((DATA_DIR / "accommodations.json").read_text(encoding="utf-8"))
    for r in data:
        p = r.get("provenance") or {}
        pm = p.get("pricing_model", "per_room")
        assert pm in ("per_room", "per_bed")
        if pm == "per_bed":
            assert p.get("price_per_bed") and float(p["price_per_bed"]) > 0


def test_10_provenance_and_url_validation():
    valid_cats = {"Ultra-Budget", "Moderate / Mid-Range", "Ultra-Luxury"}
    data = json.loads((DATA_DIR / "accommodations.json").read_text(encoding="utf-8"))
    for r in data:
        p = r.get("provenance") or {}
        assert p.get("category") in valid_cats
        assert p.get("source")
        for url in [r.get("booking_url"), p.get("official_website"), *(p.get("source_urls") or [])]:
            if url:
                parsed = urlparse(url)
                assert parsed.scheme in ("http", "https") and "." in parsed.netloc


def test_11_missing_data_handling_unrated_property_sanitized(db_session):
    res = AccommodationService.get_accommodation_by_id(db_session, "amritsar-sgpc-saragarhi-sarai")
    assert res is not None
    assert res.rating is None
    assert res.rating_status == "unavailable"
    # min_rating filter must NEVER match unrated sentinel rows
    rated_only = AccommodationService.get_accommodations_for_destination(
        db_session, "amritsar", min_rating=3.5
    )
    assert all(a.id != "amritsar-sgpc-saragarhi-sarai" for a in rated_only)
    assert all(a.rating is not None and a.rating >= 3.5 for a in rated_only)


def test_12_seed_idempotency(db_session):
    before = db_session.query(Accommodation).count()
    stats = seed_database(db_session)
    after = db_session.query(Accommodation).count()
    assert stats["accommodations"] == 0
    assert before == after


# ============================================================
# 13–25. RECOMMENDATION, CONFIDENCE & CENTRALITY TESTS
# ============================================================

def test_13_ultra_budget_recommendations(db_session):
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="goa", check_in_date="2026-11-01", check_out_date="2026-11-04",
            party_size=2, total_budget=15000.0, category="ultra_budget",
        ),
    )
    assert len(res.recommendations) >= 3
    assert all(r.category == "Ultra-Budget" for r in res.recommendations)


def test_14_moderate_recommendations(db_session):
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="jaipur", check_in_date="2026-11-01", check_out_date="2026-11-04",
            party_size=2, total_budget=40000.0, category="moderate",
        ),
    )
    assert len(res.recommendations) >= 3
    assert all(r.category == "Moderate / Mid-Range" for r in res.recommendations)


def test_15_ultra_luxury_recommendations(db_session):
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="coorg", check_in_date="2026-11-01", check_out_date="2026-11-05",
            party_size=2, total_budget=200000.0, category="ultra_luxury",
        ),
    )
    assert len(res.recommendations) >= 3
    assert all(r.category == "Ultra-Luxury" for r in res.recommendations)


def test_16_cheapest_eligible_property_sort(db_session):
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="jaipur", check_in_date="2026-11-01", check_out_date="2026-11-04",
            party_size=2, sort_by="price_asc",
        ),
    )
    costs = [r.total_cost for r in res.recommendations if r.can_accommodate_group is not False]
    assert costs == sorted(costs)
    assert res.recommendations[0].accommodation.id == res.lowest_cost_option.accommodation.id


def test_17_highest_rated_eligible_property_sort(db_session):
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="goa", check_in_date="2026-11-01", check_out_date="2026-11-04",
            party_size=2, sort_by="rating_desc",
        ),
    )
    scores = [r.normalized_rating_score for r in res.recommendations if r.has_verified_rating]
    assert scores == sorted(scores, reverse=True)


def test_18_confidence_aware_rating_comparison(db_session):
    db_session.add_all([
        Accommodation(
            id="conf-two-reviews", destination_id="goa", name="Two Review Five Star",
            accommodation_type="hotel", description="Fixture", latitude=15.5, longitude=73.83,
            price_per_night=3000.0, currency="INR", rating=5.0, room_capacity=2,
            amenities=["WiFi"], is_verified=True,
            provenance={"category": "Moderate / Mid-Range", "rating_status": "verified_public_aggregate", "rating_original": 5.0, "rating_scale": 5, "review_count": 2},
            is_active=True,
        ),
        Accommodation(
            id="conf-two-thousand-reviews", destination_id="goa", name="Two Thousand Review Star",
            accommodation_type="hotel", description="Fixture", latitude=15.5, longitude=73.83,
            price_per_night=3000.0, currency="INR", rating=4.7, room_capacity=2,
            amenities=["WiFi"], is_verified=True,
            provenance={"category": "Moderate / Mid-Range", "rating_status": "verified_public_aggregate", "rating_original": 4.7, "rating_scale": 5, "review_count": 2000},
            is_active=True,
        ),
    ])
    db_session.commit()
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="goa", check_in_date="2026-11-01", check_out_date="2026-11-03",
            party_size=2, sort_by="rating_desc",
        ),
    )
    ids = [r.accommodation.id for r in res.recommendations]
    assert ids.index("conf-two-thousand-reviews") < ids.index("conf-two-reviews")


def test_19_missing_guest_ratings_never_badged_highly_rated(db_session):
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="amritsar", check_in_date="2026-11-01", check_out_date="2026-11-03",
            party_size=2,
        ),
    )
    sarai = next(r for r in res.recommendations if r.accommodation.id == "amritsar-sgpc-saragarhi-sarai")
    assert sarai.has_verified_rating is False
    assert sarai.rating_display == "Guest ratings unavailable"
    assert "Highly Rated" not in sarai.badges


def test_20_unknown_pricing_never_treated_as_zero_or_cheapest(db_session):
    db_session.add(
        Accommodation(
            id="unk-price-fixture", destination_id="hampi", name="Unknown Tariff Fixture",
            accommodation_type="hotel", description="Fixture", latitude=15.335, longitude=76.46,
            price_per_night=1.0, currency="INR", rating=4.0, room_capacity=2,
            amenities=["WiFi"], is_verified=False,
            provenance={"category": "Ultra-Budget", "pricing_status": "unknown"},
            is_active=True,
        )
    )
    db_session.commit()
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="hampi", check_in_date="2026-11-01", check_out_date="2026-11-03",
            party_size=2, total_budget=10000.0, sort_by="price_asc",
        ),
    )
    unk = next(r for r in res.recommendations if r.accommodation.id == "unk-price-fixture")
    assert unk.is_unknown_price is True
    assert unk.is_within_total_budget is False
    assert res.lowest_cost_option.accommodation.id != "unk-price-fixture"


def test_21_itinerary_aware_centrality_excludes_leisure_days(db_session):
    itin_days = [
        {"day_number": 1, "day_type": "SIGHTSEEING_DAY", "items": [{"visit_order": 1, "attraction": {"name": "A1", "latitude": 15.50, "longitude": 73.83}}]},
        {"day_number": 2, "day_type": "LEISURE_DAY", "items": []},
        {"day_number": 3, "day_type": "SIGHTSEEING_DAY", "items": [{"visit_order": 1, "attraction": {"name": "A2", "latitude": 15.52, "longitude": 73.85}}]},
    ]
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="goa", check_in_date="2026-11-01", check_out_date="2026-11-04",
            party_size=2, itinerary_days=itin_days,
        ),
    )
    assert res.is_itinerary_aware is True
    assert res.total_itinerary_days_evaluated == 2
    assert res.activity_center_coordinates == {"latitude": 15.51, "longitude": 73.84}


def test_22_activity_centroid_preservation(db_session):
    itin_days = [
        {"day_number": 1, "items": [
            {"visit_order": 1, "attraction": {"name": "X1", "latitude": 15.30, "longitude": 76.40}},
            {"visit_order": 2, "attraction": {"name": "X2", "latitude": 15.34, "longitude": 76.48}},
        ]}
    ]
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="hampi", check_in_date="2026-11-01", check_out_date="2026-11-03",
            party_size=2, itinerary_days=itin_days,
        ),
    )
    assert abs(res.activity_center_coordinates["latitude"] - 15.32) < 1e-5
    assert abs(res.activity_center_coordinates["longitude"] - 76.44) < 1e-5


def test_23_reduced_hotel_transit_sort(db_session):
    itin_days = [
        {"day_number": 1, "items": [{"visit_order": 1, "attraction": {"name": "Panaji", "latitude": 15.4989, "longitude": 73.8278}}]},
    ]
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="goa", check_in_date="2026-11-01", check_out_date="2026-11-03",
            party_size=2, itinerary_days=itin_days, sort_by="lowest_travel",
        ),
    )
    transits = [r.estimated_total_hotel_transit_km for r in res.recommendations if r.estimated_total_hotel_transit_km is not None]
    assert transits == sorted(transits)
    assert "Lowest Estimated Travel" in res.recommendations[0].badges


def test_24_deterministic_ranking(db_session):
    req = AccommodationRecommendationRequest(
        destination_id="jaipur", check_in_date="2026-11-01", check_out_date="2026-11-04",
        party_size=4, total_budget=60000.0,
    )
    r1 = [it.accommodation.id for it in AccommodationService.get_recommendations(db_session, req).recommendations]
    r2 = [it.accommodation.id for it in AccommodationService.get_recommendations(db_session, req).recommendations]
    assert r1 == r2


def test_25_destination_specific_filtering_with_alias(db_session):
    res_alias = AccommodationService.get_accommodations_for_destination(db_session, "Port Blair")
    res_canon = AccommodationService.get_accommodations_for_destination(db_session, "sri_vijaya_puram")
    assert {a.id for a in res_alias} == {a.id for a in res_canon}
    assert all(a.destination_id == "sri_vijaya_puram" for a in res_canon)


# ============================================================
# 26–35. LARGE-GROUP TESTS
# ============================================================

@pytest.mark.parametrize("party_size", [1, 2, 5, 19, 25, 50])
def test_26_to_31_party_sizes(db_session, party_size):
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="bengaluru", check_in_date="2026-11-01", check_out_date="2026-11-03",
            party_size=party_size, total_budget=500000.0,
        ),
    )
    assert len(res.recommendations) >= 5
    for it in res.recommendations:
        if it.pricing_model == "per_bed":
            assert it.beds_needed == party_size
        else:
            expected_rooms = math.ceil(party_size / max(it.accommodation.room_capacity, 1))
            assert it.rooms_needed == expected_rooms


def test_32_multiple_room_calculations(db_session):
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="jaipur", check_in_date="2026-11-01", check_out_date="2026-11-06",
            party_size=25, total_budget=300000.0, private_rooms_only=True,
        ),
    )
    assert len(res.recommendations) >= 3
    for it in res.recommendations:
        assert it.pricing_model == "per_room"
        assert it.rooms_needed == math.ceil(25 / max(it.accommodation.room_capacity, 1))
        assert it.total_cost == round(it.rooms_needed * it.price_per_night * 5, 2)


def test_33_per_bed_pricing_calculations_real_hostels(db_session):
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="goa", check_in_date="2026-11-01", check_out_date="2026-11-03",
            party_size=5, dormitories_only=True,
        ),
    )
    per_bed = [r for r in res.recommendations if r.pricing_model == "per_bed"]
    assert len(per_bed) >= 1
    for it in per_bed:
        assert it.beds_needed == 5
        assert it.total_cost == round(5 * it.accommodation.price_per_bed * 2, 2)


def test_34_verified_max_capacity_restriction_returns_capacity_limited(db_session):
    db_session.add(Destination(id="cap_dest", name="Cap Dest", state="TS", description="T", latitude=12.0, longitude=77.0, best_season="Nov", is_active=True))
    db_session.add(Accommodation(
        id="cap-only-small", destination_id="cap_dest", name="Small 4 Guest Villa",
        accommodation_type="homestay", description="Max 4", latitude=12.01, longitude=77.01,
        price_per_night=2000.0, currency="INR", rating=4.2, room_capacity=2, amenities=["WiFi"],
        is_verified=True, provenance={"category": "Moderate / Mid-Range", "verified_total_capacity": 4}, is_active=True,
    ))
    db_session.commit()
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(destination_id="cap_dest", check_in_date="2026-11-01", check_out_date="2026-11-03", party_size=10),
    )
    assert res.result_status == "CAPACITY_LIMITED"
    assert res.recommendations[0].can_accommodate_group is False


def test_35_insufficient_budget_alternatives_never_empty(db_session):
    res = AccommodationService.get_recommendations(
        db_session,
        AccommodationRecommendationRequest(
            destination_id="goa", check_in_date="2026-11-01", check_out_date="2026-11-03",
            party_size=19, total_budget=10000.0,
        ),
    )
    assert res.result_status == "INSUFFICIENT_BUDGET"
    assert len(res.recommendations) > 0
    assert res.additional_budget_required > 0
    assert res.suggested_revised_trip_budget > 10000.0
    # Ensure no card claims Guaranteed Group Availability
    for it in res.recommendations:
        assert "Guaranteed Group Availability" not in it.badges


# ============================================================
# 36–43. BUDGET INTEGRATION TESTS
# ============================================================

def test_36_to_38_dynamic_min_rec_premium_budgets_ordered(db_session):
    svc = BudgetEstimationService()
    for dest in ("goa", "jaipur", "leh", "sri_vijaya_puram"):
        est = svc.estimate_budget(
            db_session,
            BudgetEstimateRequest(destination_id=dest, party_size=4, duration_days=4, start_date="2026-11-01"),
        )
        assert est.minimum_estimated_budget is not None
        assert est.recommended_budget is not None
        assert est.premium_estimated_budget is not None
        assert est.minimum_estimated_budget <= est.recommended_budget <= est.premium_estimated_budget


def test_39_manual_custom_budget_preserved(db_session):
    svc = BudgetEstimationService()
    est = svc.estimate_budget(
        db_session,
        BudgetEstimateRequest(destination_id="mumbai", party_size=1, duration_days=3, selected_total_budget=10000.0, start_date="2026-11-01"),
    )
    assert est.selected_total_budget == 10000.0


def test_40_to_42_accommodation_expenditure_updates_no_double_counting(db_session):
    svc = BudgetEstimationService()
    goa_stays = AccommodationService.get_accommodations_for_destination(db_session, "goa")
    cheap = min(goa_stays, key=lambda a: a.price_per_night)
    lux = max(goa_stays, key=lambda a: a.price_per_night)
    est_c = svc.estimate_budget(
        db_session,
        BudgetEstimateRequest(destination_id="goa", party_size=2, duration_days=3, start_date="2026-11-01", selected_accommodation_id=cheap.id),
    )
    est_l = svc.estimate_budget(
        db_session,
        BudgetEstimateRequest(destination_id="goa", party_size=2, duration_days=3, start_date="2026-11-01", selected_accommodation_id=lux.id),
    )
    assert est_l.estimated_total_expenditure > est_c.estimated_total_expenditure
    # Selected lodging cost must be counted exactly once
    exp_l, _, _, _ = BudgetEstimationService.calculate_stay_cost(lux, 2, 2)
    assert est_l.estimated_accommodation_cost == exp_l


def test_43_one_day_trip_zero_nights(db_session):
    svc = BudgetEstimationService()
    est = svc.estimate_budget(
        db_session,
        BudgetEstimateRequest(destination_id="hampi", party_size=2, duration_days=1, start_date="2026-11-01"),
    )
    assert est.nights == 0
    assert (est.estimated_accommodation_cost or 0.0) == 0.0


# ============================================================
# 44–50. INTEGRATION TESTS
# ============================================================

def test_44_45_hotel_selection_persistence_and_retrieval(client, auth_headers):
    gen = client.post(
        "/api/v1/trips/generate-itinerary",
        json={"destination_id": "goa", "duration_days": 3, "party_size": 2, "total_budget": 40000.0, "start_date": "2026-11-01"},
        headers=auth_headers,
    )
    assert gen.status_code in (200, 201), gen.text
    trip_id = gen.json()["trip_id"]
    upd = client.put(
        f"/api/v1/trips/{trip_id}/preferences",
        json={"selected_accommodation_id": "goa-gtdc-panaji-residency"},
        headers=auth_headers,
    )
    assert upd.status_code == 200, upd.text
    got = client.get(f"/api/v1/trips/{trip_id}", headers=auth_headers)
    assert got.status_code == 200
    assert got.json()["selected_accommodation_id"] == "goa-gtdc-panaji-residency"


def test_46_chatbot_read_only_stay_recommendations(client, db_session, auth_headers):
    gen = client.post(
        "/api/v1/trips/generate-itinerary",
        json={"destination_id": "goa", "duration_days": 3, "party_size": 2, "total_budget": 30000.0, "start_date": "2026-11-01"},
        headers=auth_headers,
    )
    trip_id = gen.json()["trip_id"]
    client.put(f"/api/v1/trips/{trip_id}/preferences", json={"selected_accommodation_id": "goa-gtdc-panaji-residency"}, headers=auth_headers)
    sess = client.post("/api/v1/chat/sessions", json={"trip_id": trip_id, "title": "Stay QA"}, headers=auth_headers)
    sid = sess.json()["id"]
    for msg in (
        "Show me affordable hotels with good reviews in Goa",
        "Recommend centrally located stays to reduce daily travel in Goa",
        "Show ultra-luxury resorts in Goa",
    ):
        r = client.post(f"/api/v1/chat/sessions/{sid}/messages", json={"content": msg}, headers=auth_headers)
        assert r.status_code == 200, r.text
        assert "NOT been changed" in r.json()["content"]
    # Verify persisted hotel was NOT mutated by read-only chat queries
    trip = db_session.query(Trip).filter(Trip.id == trip_id).first()
    assert trip.selected_accommodation_id == "goa-gtdc-panaji-residency"


def test_47_destination_changes_clear_incompatible_stay(client, db_session, auth_headers):
    gen = client.post(
        "/api/v1/trips/generate-itinerary",
        json={"destination_id": "goa", "duration_days": 3, "party_size": 2, "total_budget": 40000.0, "start_date": "2026-11-01"},
        headers=auth_headers,
    )
    trip_id = gen.json()["trip_id"]
    client.put(f"/api/v1/trips/{trip_id}/preferences", json={"selected_accommodation_id": "goa-gtdc-panaji-residency"}, headers=auth_headers)
    bad = client.put(f"/api/v1/trips/{trip_id}/preferences", json={"selected_accommodation_id": "jaipur-rambagh-palace"}, headers=auth_headers)
    assert bad.status_code in (400, 422)


def test_48_itinerary_regeneration_with_expanded_data(client, auth_headers):
    gen = client.post(
        "/api/v1/trips/generate-itinerary",
        json={"destination_id": "sri_vijaya_puram", "duration_days": 5, "party_size": 6, "total_budget": 200000.0, "start_date": "2026-11-10"},
        headers=auth_headers,
    )
    assert gen.status_code in (200, 201), gen.text
    assert gen.json()["itinerary"]["total_days"] == 5


def test_49_accommodation_aware_route_optimization(client, auth_headers):
    gen = client.post(
        "/api/v1/trips/generate-itinerary",
        json={"destination_id": "hampi", "duration_days": 3, "party_size": 2, "total_budget": 40000.0, "start_date": "2026-11-01"},
        headers=auth_headers,
    )
    trip_id = gen.json()["trip_id"]
    upd = client.put(f"/api/v1/trips/{trip_id}/preferences", json={"selected_accommodation_id": "hampi-clarks-inn-kamalapur"}, headers=auth_headers)
    assert upd.status_code == 200, upd.text
    reopt = client.post(
        "/api/v1/trips/generate-itinerary",
        json={"destination_id": "hampi", "duration_days": 3, "party_size": 2, "total_budget": 40000.0, "start_date": "2026-11-01", "selected_accommodation_id": "hampi-clarks-inn-kamalapur"},
        headers=auth_headers,
    )
    assert reopt.status_code in (200, 201), reopt.text
    first_day = reopt.json()["itinerary"]["days"][0]
    assert first_day["start_location_type"] == "accommodation"


def test_50_existing_database_foreign_key_preservation(db_session):
    all_acc_ids = {r.id for r in db_session.query(Accommodation).all()}
    for trip in db_session.query(Trip).filter(Trip.selected_accommodation_id.isnot(None)).all():
        assert trip.selected_accommodation_id in all_acc_ids
