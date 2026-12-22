"""
Regression tests for defects discovered during Final End-to-End Examination Readiness Audit.
Covers authorization/IDOR, saved itinerary reopening, NLU parser accuracy,
unknown-fee persistence, interest alias matching, validation errors, and deterministic tie-breaking.
"""

from fastapi import status
from app.algorithms.conversation import ConversationalEngine
from app.algorithms.recommender import MCDMRecommender
from app.models.attraction import Attraction
from app.schemas.chat import ExtractedTripConstraintsSchema
from app.schemas.recommendation import RecommendationRequest
from app.services.pipeline_service import PlanningPipelineService
from app.utils.seed import seed_database


def _register_and_get_headers(client, email: str, name: str = "Test User") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "SecurePassword123!", "full_name": name},
    )
    assert res.status_code == status.HTTP_201_CREATED
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_get_trip_returns_sorted_itineraries_and_latest_id(client, db_session):
    """DEF-01: GET /trips/{id} returns itineraries with current/latest version first and matching latest_itinerary_id."""
    seed_database(db_session)
    headers = _register_and_get_headers(client, "owner_itin@travelgenie.ai", "Owner")

    # Create chat session and generate v1 (3 days) then replan v2 (2 days)
    sess_res = client.post("/api/v1/chat/sessions", json={"title": "Sync"}, headers=headers)
    assert sess_res.status_code == status.HTTP_201_CREATED
    sess_id = sess_res.json()["id"]

    t1 = client.post(
        f"/api/v1/chat/sessions/{sess_id}/messages",
        json={"content": "Plan a 3-day Hampi trip for 2 people with 15000 budget"},
        headers=headers,
    )
    assert t1.status_code == status.HTTP_200_OK
    trip_id = t1.json()["itinerary"]["trip_id"]
    assert trip_id is not None

    t2 = client.post(
        f"/api/v1/chat/sessions/{sess_id}/messages",
        json={"content": "Change it to 2 days and budget 12000"},
        headers=headers,
    )
    assert t2.status_code == status.HTTP_200_OK
    v2_id = t2.json()["persisted_itinerary_id"]
    assert t2.json()["itinerary"]["trip_id"] == trip_id

    trip_res = client.get(f"/api/v1/trips/{trip_id}", headers=headers)
    assert trip_res.status_code == status.HTTP_200_OK
    trip_data = trip_res.json()
    assert trip_data["has_itinerary"] is True
    assert trip_data["latest_itinerary_id"] == v2_id
    assert len(trip_data["itineraries"]) == 2
    assert trip_data["itineraries"][0]["id"] == v2_id
    assert trip_data["itineraries"][0]["version"] == 2
    assert trip_data["itineraries"][0]["is_current"] is True
    assert len(trip_data["itineraries"][0]["days"]) == 2
    assert trip_data["itineraries"][0]["days"][0]["items"][0]["attraction"] is not None


def test_get_trip_idor_cross_user_denied(client, db_session):
    """DEF-02: A different authenticated user cannot read another user's trip."""
    seed_database(db_session)
    owner_headers = _register_and_get_headers(client, "alice_idor@travelgenie.ai", "Alice")
    other_headers = _register_and_get_headers(client, "bob_idor@travelgenie.ai", "Bob")

    create_res = client.post(
        "/api/v1/trips",
        json={
            "destination_id": "hampi",
            "title": "Alice Private Trip",
            "start_date": "2026-11-01",
            "end_date": "2026-11-03",
            "party_size": 2,
            "total_budget": 15000.0,
        },
        headers=owner_headers,
    )
    assert create_res.status_code == status.HTTP_201_CREATED
    trip_id = create_res.json()["id"]

    # Other user must be rejected with 403
    unauth_res = client.get(f"/api/v1/trips/{trip_id}", headers=other_headers)
    assert unauth_res.status_code == status.HTTP_403_FORBIDDEN

    # Owner can still read
    ok_res = client.get(f"/api/v1/trips/{trip_id}", headers=owner_headers)
    assert ok_res.status_code == status.HTTP_200_OK


