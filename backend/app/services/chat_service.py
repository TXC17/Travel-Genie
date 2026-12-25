"""
Chat, Conversational AI, and Smart Replanning Business Logic Service.
Orchestrates natural language parsing, the deterministic recommendation/clustering/routing pipeline,
diff calculation, and database persistence.
"""

from datetime import date, timedelta
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from app.models.chat import ChatSession, ChatMessage
from app.models.trip import Trip, TripPreference
from app.models.itinerary import Itinerary, ItineraryDay, ItineraryItem
from app.models.destination import Destination
from app.models.attraction import Attraction
from app.algorithms.conversation import ConversationalEngine
from app.algorithms.recommender import MCDMRecommender
from app.algorithms.clustering import SpatialDayClusterer
from app.algorithms.route_optimizer import IntraDayRouteOptimizer
from app.schemas.chat import (
    ChatSessionCreateRequest,
    SendMessageRequest,
    SendMessageResponse,
    ExtractedTripConstraintsSchema,
    ReplanningDiffSchema,
    ConstraintChangeItemSchema,
    RemovedAttractionItemSchema,
    AddedAttractionItemSchema,
    MovedAttractionItemSchema,
)
from app.schemas.optimization import (
    MultiDayTripOptimizationRequest,
    MultiDayTripOptimizationResponse,
)
from app.services.pipeline_service import PlanningPipelineService
from app.core.exceptions import EntityNotFoundException, AuthorizationException


