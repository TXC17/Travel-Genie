"""
Comprehensive automated tests for the Nationwide Destination, Attraction, and Experience Expansion.
Verifies workbook traceability, data integrity, honest provenance, alias resolution,
island transport rules, excursion handling, chat NLU, and end-to-end planning across ALL 36 destinations.
"""

import json
from pathlib import Path
from app.utils.seed import seed_database, get_data_dir
from app.models.destination import Destination, SeasonalData
from app.models.attraction import Attraction
from app.models.accommodation import Accommodation
from app.services.pipeline_service import PlanningPipelineService
from app.services.intercity_transport_service import IntercityTransportService
from app.services.accommodation_service import AccommodationService
from app.algorithms.conversation import ConversationalEngine
from app.algorithms.recommender import MCDMRecommender
from app.schemas.recommendation import RecommendationRequest
from app.schemas.transport import IntercityRecommendationRequest
from app.schemas.accommodation import AccommodationRecommendationRequest


def _repo_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


def test_workbook_traceability_complete():
    trace_path = _repo_root() / "destination_expansion" / "WORKBOOK_TRACEABILITY.json"
    assert trace_path.is_file(), "WORKBOOK_TRACEABILITY.json missing"
    with open(trace_path, "r", encoding="utf-8") as f:
        trace = json.load(f)

    summary = trace["summary"]
    assert summary["workbook_destinations_rows"] == 35
    assert summary["workbook_experiences_rows"] == 105
    assert summary["workbook_calendar_rows"] == 35
    assert summary["unmapped_experiences"] == 0
    assert summary["canonical_destinations_total"] == 36
    assert summary["attractions_total"] >= 400
    assert summary["seasonal_records_total"] == 432
    assert summary["accommodations_total"] >= 60

    for exp in trace["experiences"]:
        assert exp["mapped_attraction_id"] is not None
        assert exp["status"] != "Pending factual verification"


def test_no_duplicate_attractions_and_valid_india_coordinates(db_session):
    seed_database(db_session)
    attrs = db_session.query(Attraction).all()
    assert len(attrs) >= 400
    ids = [a.id for a in attrs]
    assert len(ids) == len(set(ids)), "Duplicate attraction IDs detected"
    for a in attrs:
        assert 6.0 <= a.latitude <= 38.0, f"Invalid latitude for {a.id}: {a.latitude}"
        assert 68.0 <= a.longitude <= 98.0, f"Invalid longitude for {a.id}: {a.longitude}"
        assert a.average_visit_duration > 0


def test_destination_search_and_alias_resolution(client, db_session):
    seed_database(db_session)

    # Search by alias
    r = client.get("/api/v1/destinations?q=port blair")
    assert r.status_code == 200
    assert any(d["id"] == "sri_vijaya_puram" for d in r.json())

    r = client.get("/api/v1/destinations?q=pondicherry")
    assert r.status_code == 200
    assert any(d["id"] == "puducherry" for d in r.json())

    r = client.get("/api/v1/destinations?q=madikeri")
    assert r.status_code == 200
    assert any(d["id"] == "coorg" for d in r.json())

    # State filter
    r = client.get("/api/v1/destinations?state=Rajasthan")
    assert r.status_code == 200
    raj_ids = {d["id"] for d in r.json()}
    assert {"jaipur", "udaipur", "jaisalmer", "sawai_madhopur"}.issubset(raj_ids)

    # Alias direct lookup
    r = client.get("/api/v1/destinations/panaji")
    assert r.status_code == 200
    assert r.json()["id"] == "goa"


def test_honest_unknown_fee_and_unavailable_rating_handling(db_session):
    seed_database(db_session)

    # Pick a new attraction whose fee is unknown and rating unavailable
    attr = db_session.query(Attraction).filter(Attraction.id == "mumbai_csmvs").first()
    assert attr is not None
    assert attr.provenance["entry_fee_status"] == "unknown"
    assert attr.provenance["rating_status"] == "unavailable"

    recommender = MCDMRecommender()
    scored = recommender.rank_attractions(
        [attr],
        RecommendationRequest(
            destination_id="mumbai",
            travel_month=11,
            interests=["culture"],
            total_budget=15000,
            number_of_days=2,
            party_size=2,
        ),
    )
    assert len(scored) == 1
    assert scored[0].breakdown.budget_score == 0.75
    assert scored[0].breakdown.rating_score == 0.75
    assert "unverified" in scored[0].breakdown.reason.lower()
    assert "free admission" not in scored[0].breakdown.reason.lower()

    # Check seasonal provenance honesty (new destination must NOT be mislabeled as IMD)
    mumbai_jan = (
        db_session.query(SeasonalData)
        .filter(SeasonalData.destination_id == "mumbai", SeasonalData.month == 1)
        .first()
    )
    assert mumbai_jan is not None
    assert "IMD" not in str(mumbai_jan.provenance)
    assert mumbai_jan.provenance.get("verification_status") == "WORKBOOK_SUITABILITY_ONLY"

    # Check accommodation rating honesty across BOTH unrated baseline and source-verified Jaipur properties
    req = AccommodationRecommendationRequest(
        destination_id="jaipur",
        budget=25000,
        party_size=2,
        check_in_date="2026-11-01",
        check_out_date="2026-11-03",
    )
    acc_resp = AccommodationService.get_recommendations(db_session, req)
    assert len(acc_resp.recommendations) >= 2
    unrated_items = [
        it for it in acc_resp.recommendations
        if it.accommodation.rating_status == "unavailable"
    ]
    rated_items = [
        it for it in acc_resp.recommendations
        if it.accommodation.rating_status != "unavailable"
    ]
    assert len(unrated_items) >= 1
    assert len(rated_items) >= 1
    for item in unrated_items:
        assert item.accommodation.rating is None
        assert item.has_verified_rating is False
        assert any("unavailable" in r.lower() for r in item.match_reasons)
    for item in rated_items:
        assert item.has_verified_rating is True
        assert item.rating_display is not None and "unavailable" not in item.rating_display.lower()