def test_chat_session_link_other_users_trip_denied(client, db_session):
    """DEF-03: Creating a chat session linked to another user's trip must return 403."""
    seed_database(db_session)
    owner_headers = _register_and_get_headers(client, "owner_chat@travelgenie.ai", "Owner")
    attacker_headers = _register_and_get_headers(client, "attacker_chat@travelgenie.ai", "Attacker")

    create_res = client.post(
        "/api/v1/trips",
        json={
            "destination_id": "hampi",
            "title": "Protected Trip",
            "start_date": "2026-11-01",
            "end_date": "2026-11-02",
            "party_size": 2,
            "total_budget": 10000.0,
        },
        headers=owner_headers,
    )
    trip_id = create_res.json()["id"]

    evil_res = client.post(
        "/api/v1/chat/sessions",
        json={"title": "Hijack", "trip_id": trip_id},
        headers=attacker_headers,
    )
    assert evil_res.status_code == status.HTTP_403_FORBIDDEN


def test_nlu_budget_not_multiplied_by_letter_k_in_words():
    """DEF-06a: Words containing 'k' (trekking, bike, walk, kayaking) must NOT multiply budget by 1000."""
    engine = ConversationalEngine()

    c1 = engine.extract_constraints("Plan a 3-day Hampi trip with trekking and budget 5000")
    assert c1.total_budget == 5000.0

    c2 = engine.extract_constraints("Plan a 2-day Dandeli trip with bike and kayaking budget 800")
    assert c2.total_budget == 800.0

    c3 = engine.extract_constraints("Plan a 2-day Goa trip with budget 15k and bike")
    assert c3.total_budget == 15000.0


def test_nlu_party_size_not_misread_as_duration():
    """DEF-06b: 'Plan a Hampi trip for 2 people' must extract party_size=2 and leave duration missing."""
    engine = ConversationalEngine()
    c = engine.extract_constraints("Plan a Hampi trip for 2 people")
    assert c.destination_id == "hampi"
    assert c.party_size == 2
    assert c.duration_days is None
    assert c.is_complete is False
    assert "duration_days" in c.missing_fields


def test_nlu_contextual_merge_preserves_dates_and_month():
    """DEF-06c: Multi-turn merge must preserve start_date, travel_month, budget_tier, max_daily_travel_hours."""
    engine = ConversationalEngine()
    prev = ExtractedTripConstraintsSchema(
        destination_id="goa",
        destination_name="Goa",
        duration_days=4,
        total_budget=20000.0,
        party_size=2,
        start_date="2026-12-10",
        travel_month=12,
        budget_tier="luxury",
        max_daily_travel_hours=5.0,
        is_complete=True,
    )
    merged = engine.extract_constraints("Make it 3 days", previous_constraints=prev)
    assert merged.duration_days == 3
    assert merged.start_date == "2026-12-10"
    assert merged.travel_month == 12
    assert merged.budget_tier == "luxury"
    assert merged.max_daily_travel_hours == 5.0


def test_pipeline_persist_unknown_admission_fee_no_crash(db_session):
    """DEF-07: Persisting an itinerary with an unknown (None) entry fee must NOT raise IntegrityError."""
    seed_database(db_session)
    # Insert a temporary attraction with entry_fee=None
    unknown_attr = Attraction(
        id="test_unknown_fee_spot",
        destination_id="hampi",
        category="heritage",
        category_id="heritage",
        name="Unverified Fee Shrine",
        description="Test attraction with unknown admission fee.",
        latitude=15.3355,
        longitude=76.4610,
        average_visit_duration=1.0,
        entry_fee=None,
        popularity_score=0.99,
        rating=4.9,
        opening_time="08:00:00",
        closing_time="18:00:00",
        tags=["heritage", "temple"],
        seasonal_scores={"11": 1.0},
        crowd_heuristics={},
        provenance={"fee_status": "unknown"},
        is_verified=False,
        duration_estimation_method="curated_empirical_average",
    )
    db_session.add(unknown_attr)
    db_session.commit()

    from app.models.user import User
    user = db_session.query(User).first()
    pipeline = PlanningPipelineService()
    from app.schemas.pipeline import GenerateItineraryRequest
    req = GenerateItineraryRequest(
        destination_id="hampi",
        duration_days=1,
        total_budget=10000.0,
        party_size=2,
        interests=["heritage"],
        pace="Moderate",
        preferred_transport="auto",
        travel_month=11,
        start_date="2026-11-01",
    )
    res = pipeline.generate_itinerary(db_session, str(user.id), req)
    assert res.trip_id is not None
    assert res.itinerary_id is not None