class ChatService:
    def __init__(self):
        self.conversation_engine = ConversationalEngine()
        self.recommender = MCDMRecommender()
        self.clusterer = SpatialDayClusterer()
        self.optimizer = IntraDayRouteOptimizer()
        self.pipeline_service = PlanningPipelineService()

    def create_session(
        self, db: Session, user_id: str, request: ChatSessionCreateRequest
    ) -> ChatSession:
        """Create a new conversational planning session for a user."""
        if request.trip_id:
            trip = db.query(Trip).filter(Trip.id == request.trip_id).first()
            if not trip:
                raise EntityNotFoundException("Trip", request.trip_id)
            if trip.creator_id != user_id:
                raise AuthorizationException("Not authorized to link chat session to this trip")
        session = ChatSession(
            user_id=user_id,
            trip_id=request.trip_id,
            title=request.title or "Trip Planning Chat",
        )
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    def get_user_sessions(self, db: Session, user_id: str) -> List[ChatSession]:
        """List all chat sessions belonging to the user."""
        return (
            db.query(ChatSession)
            .filter(ChatSession.user_id == user_id)
            .order_by(ChatSession.created_at.desc())
            .all()
        )

    def get_session_by_id(self, db: Session, session_id: str, user_id: str) -> ChatSession:
        """Fetch a specific chat session, verifying ownership."""
        session = db.query(ChatSession).filter(ChatSession.id == session_id).first()
        if not session:
            raise EntityNotFoundException("ChatSession", session_id)
        if session.user_id != user_id:
            raise AuthorizationException("Not authorized to access this chat session")
        return session

    def update_session_title(
        self, db: Session, session_id: str, user_id: str, title: str
    ) -> ChatSession:
        """Update the title of a specific chat session."""
        session = self.get_session_by_id(db, session_id, user_id)
        session.title = title.strip() or "Travel Plan"
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    def delete_session(self, db: Session, session_id: str, user_id: str) -> bool:
        """Delete a chat session and its associated messages."""
        session = self.get_session_by_id(db, session_id, user_id)
        db.query(ChatMessage).filter(ChatMessage.session_id == session.id).delete()
        db.delete(session)
        db.commit()
        return True

    def _persist_optimized_itinerary(
        self,
        db: Session,
        user_id: str,
        constraints: ExtractedTripConstraintsSchema,
        itinerary_data: MultiDayTripOptimizationResponse,
        session: ChatSession,
    ) -> str:
        """
        Persist the generated itinerary hierarchy into the database and synchronize
        parent Trip and TripPreference records during conversational replanning.
        """
        # 1. Find or create trip
        trip = None
        if session.trip_id:
            trip = db.query(Trip).filter(Trip.id == session.trip_id).first()

        dest = db.query(Destination).filter(Destination.id == constraints.destination_id).first()
        dest_name = dest.name if dest else (constraints.destination_name or (constraints.destination_id or "Trip").title())

        duration_val = constraints.duration_days or (trip.number_of_days if trip else 3)
        start_date_val = constraints.start_date or (trip.start_date if trip else "2026-11-01")
        end_date_val = PlanningPipelineService.calculate_persisted_end_date(start_date_val, duration_val)

        if not trip:
            trip = Trip(
                creator_id=user_id,
                destination_id=constraints.destination_id or "hampi",
                title=f"{dest_name} {duration_val}-Day Trip",
                start_date=start_date_val,
                end_date=end_date_val,
                number_of_days=duration_val,
                total_budget=constraints.total_budget or 15000.0,
                party_size=constraints.party_size or 1,
            )
            db.add(trip)
            db.flush()

            # Create preferences
            pref = TripPreference(
                trip_id=trip.id,
                interests=constraints.interests or ["heritage"],
                pace=(constraints.pace.capitalize() if constraints.pace else "Moderate"),
                preferred_transport=constraints.preferred_transport or "auto",
                budget_tier=constraints.budget_tier or "standard",
            )
            db.add(pref)
            db.flush()

            session.trip_id = trip.id
        else:
            # Synchronize existing Trip record
            trip.number_of_days = duration_val
            trip.start_date = start_date_val
            trip.end_date = end_date_val
            if constraints.total_budget is not None:
                trip.total_budget = constraints.total_budget
            if constraints.party_size is not None:
                trip.party_size = constraints.party_size
            if constraints.destination_id is not None and constraints.destination_id != trip.destination_id:
                trip.destination_id = constraints.destination_id
                # AUDIT / Safety: Clear incompatible hotel selection when destination changes
                trip.selected_accommodation_id = None

            # Synchronize title if standard title format or duration/destination changed
            trip.title = f"{dest_name} {duration_val}-Day Trip"

            # Synchronize TripPreference
            pref = db.query(TripPreference).filter(TripPreference.trip_id == trip.id).first()
            if not pref:
                pref = TripPreference(
                    trip_id=trip.id,
                    interests=constraints.interests or ["heritage"],
                    pace=(constraints.pace.capitalize() if constraints.pace else "Moderate"),
                    preferred_transport=constraints.preferred_transport or "auto",
                    budget_tier=constraints.budget_tier or "standard",
                )
                db.add(pref)
                db.flush()
            else:
                if constraints.pace is not None:
                    p_val = constraints.pace.capitalize() if isinstance(constraints.pace, str) else constraints.pace
                    if p_val in ["Relaxed", "Moderate", "Intense"]:
                        pref.pace = p_val
                if constraints.preferred_transport is not None:
                    pref.preferred_transport = constraints.preferred_transport
                if constraints.interests is not None and len(constraints.interests) > 0:
                    pref.interests = constraints.interests
                if constraints.budget_tier is not None:
                    pref.budget_tier = constraints.budget_tier
                if constraints.max_daily_travel_hours is not None:
                    pref.max_daily_travel_hours = constraints.max_daily_travel_hours
                if hasattr(pref, "dietary_preference") and hasattr(constraints, "dietary_preference"):
                    d_val = getattr(constraints, "dietary_preference", None)
                    if d_val is not None:
                        setattr(pref, "dietary_preference", d_val)
                db.add(pref)
                db.flush()

            db.add(trip)
            db.flush()

        # Update session title if default
        if session.title in ["New Travel Plan", "Trip Planning Chat", "Trip Planning", ""] or (session.title and "Day Trip" in session.title):
            session.title = f"{dest_name} {duration_val}-Day Trip"
        db.add(session)

        # 2. Delegate itinerary persistence to canonical PlanningPipelineService
        db_itinerary = self.pipeline_service.persist_itinerary(
            db=db,
            trip_id=trip.id,
            itinerary_data=itinerary_data,
        )
        db.commit()
        return db_itinerary.id

    def _compute_replanning_diff(
        self,
        prev_constraints: ExtractedTripConstraintsSchema,
        new_constraints: ExtractedTripConstraintsSchema,
        prev_itinerary: MultiDayTripOptimizationResponse,
        new_itinerary: MultiDayTripOptimizationResponse,
    ) -> ReplanningDiffSchema:
        """
        Compute deterministic structured diff between previous and updated itineraries.
        """
        changes: List[ConstraintChangeItemSchema] = []

        # 1. Compare Constraints
        for field in ["duration_days", "total_budget", "party_size", "pace", "preferred_transport"]:
            old_val = getattr(prev_constraints, field, None)
            new_val = getattr(new_constraints, field, None)
            if old_val != new_val and old_val is not None and new_val is not None:
                changes.append(
                    ConstraintChangeItemSchema(field=field, old_value=old_val, new_value=new_val)
                )

        # 2. Compare Attraction Sets & Daily Placements
        prev_attraction_days: Dict[str, Tuple[str, int]] = {}
        for day in prev_itinerary.days:
            for item in day.items:
                prev_attraction_days[item.attraction.id] = (item.attraction.name, day.day_number)

        new_attraction_days: Dict[str, Tuple[str, int]] = {}
        for day in new_itinerary.days:
            for item in day.items:
                new_attraction_days[item.attraction.id] = (item.attraction.name, day.day_number)

        removed: List[RemovedAttractionItemSchema] = []
        for a_id, (name, day_num) in prev_attraction_days.items():
            if a_id not in new_attraction_days:
                reason = "Removed due to reduced trip duration or budget/time limit adjustment."
                removed.append(RemovedAttractionItemSchema(attraction_id=a_id, name=name, reason=reason))

        added: List[AddedAttractionItemSchema] = []
        for a_id, (name, day_num) in new_attraction_days.items():
            if a_id not in prev_attraction_days:
                reason = "Added to fill optimal daily schedule capacity."
                added.append(AddedAttractionItemSchema(attraction_id=a_id, name=name, day_number=day_num, reason=reason))

        moved: List[MovedAttractionItemSchema] = []
        for a_id, (name, new_day) in new_attraction_days.items():
            if a_id in prev_attraction_days:
                old_day = prev_attraction_days[a_id][1]
                if old_day != new_day:
                    moved.append(MovedAttractionItemSchema(attraction_id=a_id, name=name, from_day=old_day, to_day=new_day))

        # 3. Numeric Deltas
        dist_diff = round(new_itinerary.total_travel_distance_km - prev_itinerary.total_travel_distance_km, 2)
        time_diff = round(new_itinerary.total_travel_duration_hours - prev_itinerary.total_travel_duration_hours, 2)
        cost_diff = round(new_itinerary.total_estimated_cost - prev_itinerary.total_estimated_cost, 2)

        reasoning = []
        if changes:
            reasoning.append(f"Updated constraints ({len(changes)} modified)")
        if removed:
            reasoning.append(f"Pruned {len(removed)} attractions to accommodate new limits")
        if moved:
            reasoning.append(f"Re-clustered and moved {len(moved)} attractions across days")

        return ReplanningDiffSchema(
            is_replanned=True,
            changed_constraints=changes,
            removed_attractions=removed,
            added_attractions=added,
            moved_attractions=moved,
            distance_change_km=dist_diff,
            travel_time_change_hours=time_diff,
            budget_change=cost_diff,
            reasoning=reasoning,
        )

    def process_message(
        self, db: Session, session_id: str, user_id: str, request: SendMessageRequest
    ) -> SendMessageResponse:
        """
        Process incoming conversational request, orchestrating NLU, pipeline execution,
        smart replanning diffing, itinerary persistence, and factual explanation generation.
        """
        session = self.get_session_by_id(db, session_id, user_id)

        # 1. Save User Message
        user_msg = ChatMessage(
            session_id=session.id,
            sender="user",
            content=request.content,
            extracted_constraints={},
        )
        db.add(user_msg)
        db.commit()
        db.refresh(user_msg)

        # 2. Retrieve session history & previous state
        prev_constraints = None
        prev_itinerary_data = None

        past_msgs = (
            db.query(ChatMessage)
            .filter(ChatMessage.session_id == session.id)
            .order_by(ChatMessage.created_at.asc())
            .all()
        )

        for m in past_msgs:
            if m.extracted_constraints and isinstance(m.extracted_constraints, dict):
                if m.extracted_constraints.get("destination_id"):
                    prev_constraints = ExtractedTripConstraintsSchema.model_validate(m.extracted_constraints)

        # 3. Check for pure greetings / small-talk / help when user is not specifying new constraints
        is_greeting = self.conversation_engine.is_pure_greeting(request.content)
        is_thanks = self.conversation_engine.is_pure_thanks(request.content)
        is_help = self.conversation_engine.is_help_query(request.content)

        if is_thanks:
            reply_text = "You're very welcome! 😊 Let me know if you would like to adjust any stops, change your travel pace, or plan another trip."
            assistant_msg = ChatMessage(
                session_id=session.id,
                sender="assistant",
                content=reply_text,
                extracted_constraints=prev_constraints.model_dump() if prev_constraints else {},
            )
            db.add(assistant_msg)
            db.commit()
            db.refresh(assistant_msg)
            return SendMessageResponse(
                session_id=session.id,
                message_id=assistant_msg.id,
                sender="assistant",
                content=reply_text,
                extracted_constraints=prev_constraints or ExtractedTripConstraintsSchema(is_complete=False, missing_fields=["destination", "duration_days"]),
                itinerary=None,
                is_clarification=True,
                clarification_question=reply_text,
            )

        if is_help:
            dest_count = len(self.conversation_engine.KNOWN_DESTINATIONS)
            reply_text = (
                f"I am Travel Genie! 🧞‍♂️ I build mathematically optimal, time-feasible itineraries across {dest_count} Indian destinations "
                "(including Hampi, Mumbai, Jaipur, Varanasi, Leh, Manali, Kochi, Puducherry, Goa, Coorg, Dandeli, and more) "
                "using Multi-Criteria Scoring (MCDM), Spatial K-Means clustering, and Google OR-Tools.\n\n"
                "To get started, tell me your destination and duration (e.g. *'Plan a 3-day Jaipur trip with auto and ₹15,000 budget'*)."
            )
            assistant_msg = ChatMessage(
                session_id=session.id,
                sender="assistant",
                content=reply_text,
                extracted_constraints=prev_constraints.model_dump() if prev_constraints else {},
            )
            db.add(assistant_msg)
            db.commit()
            db.refresh(assistant_msg)
            return SendMessageResponse(
                session_id=session.id,
                message_id=assistant_msg.id,
                sender="assistant",
                content=reply_text,
                extracted_constraints=prev_constraints or ExtractedTripConstraintsSchema(is_complete=False, missing_fields=["destination", "duration_days"]),
                itinerary=None,
                is_clarification=True,
                clarification_question=reply_text,
            )

        if is_greeting and prev_constraints and prev_constraints.is_complete:
            dest_name = prev_constraints.destination_name or prev_constraints.destination_id.title()
            reply_text = (
                f"Hello! 👋 How can I help you with your {dest_name} trip? "
                f"You can ask to change days (e.g. *'make it 2 days'*), adjust budget (e.g. *'budget below 12000'*), or change transport mode."
            )
            assistant_msg = ChatMessage(
                session_id=session.id,
                sender="assistant",
                content=reply_text,
                extracted_constraints=prev_constraints.model_dump(),
            )
            db.add(assistant_msg)
            db.commit()
            db.refresh(assistant_msg)
            return SendMessageResponse(
                session_id=session.id,
                message_id=assistant_msg.id,
                sender="assistant",
                content=reply_text,
                extracted_constraints=prev_constraints,
                itinerary=None,
                is_clarification=True,
                clarification_question=reply_text,
            )

        # 4. NLU Constraint Extraction
        current_constraints = self.conversation_engine.extract_constraints(
            request.content, previous_constraints=prev_constraints
        )

        # 4b. Handle deterministic informational budget/accommodation queries without overwriting trip state
        special_intent = self.conversation_engine.detect_budget_or_stay_intent(request.content)
        existing_t = db.query(Trip).filter(Trip.id == session.trip_id).first() if session.trip_id else None
        if special_intent and (current_constraints.destination_id or (prev_constraints and prev_constraints.destination_id) or (existing_t and existing_t.destination_id)):
            from datetime import date, timedelta
            from app.core.money import format_inr, calculate_nights, calculate_checkout_date_for_nights
            from app.schemas.budget import BudgetEstimateRequest
            from app.schemas.accommodation import AccommodationRecommendationRequest
            from app.services.budget_estimation_service import BudgetEstimationService
            from app.services.accommodation_service import AccommodationService

            q_dest = (
                current_constraints.destination_id
                or (prev_constraints.destination_id if prev_constraints else None)
                or (existing_t.destination_id if existing_t else None)
            )
            q_days = (
                current_constraints.duration_days
                or (prev_constraints.duration_days if prev_constraints else None)
                or (existing_t.number_of_days if existing_t else 3)
                or 3
            )
            q_party = (
                current_constraints.party_size
                or (prev_constraints.party_size if prev_constraints else None)
                or (existing_t.party_size if existing_t else 1)
                or 1
            )
            q_budget = (
                current_constraints.total_budget
                or (prev_constraints.total_budget if prev_constraints else None)
                or (existing_t.total_budget if existing_t else None)
            )
            q_start = (
                current_constraints.start_date
                or (prev_constraints.start_date if prev_constraints else None)
                or (str(existing_t.start_date) if existing_t and existing_t.start_date else "2026-11-01")
                or "2026-11-01"
            )
            q_acc_id = existing_t.selected_accommodation_id if (existing_t and existing_t.destination_id == q_dest) else None

            budget_svc = BudgetEstimationService()
            est = budget_svc.estimate_budget(
                db=db,
                request=BudgetEstimateRequest(
                    destination_id=q_dest,
                    party_size=q_party,
                    duration_days=q_days,
                    selected_total_budget=q_budget,
                    start_date=q_start,
                    selected_accommodation_id=q_acc_id,
                    preferred_transport=current_constraints.preferred_transport or "auto",
                    trip_id=session.trip_id if existing_t else None,
                ),
            )

            reply_text = None
            if special_intent == "minimum_budget_query":
                min_b = est.minimum_estimated_budget
                rec_b = est.recommended_budget
                prem_b = est.premium_estimated_budget
                if min_b is not None:
                    reply_text = (
                        f"💰 **Estimated Budget for {est.destination_name}** ({q_party} traveller{'s' if q_party > 1 else ''}, {q_days} day{'s' if q_days > 1 else ''}, {est.nights} night{'s' if est.nights != 1 else ''}):\n"
                        f"• **Minimum Estimated**: {format_inr(min_b)} (~{format_inr(min_b / q_party)}/person)\n"
                        f"• **Recommended**: {format_inr(rec_b or min_b)} (~{format_inr((rec_b or min_b) / q_party)}/person)\n"
                        f"• **Premium**: {format_inr(prem_b or rec_b or min_b)} (~{format_inr((prem_b or rec_b or min_b) / q_party)}/person)\n\n"
                        f"*Note: {'Partial estimate — ' + ', '.join(est.missing_cost_components).replace('_', ' ') + ' excluded/unverified.' if est.missing_cost_components else 'All core categories included.'} "
                        "Meals & incidentals are Tier 2 benchmark assumptions.*"
                    )
                else:
                    reply_text = f"Accommodation pricing data is unavailable for {est.destination_name}, so a complete minimum budget cannot be verified."
            elif special_intent == "per_person_cost_query":
                ref_budget = q_budget if q_budget is not None else est.recommended_budget
                if ref_budget is not None:
                    pp = ref_budget / q_party
                    pp_day = pp / q_days
                    reply_text = (
                        f"🧮 **Per-Person Breakdown for {est.destination_name}** ({q_party} traveller{'s' if q_party > 1 else ''}, {q_days} day{'s' if q_days > 1 else ''}):\n"
                        f"• **Total Group Budget**: {format_inr(ref_budget)}\n"
                        f"• **Per Traveller**: {format_inr(pp)}\n"
                        f"• **Per Traveller Per Day**: {format_inr(pp_day)}\n"
                        f"• **Estimated Total Expenditure**: {format_inr(est.estimated_total_expenditure or 0)} ({est.estimate_completeness.replace('_', ' ')})\n"
                        + (f"• **Remaining / Shortfall**: {format_inr(est.remaining_budget)} left" if (est.remaining_budget or 0) >= 0 else f"• **Shortfall**: Needs an additional {format_inr(est.budget_shortfall or 0)}")
                    )
            elif special_intent in (
                "cheapest_accommodation",
                "cheapest_good_reviews",
                "central_accommodation",
                "luxury_accommodation",
                "moderate_accommodation",
                "hostel_under_budget",
                "highest_rated_affordable",
                "family_accommodation",
            ):
                if est.nights == 0:
                    reply_text = f"No overnight accommodation is normally required for this 1-day {est.destination_name} itinerary."
                else:
                    import re as _re
                    checkout = calculate_checkout_date_for_nights(q_start, est.nights)
                    cat_filter = None
                    sort_mode = "recommended"
                    dorm_only = False
                    fam_only = False
                    max_ppn = None
                    within_only = False
                    title = f"Recommended Stays in {est.destination_name}"

                    if special_intent == "cheapest_accommodation":
                        sort_mode = "price_asc"
                        title = f"Cheapest Suitable Stay in {est.destination_name}"
                    elif special_intent == "cheapest_good_reviews":
                        sort_mode = "best_value"
                        cat_filter = "ultra_budget"
                        title = f"Affordable Well-Reviewed Stays in {est.destination_name}"
                    elif special_intent == "central_accommodation":
                        sort_mode = "lowest_travel"
                        title = f"Centrally Located Stays in {est.destination_name}"
                    elif special_intent == "luxury_accommodation":
                        cat_filter = "ultra_luxury"
                        sort_mode = "rating_desc"
                        title = f"Ultra-Luxury Stays in {est.destination_name}"
                    elif special_intent == "moderate_accommodation":
                        cat_filter = "moderate"
                        sort_mode = "recommended"
                        title = f"Moderate / Mid-Range Stays in {est.destination_name}"
                    elif special_intent == "hostel_under_budget":
                        dorm_only = True
                        sort_mode = "price_asc"
                        cap_m = _re.search(r"(?:below|under|less\s+than|max)\s*(?:₹|rs\.?|inr)?\s*(\d{3,6})", request.content.lower())
                        if cap_m:
                            max_ppn = float(cap_m.group(1))
                        title = f"Budget Hostels & Dorms in {est.destination_name}" + (f" (under {format_inr(max_ppn)}/night)" if max_ppn else "")
                    elif special_intent == "highest_rated_affordable":
                        sort_mode = "rating_desc"
                        within_only = q_budget is not None
                        title = f"Highest-Rated Affordable Stays in {est.destination_name}"
                    elif special_intent == "family_accommodation":
                        fam_only = True
                        sort_mode = "recommended"
                        title = f"Family-Friendly Stays in {est.destination_name}"

                    acc_res = AccommodationService.get_recommendations(
                        db=db,
                        request=AccommodationRecommendationRequest(
                            destination_id=q_dest,
                            check_in_date=q_start,
                            check_out_date=checkout,
                            party_size=q_party,
                            total_budget=q_budget,
                            category=cat_filter,
                            sort_by=sort_mode,
                            dormitories_only=dorm_only,
                            family_friendly=fam_only,
                            max_price_per_night=max_ppn,
                            within_budget_only=within_only,
                            trip_id=session.trip_id if existing_t else None,
                        ),
                    )
                    recs = acc_res.recommendations[:3]
                    if special_intent == "cheapest_accommodation" and acc_res.lowest_cost_option:
                        low = acc_res.lowest_cost_option
                        unit_lbl = low.pricing_unit
                        units = low.beds_needed if (low.pricing_model == "per_bed" and low.beds_needed) else low.rooms_needed
                        rate_val = (low.accommodation.price_per_bed if (low.pricing_model == "per_bed" and low.accommodation.price_per_bed) else low.price_per_night)
                        reply_text = (
                            f"🏨 **{title}** ({q_party} traveller{'s' if q_party > 1 else ''}, {est.nights} night{'s' if est.nights != 1 else ''}):\n"
                            f"• **{low.accommodation.name}** ({low.category})\n"
                            f"• **Requirement**: {units} {unit_lbl}{'s' if units != 1 else ''} × {format_inr(rate_val)}/{unit_lbl}/night × {low.nights} night{'s' if low.nights != 1 else ''}\n"
                            f"• **Total Estimated Stay Cost**: {format_inr(low.total_cost)} ({format_inr(low.stay_cost_per_traveler or 0)}/traveller)\n"
                            f"• **Rating**: {low.rating_display or 'Guest ratings unavailable'}\n"
                            + (f"• **Budget Status**: {'Within budget' if low.is_within_total_budget else f'Exceeds total budget by {format_inr(low.budget_shortfall or 0)}'}\n" if q_budget is not None else "")
                            + f"\n*{acc_res.availability_disclaimer}*"
                        )
                    elif recs:
                        lines = [
                            f"🏨 **{title}** ({q_party} traveller{'s' if q_party > 1 else ''}, {est.nights} night{'s' if est.nights != 1 else ''}):"
                        ]
                        for idx, it in enumerate(recs, 1):
                            unit_lbl = it.pricing_unit
                            units = it.beds_needed if (it.pricing_model == "per_bed" and it.beds_needed) else it.rooms_needed
                            rate_val = (it.accommodation.price_per_bed if (it.pricing_model == "per_bed" and it.accommodation.price_per_bed) else it.price_per_night)
                            loc_str = f" · ~{it.estimated_distance_to_activity_center_km} km from itinerary center" if it.estimated_distance_to_activity_center_km is not None else ""
                            bud_str = ""
                            if q_budget is not None and it.is_within_total_budget is not None:
                                bud_str = " · Within budget" if it.is_within_total_budget else f" · Over by {format_inr(it.budget_shortfall or 0)}"
                            lines.append(
                                f"{idx}. **{it.accommodation.name}** ({it.category}) — {format_inr(it.total_cost)} total "
                                f"({units} {unit_lbl}{'s' if units != 1 else ''} × {format_inr(rate_val)}/{unit_lbl}/night) · "
                                f"{it.rating_display or 'Guest ratings unavailable'}{loc_str}{bud_str}"
                            )
                        lines.append(
                            "\n*Note: No active itinerary is linked to this chat session, so stays are not ranked by route transit distance.*"
                            if (special_intent == "central_accommodation" and not acc_res.is_itinerary_aware)
                            else ""
                        )
                        lines.append(f"\n*Your current saved hotel selection has NOT been changed. {acc_res.availability_disclaimer}*")
                        reply_text = "\n".join(line for line in lines if line)
                    else:
                        reply_text = acc_res.status_message or f"No matching accommodations were found in {est.destination_name}."
            elif special_intent == "increase_budget_unspecified":
                suggested = est.recommended_budget or est.minimum_estimated_budget
                if suggested is not None:
                    reply_text = (
                        f"You didn't specify a target budget amount. For **{q_party} traveller{'s' if q_party > 1 else ''}** across **{q_days} day{'s' if q_days > 1 else ''}** in **{est.destination_name}**, "
                        f"the estimated **Minimum** is **{format_inr(est.minimum_estimated_budget or suggested)}** and **Recommended** is **{format_inr(suggested)}**.\n\n"
                        f"Reply with an amount (for example: *\"Increase my budget to {format_inr(suggested)}\"* or *\"Increase my budget to 2 lakhs\"*) and I will update your itinerary."
                    )

            if reply_text:
                merged_for_save = prev_constraints if prev_constraints else current_constraints
                assistant_msg = ChatMessage(
                    session_id=session.id,
                    sender="assistant",
                    content=reply_text,
                    extracted_constraints=merged_for_save.model_dump(),
                )
                db.add(assistant_msg)
                db.commit()
                db.refresh(assistant_msg)
                return SendMessageResponse(
                    session_id=session.id,
                    message_id=assistant_msg.id,
                    sender="assistant",
                    content=reply_text,
                    extracted_constraints=merged_for_save,
                    itinerary=None,
                    is_clarification=True,
                    clarification_question=reply_text,
                )

        user_msg.extracted_constraints = current_constraints.model_dump()
        db.add(user_msg)
        db.commit()

        # 5. Clarification check
        if not current_constraints.is_complete:
            clarification_text = current_constraints.clarification_question or (
                "Could you specify which destination you'd like to visit and for how many days?"
            )
            assistant_msg = ChatMessage(
                session_id=session.id,
                sender="assistant",
                content=clarification_text,
                extracted_constraints=current_constraints.model_dump(),
            )
            db.add(assistant_msg)
            db.commit()
            db.refresh(assistant_msg)

            return SendMessageResponse(
                session_id=session.id,
                message_id=assistant_msg.id,
                sender="assistant",
                content=clarification_text,
                extracted_constraints=current_constraints,
                itinerary=None,
                is_clarification=True,
                clarification_question=clarification_text,
            )

        # 5. Deterministic Pipeline Execution via Canonical PlanningPipelineService
        dest_id = current_constraints.destination_id or "hampi"
        duration_k = current_constraints.duration_days or 3
        transport = current_constraints.preferred_transport or "auto"
        pace = current_constraints.pace or "Moderate"
        budget = current_constraints.total_budget or 15000.0
        party_size = current_constraints.party_size or 1
        start_date = current_constraints.start_date or "2026-11-01"
        current_constraints.start_date = start_date

        # Check if an existing trip in this session has selected an accommodation (only reuse if same destination!)
        existing_trip = None
        if session.trip_id:
            existing_trip = db.query(Trip).filter(Trip.id == session.trip_id).first()
        selected_acc_id = (
            existing_trip.selected_accommodation_id
            if (existing_trip and existing_trip.destination_id == dest_id)
            else None
        )

        optimized_itinerary, _ = self.pipeline_service.optimize_itinerary_plan(
            db=db,
            destination_id=dest_id,
            duration_days=duration_k,
            start_date=start_date,
            travel_month=current_constraints.travel_month or 11,
            interests=current_constraints.interests or ["heritage"],
            total_budget=budget,
            party_size=party_size,
            preferred_transport=transport,
            pace=pace,
            selected_accommodation_id=selected_acc_id,
            return_to_accommodation=True,
        )

        # 6. Smart Replanning Diff
        replanning_diff = None
        if prev_constraints and prev_constraints.is_complete and session.trip_id:
            # Reconstruct previous itinerary summary from DB if available
            prev_db_itinerary = (
                db.query(Itinerary)
                .filter(Itinerary.trip_id == session.trip_id)
                .order_by(Itinerary.version.desc())
                .first()
            )
            if prev_db_itinerary:
                # We have a valid prior itinerary state to compare against
                replanning_diff = self._compute_replanning_diff_from_db(
                    prev_constraints, current_constraints, prev_db_itinerary, optimized_itinerary
                )

        # 7. Itinerary Persistence
        persisted_id = self._persist_optimized_itinerary(
            db=db,
            user_id=user_id,
            constraints=current_constraints,
            itinerary_data=optimized_itinerary,
            session=session,
        )
        optimized_itinerary.trip_id = session.trip_id

        # 8. Natural Language Explanation
        explanation = self.conversation_engine.generate_explanation(
            itinerary=optimized_itinerary,
            replanning_diff=replanning_diff,
        )

        # 9. Save Assistant Message
        assistant_msg = ChatMessage(
            session_id=session.id,
            sender="assistant",
            content=explanation,
            extracted_constraints=current_constraints.model_dump(),
        )
        db.add(assistant_msg)
        db.commit()
        db.refresh(assistant_msg)

        return SendMessageResponse(
            session_id=session.id,
            message_id=assistant_msg.id,
            sender="assistant",
            content=explanation,
            extracted_constraints=current_constraints,
            itinerary=optimized_itinerary,
            persisted_itinerary_id=persisted_id,
            replanning_diff=replanning_diff,
            is_clarification=False,
            clarification_question=None,
        )

    def _compute_replanning_diff_from_db(
        self,
        prev_constraints: ExtractedTripConstraintsSchema,
        new_constraints: ExtractedTripConstraintsSchema,
        prev_db_itinerary: Itinerary,
        new_itinerary: MultiDayTripOptimizationResponse,
    ) -> ReplanningDiffSchema:
        """
        Compute diff between previous database itinerary and newly optimized itinerary.
        """
        changes = []
        for field in ["duration_days", "total_budget", "party_size", "pace", "preferred_transport"]:
            old_val = getattr(prev_constraints, field, None)
            new_val = getattr(new_constraints, field, None)
            if old_val != new_val and old_val is not None and new_val is not None:
                changes.append(
                    ConstraintChangeItemSchema(field=field, old_value=old_val, new_value=new_val)
                )

        # Extract previous stops
        prev_stops: Dict[str, int] = {}
        for day in prev_db_itinerary.days:
            for item in day.items:
                prev_stops[item.attraction_id] = day.day_number

        # Extract new stops
        new_stops: Dict[str, Tuple[str, int]] = {}
        for day in new_itinerary.days:
            for item in day.items:
                new_stops[item.attraction.id] = (item.attraction.name, day.day_number)

        removed = []
        for a_id, old_day in prev_stops.items():
            if a_id not in new_stops:
                removed.append(
                    RemovedAttractionItemSchema(
                        attraction_id=a_id,
                        name=a_id.replace("_", " ").title(),
                        reason="Adjusted due to duration/budget replanning.",
                    )
                )

        moved = []
        for a_id, (name, new_day) in new_stops.items():
            if a_id in prev_stops:
                old_day = prev_stops[a_id]
                if old_day != new_day:
                    moved.append(
                        MovedAttractionItemSchema(attraction_id=a_id, name=name, from_day=old_day, to_day=new_day)
                    )

        dist_diff = round(new_itinerary.total_travel_distance_km - prev_db_itinerary.total_travel_distance_km, 2)
        time_diff = round(new_itinerary.total_travel_duration_hours - prev_db_itinerary.total_travel_duration_hours, 2)
        cost_diff = round(new_itinerary.total_estimated_cost - prev_db_itinerary.total_estimated_cost, 2)

        return ReplanningDiffSchema(
            is_replanned=True,
            changed_constraints=changes,
            removed_attractions=removed,
            added_attractions=[],
            moved_attractions=moved,
            distance_change_km=dist_diff,
            travel_time_change_hours=time_diff,
            budget_change=cost_diff,
            reasoning=[f"Updated itinerary following changes to {', '.join([c.field for c in changes])}"],
        )