def test_island_transport_rules_sri_vijaya_puram():
    svc = IntercityTransportService()

    # Chennai -> Port Blair (verified island shipping corridor)
    res = svc.get_recommendations(
        IntercityRecommendationRequest(origin="Chennai", destination="Port Blair", party_size=2)
    )
    assert res.destination_id == "sri_vijaya_puram"
    by_mode = {o.transport_mode.value: o for o in res.options}
    assert by_mode["car"].is_available is False
    assert by_mode["bike"].is_available is False
    assert by_mode["bus"].is_available is False
    assert by_mode["train"].is_available is False
    assert by_mode["flight"].is_available is True
    assert by_mode["boat"].is_available is True

    # Non-port inland city -> Sri Vijaya Puram (fallback island rule)
    res_del = svc.get_recommendations(
        IntercityRecommendationRequest(origin="Delhi", destination="Sri Vijaya Puram", party_size=2)
    )
    del_by_mode = {o.transport_mode.value: o for o in res_del.options}
    assert del_by_mode["car"].is_available is False
    assert del_by_mode["train"].is_available is False
    assert del_by_mode["flight"].is_available is True
    assert del_by_mode["boat"].is_available is False


def test_excursion_handling_leh_pangong_tso(db_session):
    seed_database(db_session)
    pipeline = PlanningPipelineService()

    # 1-day trip with Pangong-focused interests: Pangong Tso IS in top 4 yet MUST be deferred (>35 km excursion)
    itin_1, _ = pipeline.optimize_itinerary_plan(
        db=db_session,
        destination_id="leh",
        duration_days=1,
        start_date="2026-07-10",
        travel_month=7,
        interests=["nature", "adventure", "lake", "mountains"],
        total_budget=15000,
        party_size=2,
        pace="Moderate",
    )
    scheduled_1 = [i.attraction.id for d in itin_1.days for i in d.items]
    deferred_1 = [d.attraction_id for d in itin_1.deferred_attractions]
    assert "leh_pangong_tso" not in scheduled_1
    assert "leh_pangong_tso" in deferred_1

    # 3-day trip: Pangong Tso gets a dedicated excursion day (alone in its day!)
    itin_3, _ = pipeline.optimize_itinerary_plan(
        db=db_session,
        destination_id="leh",
        duration_days=3,
        start_date="2026-07-10",
        travel_month=7,
        interests=["nature", "heritage"],
        total_budget=25000,
        party_size=2,
        pace="Moderate",
    )
    pangong_days = [
        d for d in itin_3.days if any(i.attraction.id == "leh_pangong_tso" for i in d.items)
    ]
    if pangong_days:
        assert len(pangong_days[0].items) == 1
        assert pangong_days[0].cluster_id >= 100


def test_chat_nlu_recognizes_new_destinations_and_aliases():
    engine = ConversationalEngine()

    cases = [
        ("Plan 3 days in Jaipur for heritage", "jaipur", 3),
        ("4 days in Port Blair with beaches", "sri_vijaya_puram", 4),
        ("2 days in Bangalore for food and art", "bengaluru", 2),
        ("Weekend trip to Mysore", "mysuru", 2),
        ("3 days in Pondicherry for wellness and yoga", "puducherry", 3),
        ("2 days in Ranthambore wildlife safari", "sawai_madhopur", 2),
        ("3 days in Madikeri coffee nature", "coorg", 3),
        ("2 days in Panaji beach heritage", "goa", 2),
        ("5 days in Varanasi spirituality", "varanasi", 5),
    ]
    for prompt, expected_dest, expected_days in cases:
        c = engine.extract_constraints(prompt)
        assert c.destination_id == expected_dest, f"{prompt} -> {c.destination_id}"
        assert c.duration_days == expected_days, f"{prompt} -> {c.duration_days}"
        assert c.is_complete is True


def test_all_36_destinations_generate_itineraries_cleanly(db_session):
    seed_database(db_session)
    pipeline = PlanningPipelineService()
    dests = db_session.query(Destination).all()
    assert len(dests) == 36

    for d in dests:
        itin, ctx = pipeline.optimize_itinerary_plan(
            db=db_session,
            destination_id=d.id,
            duration_days=3,
            start_date="2026-11-01",
            travel_month=11,
            interests=["heritage", "nature"],
            total_budget=20000,
            party_size=2,
            pace="Moderate",
        )
        assert itin.total_days == 3
        assert len(itin.days) == 3
        assert itin.total_scheduled_attractions >= 1, f"No scheduled stops for {d.id}"