def test_recommender_religious_interest_matches_culture_religious():
    """DEF-08: Selecting UI interest 'religious' must match attractions categorized as 'culture_religious'."""
    recommender = MCDMRecommender()
    sim = recommender.compute_interest_similarity(
        user_interests=["religious"],
        attraction_category="culture_religious",
        attraction_tags=["culture_religious", "church", "unesco"],
    )
    assert sim > 0.0


def test_accommodation_query_endpoint_invalid_dates_returns_422(client, db_session):
    """DEF-09: GET /accommodations/recommendations/query must return 422 (not 500) on invalid date ranges."""
    seed_database(db_session)
    res = client.get(
        "/api/v1/accommodations/recommendations/query",
        params={
            "destination_id": "hampi",
            "check_in_date": "2026-11-05",
            "check_out_date": "2026-11-05",
            "party_size": 2,
        },
    )
    assert res.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_deterministic_tie_breaking_recommender():
    """DEF-11: Identical attractions break ties deterministically by ID regardless of input order."""
    recommender = MCDMRecommender()
    a1 = Attraction(
        id="attr_a", destination_id="hampi", category="heritage", name="A", description="A",
        latitude=15.33, longitude=76.46, average_visit_duration=1.0, entry_fee=0.0,
        popularity_score=0.8, rating=4.5, tags=["heritage"], seasonal_scores={"11": 0.9},
        duration_estimation_method="curated_empirical_average",
    )
    a2 = Attraction(
        id="attr_b", destination_id="hampi", category="heritage", name="B", description="B",
        latitude=15.33, longitude=76.46, average_visit_duration=1.0, entry_fee=0.0,
        popularity_score=0.8, rating=4.5, tags=["heritage"], seasonal_scores={"11": 0.9},
        duration_estimation_method="curated_empirical_average",
    )
    req = RecommendationRequest(
        destination_id="hampi", travel_month=11, interests=["heritage"], total_budget=10000.0, number_of_days=2, party_size=1
    )
    r1 = [x.attraction.id for x in recommender.rank_attractions([a1, a2], req)]
    r2 = [x.attraction.id for x in recommender.rank_attractions([a2, a1], req)]
    assert r1 == r2


def test_ortools_solver_executes_without_silent_fallback():
    """DEF-17: When OR-Tools is installed, solve_tsp_sequence must execute OPTIMAL_ORTOOLS (not silently fall back)."""
    import numpy as np
    from app.algorithms.route_optimizer import IntraDayRouteOptimizer, ORTOOLS_AVAILABLE

    if not ORTOOLS_AVAILABLE:
        return

    optimizer = IntraDayRouteOptimizer()
    dist = np.array([
        [0.0, 10.0, 50.0, 20.0],
        [10.0, 0.0, 25.0, 15.0],
        [50.0, 25.0, 0.0, 30.0],
        [20.0, 15.0, 30.0, 0.0],
    ])
    time_m = dist / 25.0
    seq, status_label = optimizer.solve_tsp_sequence(dist, time_m, return_to_start=False)
    assert status_label == "OPTIMAL_ORTOOLS"
    assert len(seq) == 4
    assert seq[0] == 0
    assert set(seq) == {0, 1, 2, 3}
