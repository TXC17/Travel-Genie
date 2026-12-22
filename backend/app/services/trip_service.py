"""
Trip and Preference Management Business Logic Service.
"""

from datetime import date, timedelta
from typing import List, Optional
from sqlalchemy.orm import Session
from app.models.trip import Trip, TripPreference
from app.models.destination import Destination
from app.models.collaboration import TripMember
from app.models.accommodation import Accommodation
from app.schemas.trip import (
    TripCreateRequest,
    TripUpdateRequest,
    TripResponse,
    TripDetailResponse,
    TripPreferenceSchema,
    PersistedItinerarySchema,
    PersistedItineraryDaySchema,
    PersistedItineraryItemSchema,
)
from app.schemas.attraction import AttractionResponse
from app.schemas.destination import DestinationResponse
from app.schemas.accommodation import AccommodationResponse
from app.core.exceptions import EntityNotFoundException, TravelGenieException, AuthorizationException


class TripService:
    @staticmethod
    def calculate_trip_days(start_date_str: str, end_date_str: str) -> int:
        """Calculate number of sightseeing days inclusive."""
        d_start = date.fromisoformat(start_date_str)
        d_end = date.fromisoformat(end_date_str)
        if d_end < d_start:
            raise TravelGenieException(
                status_code=400,
                detail="End date cannot be prior to start date."
            )
        days = (d_end - d_start).days + 1
        if days > 14:
            raise TravelGenieException(
                status_code=400,
                detail="Maximum supported trip duration is 14 days."
            )
        return days

    @staticmethod
    def calculate_end_date(start_date_str: str, duration_days: int) -> str:
        """Calculate inclusive trip end date string (YYYY-MM-DD): start_date + (duration_days - 1)."""
        if duration_days < 1:
            raise TravelGenieException(
                status_code=400,
                detail="Duration must be at least 1 day."
            )
        d_start = date.fromisoformat(start_date_str)
        d_end = d_start + timedelta(days=duration_days - 1)
        return d_end.isoformat()

    @staticmethod
    def create_trip(db: Session, user_id: str, request: TripCreateRequest) -> TripResponse:
        """Create a new trip along with nested preferences."""
        # 1. Validate destination exists
        dest = db.query(Destination).filter(Destination.id == request.destination_id).first()
        if not dest:
            raise EntityNotFoundException("Destination", request.destination_id)

        # 2. Compute duration
        num_days = TripService.calculate_trip_days(request.start_date, request.end_date)

        # 3. Generate default title if none provided
        title = request.title or f"{num_days}-Day Trip to {dest.name}"

        # 4. Validate selected accommodation if provided
        selected_acc_id = None
        if request.selected_accommodation_id:
            acc = db.query(Accommodation).filter(
                Accommodation.id == request.selected_accommodation_id,
                Accommodation.is_active == True,
            ).first()
            if not acc:
                raise EntityNotFoundException("Accommodation", request.selected_accommodation_id)
            if acc.destination_id.lower() != request.destination_id.lower():
                raise TravelGenieException(
                    status_code=400,
                    detail=f"Accommodation '{acc.name}' belongs to '{acc.destination_id}', not destination '{request.destination_id}'."
                )
            selected_acc_id = acc.id

        new_trip = Trip(
            creator_id=user_id,
            destination_id=request.destination_id,
            title=title,
            start_date=request.start_date,
            end_date=request.end_date,
            number_of_days=num_days,
            party_size=request.party_size,
            total_budget=request.total_budget,
            selected_accommodation_id=selected_acc_id,
            status="draft",
        )

        # Attach preferences
        prefs_data = request.preferences
        pref = TripPreference(
            interests=prefs_data.interests,
            pace=prefs_data.pace,
            preferred_transport=prefs_data.preferred_transport,
            max_daily_travel_hours=prefs_data.max_daily_travel_hours,
            budget_tier=prefs_data.budget_tier,
        )
        new_trip.preferences = pref

        # Add creator as owner in trip members table
        member = TripMember(user_id=user_id, role="owner")
        new_trip.members.append(member)

        db.add(new_trip)
        db.commit()
        db.refresh(new_trip)

        response = TripResponse.model_validate(new_trip)
        response.preferences = TripPreferenceSchema.model_validate(new_trip.preferences)
        return response

    @staticmethod
    def get_user_trips(db: Session, user_id: str) -> List[TripResponse]:
        """Fetch all trips created by or shared with a user."""
        trips = (
            db.query(Trip)
            .filter(Trip.creator_id == user_id)
            .order_by(Trip.created_at.desc())
            .all()
        )
        result = []
        for t in trips:
            resp = TripResponse.model_validate(t)
            if t.preferences:
                resp.preferences = TripPreferenceSchema.model_validate(t.preferences)
            result.append(resp)
        return result

    @staticmethod
    def get_trip_by_id(db: Session, trip_id: str, user_id: Optional[str] = None) -> TripDetailResponse:
        """Fetch full trip detail by ID, enforcing ownership or trip membership."""
        trip = db.query(Trip).filter(Trip.id == trip_id).first()
        if not trip:
            raise EntityNotFoundException("Trip", trip_id)

        if user_id and trip.creator_id != user_id:
            is_member = any(m.user_id == user_id for m in (trip.members or []))
            if not is_member:
                raise AuthorizationException("Not authorized to view this trip.")

        sorted_itineraries = sorted(
            trip.itineraries or [],
            key=lambda it: (bool(it.is_current), int(it.version or 0), it.created_at.isoformat() if it.created_at else ""),
            reverse=True,
        )

        serialized_itineraries: List[PersistedItinerarySchema] = []
        for it in sorted_itineraries:
            day_schemas: List[PersistedItineraryDaySchema] = []
            for d in sorted(it.days or [], key=lambda x: x.day_number):
                item_schemas: List[PersistedItineraryItemSchema] = []
                for item in sorted(d.items or [], key=lambda x: x.visit_order):
                    item_schemas.append(
                        PersistedItineraryItemSchema(
                            id=item.id,
                            attraction_id=item.attraction_id,
                            visit_order=item.visit_order,
                            arrival_time=item.arrival_time,
                            departure_time=item.departure_time,
                            visit_duration_hours=item.visit_duration_hours,
                            travel_time_from_prev_hours=item.travel_time_from_prev_hours,
                            distance_from_prev_km=item.distance_from_prev_km,
                            item_cost=item.item_cost,
                            crowd_estimate_score=item.crowd_estimate_score,
                            crowd_level=item.crowd_level,
                            visit_notes=item.visit_notes,
                            attraction=AttractionResponse.model_validate(item.attraction) if item.attraction else None,
                        )
                    )
                day_schemas.append(
                    PersistedItineraryDaySchema(
                        id=d.id,
                        day_number=d.day_number,
                        date=d.date,
                        cluster_id=d.cluster_id,
                        day_travel_distance_km=d.day_travel_distance_km,
                        day_travel_duration_hours=d.day_travel_duration_hours,
                        day_sightseeing_duration_hours=d.day_sightseeing_duration_hours,
                        day_estimated_cost=d.day_estimated_cost,
                        recommended_transport=d.recommended_transport,
                        transport_reason=d.transport_reason,
                        items=item_schemas,
                    )
                )
            serialized_itineraries.append(
                PersistedItinerarySchema(
                    id=it.id,
                    trip_id=it.trip_id,
                    version=it.version,
                    is_current=it.is_current,
                    total_estimated_cost=it.total_estimated_cost,
                    total_travel_distance_km=it.total_travel_distance_km,
                    total_travel_duration_hours=it.total_travel_duration_hours,
                    total_sightseeing_duration_hours=it.total_sightseeing_duration_hours,
                    optimization_metrics=it.optimization_metrics or {},
                    explanation_summary=it.explanation_summary,
                    created_at=it.created_at,
                    days=day_schemas,
                )
            )

        response = TripDetailResponse(
            id=trip.id,
            creator_id=trip.creator_id,
            destination_id=trip.destination_id,
            title=trip.title,
            start_date=trip.start_date,
            end_date=trip.end_date,
            number_of_days=trip.number_of_days,
            party_size=trip.party_size,
            total_budget=trip.total_budget,
            status=trip.status,
            invite_code=trip.invite_code,
            selected_accommodation_id=trip.selected_accommodation_id,
            selected_accommodation=AccommodationResponse.model_validate(trip.selected_accommodation) if trip.selected_accommodation else None,
            preferences=TripPreferenceSchema.model_validate(trip.preferences) if trip.preferences else None,
            destination=DestinationResponse.model_validate(trip.destination),
            has_itinerary=len(serialized_itineraries) > 0,
            latest_itinerary_id=serialized_itineraries[0].id if serialized_itineraries else None,
            itineraries=serialized_itineraries,
            created_at=trip.created_at,
        )
        return response

    @staticmethod
    def update_trip_preferences(
        db: Session, trip_id: str, user_id: str, request: TripUpdateRequest
    ) -> TripResponse:
        """Update constraints and preferences for an existing trip."""
        trip = db.query(Trip).filter(Trip.id == trip_id).first()
        if not trip:
            raise EntityNotFoundException("Trip", trip_id)

        if trip.creator_id != user_id:
            raise TravelGenieException(status_code=403, detail="Not authorized to edit this trip.")

        if request.title:
            trip.title = request.title
        if request.party_size:
            trip.party_size = request.party_size
        if request.total_budget:
            trip.total_budget = request.total_budget

        if request.start_date and request.end_date:
            trip.start_date = request.start_date
            trip.end_date = request.end_date
            trip.number_of_days = TripService.calculate_trip_days(request.start_date, request.end_date)

        if request.selected_accommodation_id is not None:
            if request.selected_accommodation_id:
                acc = db.query(Accommodation).filter(
                    Accommodation.id == request.selected_accommodation_id,
                    Accommodation.is_active == True,
                ).first()
                if not acc:
                    raise EntityNotFoundException("Accommodation", request.selected_accommodation_id)
                if acc.destination_id.lower() != trip.destination_id.lower():
                    raise TravelGenieException(
                        status_code=400,
                        detail=f"Accommodation '{acc.name}' belongs to '{acc.destination_id}', not destination '{trip.destination_id}'."
                    )
                trip.selected_accommodation_id = acc.id
            else:
                trip.selected_accommodation_id = None

        if request.preferences:
            if not trip.preferences:
                trip.preferences = TripPreference(trip_id=trip.id)
            trip.preferences.interests = request.preferences.interests
            trip.preferences.pace = request.preferences.pace
            trip.preferences.preferred_transport = request.preferences.preferred_transport
            trip.preferences.max_daily_travel_hours = request.preferences.max_daily_travel_hours
            trip.preferences.budget_tier = request.preferences.budget_tier

        db.commit()
        db.refresh(trip)

        response = TripResponse.model_validate(trip)
        response.preferences = TripPreferenceSchema.model_validate(trip.preferences)
        return response

    @staticmethod
    def delete_trip(db: Session, trip_id: str, user_id: str) -> None:
        """Delete a trip by ID."""
        trip = db.query(Trip).filter(Trip.id == trip_id).first()
        if not trip:
            raise EntityNotFoundException("Trip", trip_id)
        if trip.creator_id != user_id:
            raise TravelGenieException(status_code=403, detail="Not authorized to delete this trip.")

        db.delete(trip)
        db.commit()
