"""
Deterministic Accommodation Recommendation Service.
Provides multi-criteria ranking, room capacity calculations,
strict stay date validation, transparent multi-category budget accounting,
and explainable stay recommendations.
"""

import json
import math
from datetime import date
from pathlib import Path
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models.accommodation import Accommodation
from app.models.destination import Destination
from app.schemas.accommodation import (
    AVAILABILITY_DISCLAIMER,
    AccommodationResponse,
    AccommodationRecommendationRequest,
    AccommodationRecommendationItem,
    AccommodationBudgetContext,
    AccommodationRecommendationResponse,
)
from app.core.money import calculate_rooms_required, format_inr, round_inr


def get_data_dir() -> Path:
    """Resolve absolute path to project data directory."""
    backend_dir = Path(__file__).resolve().parent.parent.parent
    root_data_dir = backend_dir.parent / "data"
    if root_data_dir.exists():
        return root_data_dir
    local_data_dir = backend_dir / "data"
    if local_data_dir.exists():
        return local_data_dir
    raise FileNotFoundError("Could not locate data directory")


class AccommodationService:
    ROAD_WINDING_FACTOR = 1.30

    @classmethod
    def calculate_estimated_road_distance(
        cls, lat1: float, lon1: float, lat2: float, lon2: float
    ) -> float:
        """
        Estimate road distance in kilometers using Haversine formula
        multiplied by empirical ROAD_WINDING_FACTOR = 1.30.
        """
        if lat1 == lat2 and lon1 == lon2:
            return 0.0
        R = 6371.0  # Earth radius km
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        dphi = math.radians(lat2 - lat1)
        dlambda = math.radians(lon2 - lon1)
        a = (
            math.sin(dphi / 2.0) ** 2
            + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
        )
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))
        return round(R * c * cls.ROAD_WINDING_FACTOR, 3)

    @classmethod
    def _extract_itinerary_day_waypoints(
        cls, db: Session, request: AccommodationRecommendationRequest
    ) -> List[List[Dict[str, Any]]]:
        """
        Extract ordered attraction coordinates per day from either:
        1. request.itinerary_days (passed directly from client or pipeline)
        2. request.itinerary_id (queried from DB)
        3. request.trip_id (queried from DB)
        Returns a list of days, where each day is a list of attraction dicts with 'latitude', 'longitude', 'name'.
        """
        day_waypoints: List[List[Dict[str, Any]]] = []

        if request.itinerary_days:
            for day in request.itinerary_days:
                if str(day.get("day_type") or "").upper() in ("LEISURE_DAY", "REST_DAY"):
                    continue
                items = day.get("items") or []
                ordered_attrs = day.get("ordered_attractions") or []
                day_coords = []
                if items:
                    for item in sorted(items, key=lambda x: x.get("visit_order", 0)):
                        attr = item.get("attraction") or {}
                        lat = attr.get("latitude")
                        lon = attr.get("longitude")
                        if lat is not None and lon is not None:
                            day_coords.append({
                                "latitude": float(lat),
                                "longitude": float(lon),
                                "name": attr.get("name", "Attraction"),
                            })
                elif ordered_attrs:
                    for attr in ordered_attrs:
                        lat = attr.get("latitude")
                        lon = attr.get("longitude")
                        if lat is not None and lon is not None:
                            day_coords.append({
                                "latitude": float(lat),
                                "longitude": float(lon),
                                "name": attr.get("name", "Attraction"),
                            })
                if day_coords:
                    day_waypoints.append(day_coords)

        if not day_waypoints and (request.itinerary_id or request.trip_id):
            from app.models.itinerary import Itinerary

            itin = None
            if request.itinerary_id:
                itin = db.query(Itinerary).filter(Itinerary.id == request.itinerary_id).first()
            if not itin and request.trip_id:
                itin = (
                    db.query(Itinerary)
                    .filter(Itinerary.trip_id == request.trip_id)
                    .order_by(Itinerary.is_current.desc(), Itinerary.version.desc(), Itinerary.created_at.desc())
                    .first()
                )

            if itin and itin.days:
                for d in sorted(itin.days, key=lambda x: x.day_number):
                    if str(getattr(d, "day_type", None) or "").upper() in ("LEISURE_DAY", "REST_DAY"):
                        continue
                    day_coords = []
                    for item in sorted(d.items, key=lambda x: x.visit_order):
                        if (
                            item.attraction
                            and item.attraction.latitude is not None
                            and item.attraction.longitude is not None
                        ):
                            day_coords.append({
                                "latitude": float(item.attraction.latitude),
                                "longitude": float(item.attraction.longitude),
                                "name": item.attraction.name,
                            })
                    if day_coords:
                        day_waypoints.append(day_coords)

        return day_waypoints

    @staticmethod
    def _load_fallback_accommodations(destination_id: str) -> List[Dict[str, Any]]:
        """Load curated benchmark accommodations from JSON if database table is unpopulated."""
        try:
            data_dir = get_data_dir()
            acc_file = data_dir / "accommodations.json"
            if acc_file.exists():
                with open(acc_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    return [
                        item for item in data
                        if item.get("destination_id", "").lower() == destination_id.lower()
                        and item.get("is_active", True)
                    ]
        except Exception:
            pass
        return []

    @classmethod
    def normalize_category(cls, category: Optional[str]) -> Optional[str]:
        """Normalize category filter key."""
        if not category:
            return None
        c = category.strip().lower()
        if c in ("all", "all stays", "*", "any"):
            return "all"
        if c in ("ultra_luxury", "ultra-luxury", "luxury", "ultraluxury"):
            return "ultra_luxury"
        if c in ("ultra_budget", "ultra-budget", "budget", "ultrabudget"):
            return "ultra_budget"
        if c in ("moderate", "mid_range", "mid-range", "moderate / mid-range", "standard"):
            return "moderate"
        return c

    @classmethod
    def get_accommodations_for_destination(
        cls,
        db: Session,
        destination_id: str,
        budget_tier: Optional[str] = None,
        category: Optional[str] = None,
        min_rating: Optional[float] = None,
        max_price_per_night: Optional[float] = None,
        accommodation_type: Optional[str] = None,
    ) -> List[AccommodationResponse]:
        """Fetch filtered accommodations from DB or fallback JSON (alias-aware)."""
        from app.services.destination_service import DestinationService
        dest_norm = DestinationService.resolve_destination_id(destination_id.strip().lower())
        query = db.query(Accommodation).filter(
            Accommodation.destination_id == dest_norm,
            Accommodation.is_active == True,
        )

        if max_price_per_night is not None:
            query = query.filter(Accommodation.price_per_night <= max_price_per_night)
        if accommodation_type is not None:
            query = query.filter(Accommodation.accommodation_type.ilike(f"%{accommodation_type}%"))

        db_records = query.all()

        if db_records:
            results = [AccommodationResponse.model_validate(r) for r in db_records]
        else:
            # Fallback to curated JSON file
            raw_data = cls._load_fallback_accommodations(dest_norm)
            results = []
            for item in raw_data:
                if max_price_per_night is not None and item.get("price_per_night", 0) > max_price_per_night:
                    continue
                if accommodation_type is not None and accommodation_type.lower() not in item.get("accommodation_type", "").lower():
                    continue
                results.append(AccommodationResponse(**item))

        # Apply min_rating AFTER sanitizing unavailable-rating storage sentinels to None
        if min_rating is not None:
            results = [
                r for r in results
                if r.rating is not None
                and r.rating_status != "unavailable"
                and r.rating >= min_rating
            ]

        # Filter by category if requested
        if category:
            cat_norm = cls.normalize_category(category)
            if cat_norm == "ultra_luxury":
                results = [r for r in results if r.category == "Ultra-Luxury"]
            elif cat_norm == "ultra_budget":
                results = [r for r in results if r.category == "Ultra-Budget"]
            elif cat_norm == "moderate":
                results = [r for r in results if r.category == "Moderate / Mid-Range"]
        elif budget_tier:
            # Filter by legacy budget tier if requested
            tier_upper = budget_tier.upper()
            filtered = []
            for r in results:
                price = r.price_per_night
                if tier_upper == "BUDGET" and price <= 3200:
                    filtered.append(r)
                elif tier_upper == "STANDARD" and 2200 <= price <= 8000:
                    filtered.append(r)
                elif tier_upper == "LUXURY" and price >= 6000:
                    filtered.append(r)
            if filtered:
                results = filtered

        return results

    @classmethod
    def get_accommodation_by_id(cls, db: Session, accommodation_id: str) -> Optional[AccommodationResponse]:
        """Retrieve single accommodation by ID."""
        record = db.query(Accommodation).filter(Accommodation.id == accommodation_id).first()
        if record:
            return AccommodationResponse.model_validate(record)

        # Fallback search in JSON
        try:
            data_dir = get_data_dir()
            acc_file = data_dir / "accommodations.json"
            if acc_file.exists():
                with open(acc_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    for item in data:
                        if item.get("id") == accommodation_id:
                            return AccommodationResponse(**item)
        except Exception:
            pass
        return None

    @classmethod
    def get_recommendations(
        cls,
        db: Session,
        request: AccommodationRecommendationRequest,
    ) -> AccommodationRecommendationResponse:
        """
        Deterministic multi-criteria accommodation recommendation engine.
        Calculates nights, required rooms, total stay cost, budget fit, and transparent explanations.
        Validates date ranges strictly (at least 1 night) and accounts for budget components accurately.
        """
        from app.services.destination_service import DestinationService
        dest_norm = DestinationService.resolve_destination_id(request.destination_id.strip().lower())

        # Destination display name
        dest_obj = db.query(Destination).filter(Destination.id == dest_norm).first()
        destination_name = dest_obj.name if dest_obj else dest_norm.replace("_", " ").title()

        # 1. Strict stay duration & nights validation
        try:
            d_in = date.fromisoformat(str(request.check_in_date))
            d_out = date.fromisoformat(str(request.check_out_date))
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Dates must be in valid ISO YYYY-MM-DD format: {exc}")

        delta_days = (d_out - d_in).days
        if delta_days <= 0:
            raise ValueError(
                f"Invalid date range: check_out_date ({request.check_out_date}) must be strictly after "
                f"check_in_date ({request.check_in_date}). A lodging stay must include at least one night."
            )
        nights = delta_days

        # 2. Category normalization & candidate fetching
        category_filter = request.category or request.budget_tier
        norm_cat = cls.normalize_category(category_filter) or "all"
        all_dest_inventory = cls.get_accommodations_for_destination(db=db, destination_id=dest_norm)

        candidates = cls.get_accommodations_for_destination(
            db=db,
            destination_id=dest_norm,
            category=request.category,
            budget_tier=request.budget_tier if not request.category else None,
            min_rating=request.min_rating,
            max_price_per_night=request.max_price_per_night,
            accommodation_type=request.preferred_type,
        )

        # Dataset depth and status explanation
        category_data_status = None
        if not all_dest_inventory:
            category_data_status = (
                f"Accommodation inventory data is currently unavailable for {destination_name}. "
                "No properties have been fabricated."
            )
        elif norm_cat == "ultra_luxury":
            if len(candidates) == 1:
                category_data_status = (
                    f"Curated dataset currently contains 1 verified Ultra-Luxury benchmark property for {destination_name}. "
                    f"Additional 5-star resort/palace benchmarks require verified regional tariff data."
                )
            elif len(candidates) == 0:
                category_data_status = f"No verified properties are currently available in the Ultra-Luxury category for {destination_name}."
        elif norm_cat == "ultra_budget":
            if len(candidates) == 0:
                category_data_status = f"No verified properties are currently available in the Ultra-Budget category for {destination_name}."
            elif len(candidates) <= 2:
                category_data_status = f"Curated dataset contains {len(candidates)} verified Ultra-Budget property/properties for {destination_name}."
        elif norm_cat == "moderate":
            if len(candidates) == 0:
                category_data_status = f"No verified properties are currently available in the Moderate / Mid-Range category for {destination_name}."
        elif len(candidates) == 0 and request.preferred_type:
            category_data_status = f"No verified {request.preferred_type.title()} properties are currently available for {destination_name}."

        # Additional real-data stay filters (applied only when explicitly requested)
        if request.private_rooms_only:
            candidates = [
                c for c in candidates
                if (c.pricing_model or "per_room").lower() != "per_bed"
                and c.accommodation_type.lower() != "hostel"
            ]
        if request.dormitories_only:
            candidates = [
                c for c in candidates
                if (c.pricing_model or "per_room").lower() == "per_bed"
                or c.accommodation_type.lower() == "hostel"
            ]
        if request.family_friendly:
            candidates = [
                c for c in candidates
                if c.room_capacity >= 3
                or any(k in " ".join(c.amenities).lower() for k in ("family", "kids", "apartment", "villa"))
                or any(k in c.accommodation_type.lower() for k in ("resort", "homestay", "villa", "apartment"))
            ]

        # If strict filtering produced nothing and user did not specify any filter, relax filters
        has_explicit_filter = any([
            norm_cat != "all",
            bool(request.budget_tier),
            bool(request.preferred_type),
            request.max_price_per_night is not None,
            request.min_rating is not None,
            bool(request.private_rooms_only),
            bool(request.dormitories_only),
            bool(request.family_friendly),
            bool(request.within_budget_only),
        ])
        if not candidates and not has_explicit_filter:
            candidates = list(all_dest_inventory)

        # 3. Determine budget tier & allocation limit
        party_size = max(request.party_size, 1)
        budget_tier = request.budget_tier or "Standard"

        if request.total_budget:
            daily_per_person = request.total_budget / (party_size * nights)
            if not request.budget_tier:
                if daily_per_person < 2500:
                    budget_tier = "Budget"
                elif daily_per_person > 7000:
                    budget_tier = "Luxury"
                else:
                    budget_tier = "Standard"

            tier_target_pct = {
                "Budget": 0.30,
                "Standard": 0.40,
                "Luxury": 0.50,
            }.get(budget_tier, 0.35)

            allocated_budget = request.accommodation_budget or (request.total_budget * tier_target_pct)
        elif request.accommodation_budget:
            allocated_budget = request.accommodation_budget
        else:
            allocated_budget = None

        # Cost category tracking
        transit_cost = (
            request.intercity_transport_cost
            if request.intercity_transport_cost is not None and request.intercity_transport_cost > 0
            else 0.0
        )
        included_categories = ["accommodation"]
        if transit_cost > 0:
            included_categories.append("intercity_transport")
        excluded_categories = ["local_intraday_transit", "attraction_admissions", "meals_and_incidentals"]

        recommendation_items: List[AccommodationRecommendationItem] = []

        # Multi-day itinerary spatial suitability precomputation
        day_waypoints = cls._extract_itinerary_day_waypoints(db, request)
        is_itinerary_aware = len(day_waypoints) > 0

        # Calculate intra-day attraction distance across all days (fixed baseline)
        total_intra_attraction_km = 0.0
        activity_centroid: Optional[Dict[str, float]] = None
        acc_dist_to_center_map: Dict[str, Optional[float]] = {}

        if is_itinerary_aware:
            all_attr_coords = [attr for day in day_waypoints for attr in day]
            if all_attr_coords:
                c_lat = sum(a["latitude"] for a in all_attr_coords) / len(all_attr_coords)
                c_lon = sum(a["longitude"] for a in all_attr_coords) / len(all_attr_coords)
                activity_centroid = {
                    "latitude": round(c_lat, 6),
                    "longitude": round(c_lon, 6),
                }

            for day_coords in day_waypoints:
                for k in range(len(day_coords) - 1):
                    total_intra_attraction_km += cls.calculate_estimated_road_distance(
                        day_coords[k]["latitude"],
                        day_coords[k]["longitude"],
                        day_coords[k + 1]["latitude"],
                        day_coords[k + 1]["longitude"],
                    )

        # Precompute hotel transit and activity centroid distance for all candidates to compute relative ranking
        acc_transit_map: Dict[str, float] = {}
        if is_itinerary_aware:
            for acc in candidates:
                if acc.latitude is not None and acc.longitude is not None:
                    # Centroid road distance (itinerary activity center)
                    if activity_centroid:
                        d_centroid = cls.calculate_estimated_road_distance(
                            acc.latitude,
                            acc.longitude,
                            activity_centroid["latitude"],
                            activity_centroid["longitude"],
                        )
                        acc_dist_to_center_map[acc.id] = round(d_centroid, 1)
                    else:
                        acc_dist_to_center_map[acc.id] = None

                    hotel_transit = 0.0
                    for day_coords in day_waypoints:
                        first_attr = day_coords[0]
                        last_attr = day_coords[-1]
                        d_origin = cls.calculate_estimated_road_distance(
                            acc.latitude, acc.longitude, first_attr["latitude"], first_attr["longitude"]
                        )
                        d_return = cls.calculate_estimated_road_distance(
                            last_attr["latitude"], last_attr["longitude"], acc.latitude, acc.longitude
                        )
                        hotel_transit += (d_origin + d_return)
                    acc_transit_map[acc.id] = round(hotel_transit, 2)
                else:
                    acc_transit_map[acc.id] = 999.0
                    acc_dist_to_center_map[acc.id] = None

            valid_transits = [v for v in acc_transit_map.values() if v < 900.0]
            min_hotel_transit = min(valid_transits) if valid_transits else 0.0
            max_hotel_transit = max(valid_transits) if valid_transits else 0.0
        else:
            min_hotel_transit = 0.0
            max_hotel_transit = 0.0

        # 4. Multi-criteria evaluation for each candidate
        for acc in candidates:
            # Capacity & pricing model (per-room default; per-bed only when provenance explicitly supports it)
            prov_dict = acc.provenance if isinstance(acc.provenance, dict) else {}
            pricing_model = str(getattr(acc, "pricing_model", None) or prov_dict.get("pricing_model") or "per_room").lower()
            price_per_bed = getattr(acc, "price_per_bed", None)
            if price_per_bed is None and prov_dict.get("price_per_bed") is not None:
                price_per_bed = float(prov_dict["price_per_bed"])

            capacity = max(acc.room_capacity, 1)
            rooms_needed = calculate_rooms_required(party_size, capacity)
            if pricing_model == "per_bed" and price_per_bed is not None:
                pricing_unit = "bed"
                beds_needed = party_size
                total_cost = round_inr(nights * float(price_per_bed) * beds_needed)
            else:
                pricing_model = "per_room"
                pricing_unit = "room"
                beds_needed = None
                total_cost = round_inr(nights * float(acc.price_per_night) * rooms_needed)

            stay_cost_per_traveler = round_inr(total_cost / party_size)
            total_accounted = round_inr(total_cost + transit_cost)

            verified_total_cap = getattr(acc, "verified_total_capacity", None)
            if verified_total_cap is None and prov_dict.get("verified_total_capacity") is not None:
                verified_total_cap = int(prov_dict["verified_total_capacity"])
            can_accommodate_group: Optional[bool] = (
                (verified_total_cap >= party_size) if verified_total_cap is not None else None
            )

            # Total-budget feasibility & shortfall (independent of lodging allocation %)
            is_within_total = (
                (total_cost <= request.total_budget) if request.total_budget is not None else None
            )
            budget_shortfall = (
                round_inr(max(0.0, total_cost - request.total_budget))
                if request.total_budget is not None
                else None
            )

            # Budget analysis (progressive penalty prevents severely over-budget luxury stays from topping tight budgets!)
            if allocated_budget is not None and allocated_budget > 0:
                is_within_budget = total_cost <= allocated_budget
                if is_within_budget:
                    ratio = total_cost / allocated_budget
                    budget_fit_score = round(max(0.70, 1.0 - abs(0.85 - ratio) * 0.3), 3)
                elif request.total_budget is not None and request.total_budget > 0 and total_cost > request.total_budget:
                    over_total_ratio = (total_cost - request.total_budget) / max(request.total_budget, 1.0)
                    budget_fit_score = round(max(0.01, 0.30 / (1.0 + 1.5 * over_total_ratio)), 3)
                else:
                    overage_ratio = (total_cost - allocated_budget) / max(allocated_budget, 1.0)
                    budget_fit_score = round(max(0.32, 0.70 - min(overage_ratio, 1.0) * 0.38), 3)
            elif request.total_budget is not None and request.total_budget > 0:
                is_within_budget = total_cost <= request.total_budget
                if is_within_budget:
                    budget_fit_score = 0.85
                else:
                    over_total_ratio = (total_cost - request.total_budget) / max(request.total_budget, 1.0)
                    budget_fit_score = round(max(0.01, 0.30 / (1.0 + 1.5 * over_total_ratio)), 3)
            else:
                is_within_budget = True
                budget_fit_score = 0.85

            # Rating normalization & Bayesian confidence-aware score
            # Neutral 0.70 prior when unrated; dampens tiny review counts and undocumented volumes
            has_valid_rating = (
                acc.rating is not None
                and acc.rating > 0.0
                and prov_dict.get("rating_status") != "unavailable"
            )
            rating_prior = 3.9
            smoothing_m = 50.0
            if has_valid_rating:
                r_orig = prov_dict.get("rating_original")
                r_scale = prov_dict.get("rating_scale")
                r_source = prov_dict.get("rating_source")
                is_floor = bool(prov_dict.get("review_count_is_floor", False))
                if r_orig is not None and r_scale == 10:
                    norm_r = min(max(float(r_orig) / 2.0, 1.0), 5.0)
                    base_disp = f"{float(r_orig):.1f} / 10"
                else:
                    norm_r = min(max(float(acc.rating), 1.0), 5.0)
                    base_disp = f"{norm_r:.1f} / 5"
                if r_source:
                    base_disp = f"{base_disp} ({r_source})"
                rev_c = acc.review_count
                if rev_c is not None and rev_c > 0:
                    rating_confidence = round(rev_c / (rev_c + smoothing_m), 3)
                    bayes_r = (rev_c / (rev_c + smoothing_m)) * norm_r + (smoothing_m / (rev_c + smoothing_m)) * rating_prior
                    plus = "+" if is_floor else ""
                    rating_display = f"{base_disp} · {rev_c:,}{plus} reviews"
                else:
                    rating_confidence = 0.35
                    bayes_r = 0.55 * norm_r + 0.45 * rating_prior
                    rating_display = base_disp
                rating_score = round(min(max(bayes_r / 5.0, 0.0), 1.0), 3)
            else:
                rating_confidence = 0.0
                rating_score = 0.70
                rating_display = "Guest ratings unavailable"

            # Unknown pricing safety (never treat unknown tariff as ₹0 or cheapest)
            is_unknown_price = (str(prov_dict.get("pricing_status") or "").lower() == "unknown")
            if is_unknown_price:
                is_within_budget = False
                is_within_total = False
                budget_fit_score = 0.40

            p_min = prov_dict.get("price_range_min")
            p_max = prov_dict.get("price_range_max")
            estimated_price_range: Optional[str] = None
            if p_min is not None and p_max is not None and float(p_max) > float(p_min):
                estimated_price_range = f"{format_inr(float(p_min))}–{format_inr(float(p_max))}/night"

            # Amenities score
            if request.required_amenities:
                req_lower = [req.lower().strip() for req in request.required_amenities]
                acc_amenities_lower = [am.lower() for am in acc.amenities]
                matches = sum(1 for req in req_lower if any(req in am for am in acc_amenities_lower))
                amenities_score = round(matches / len(request.required_amenities), 3)
            else:
                amenities_score = round(min(1.0, len(acc.amenities) / 6.0), 3)

            # Type score
            if request.preferred_type:
                type_match = request.preferred_type.lower() in acc.accommodation_type.lower()
                type_score = 1.0 if type_match else 0.5
            else:
                type_score = 1.0

            # Provenance score (verified property gets higher trust)
            provenance_score = 1.0 if acc.is_verified else 0.65

            # Location Suitability Scoring (Itinerary-Aware across all days)
            if (
                is_itinerary_aware
                and acc.id in acc_transit_map
                and acc.latitude is not None
                and acc.longitude is not None
            ):
                total_transit_km = acc_transit_map[acc.id]
                avg_daily_transit_km = round(total_transit_km / max(1, len(day_waypoints)), 1)
                dist_to_activity_center = acc_dist_to_center_map.get(acc.id)
                total_trip_km = round(total_intra_attraction_km + total_transit_km, 1)
                savings_km = round(max(0.0, max_hotel_transit - total_transit_km), 1)

                transit_range = max_hotel_transit - min_hotel_transit
                rel_score = (
                    1.0 - ((total_transit_km - min_hotel_transit) / transit_range)
                    if transit_range > 0.0
                    else 1.0
                )
                abs_score = 1.0 / (1.0 + (avg_daily_transit_km / 25.0))
                if dist_to_activity_center is not None:
                    centroid_score = 1.0 / (1.0 + (dist_to_activity_center / 20.0))
                    location_score = round(
                        min(1.0, max(0.05, 0.50 * rel_score + 0.30 * abs_score + 0.20 * centroid_score)), 3
                    )
                else:
                    location_score = round(
                        min(1.0, max(0.05, 0.60 * rel_score + 0.40 * abs_score)), 3
                    )

                if dist_to_activity_center is not None and dist_to_activity_center <= 8.0:
                    loc_explanation = (
                        f"Central to your planned activities: ~{dist_to_activity_center} km from itinerary activity center, "
                        f"estimated ~{avg_daily_transit_km} km/day round-trip transit (saves ~{savings_km} km total vs outlying options)."
                    )
                elif dist_to_activity_center is not None:
                    loc_explanation = (
                        f"~{dist_to_activity_center} km from your itinerary activity center: estimated ~{avg_daily_transit_km} km/day "
                        f"round-trip transit across planned itinerary days."
                    )
                elif avg_daily_transit_km <= 15.0:
                    loc_explanation = (
                        f"Centrally located for this itinerary: estimated ~{avg_daily_transit_km} km/day round-trip transit "
                        f"to daily waypoints (saves ~{savings_km} km total vs outlying options)."
                    )
                elif avg_daily_transit_km <= 35.0:
                    loc_explanation = (
                        f"Moderate transit distance: requires estimated ~{avg_daily_transit_km} km/day round-trip transit "
                        f"to planned itinerary waypoints."
                    )
                else:
                    loc_explanation = (
                        f"Peripheral location / dispersed attractions: requires estimated ~{avg_daily_transit_km} km/day "
                        f"round-trip transit across planned itinerary days."
                    )
            elif is_itinerary_aware:
                total_transit_km = None
                avg_daily_transit_km = None
                dist_to_activity_center = None
                total_trip_km = None
                savings_km = None
                location_score = 0.5
                loc_explanation = "Location coordinates unavailable for spatial routing analysis."
            else:
                total_transit_km = None
                avg_daily_transit_km = None
                dist_to_activity_center = None
                total_trip_km = None
                savings_km = None
                location_score = None
                loc_explanation = None

            # Category-specific composite match score
            acc_cat = acc.category
            if acc_cat == "Ultra-Luxury":
                if is_itinerary_aware and location_score is not None:
                    # Ultra-Luxury weights: Quality/Rating (0.25), Amenities (0.25), Location (0.25), Budget/Stay Cost (0.15), Provenance (0.10)
                    match_score = round(
                        0.25 * rating_score
                        + 0.25 * amenities_score
                        + 0.25 * location_score
                        + 0.15 * budget_fit_score
                        + 0.10 * provenance_score,
                        3,
                    )
                else:
                    match_score = round(
                        0.35 * rating_score
                        + 0.30 * amenities_score
                        + 0.15 * budget_fit_score
                        + 0.10 * provenance_score
                        + 0.10 * type_score,
                        3,
                    )
            elif acc_cat == "Ultra-Budget":
                # Affordability benchmark: lower price_per_night receives higher affordability score
                affordability_score = round(min(1.0, max(0.2, 1.0 - (acc.price_per_night - 1000.0) / 3000.0)), 3)
                combined_budget_score = round(0.60 * budget_fit_score + 0.40 * affordability_score, 3)
                if is_itinerary_aware and location_score is not None:
                    # Ultra-Budget weights: Affordability (0.40), Location/Transit (0.25), Rating/Quality (0.20), Amenities (0.10), Provenance (0.05)
                    match_score = round(
                        0.40 * combined_budget_score
                        + 0.25 * location_score
                        + 0.20 * rating_score
                        + 0.10 * amenities_score
                        + 0.05 * provenance_score,
                        3,
                    )
                else:
                    match_score = round(
                        0.45 * combined_budget_score
                        + 0.25 * rating_score
                        + 0.15 * amenities_score
                        + 0.10 * provenance_score
                        + 0.05 * type_score,
                        3,
                    )
            else:
                # Moderate / Mid-Range (balanced)
                if is_itinerary_aware and location_score is not None:
                    match_score = round(
                        0.30 * budget_fit_score
                        + 0.25 * location_score
                        + 0.20 * rating_score
                        + 0.15 * amenities_score
                        + 0.05 * type_score
                        + 0.05 * provenance_score,
                        3,
                    )
                else:
                    match_score = round(
                        0.35 * budget_fit_score
                        + 0.25 * rating_score
                        + 0.20 * amenities_score
                        + 0.10 * type_score
                        + 0.10 * provenance_score,
                        3,
                    )

            # Progressive feasibility multiplier when total stay cost exceeds entire trip budget
            # Prevents e.g. a ₹3.9L luxury resort from scoring 84% match on a ₹60k total group budget
            if request.total_budget is not None and request.total_budget > 0 and total_cost > request.total_budget:
                over_total_ratio = (total_cost - request.total_budget) / max(request.total_budget, 1.0)
                feasibility_mult = max(0.35, 1.0 / (1.0 + 0.35 * over_total_ratio))
                match_score = round(min(1.0, max(0.01, match_score * feasibility_mult)), 3)

            # Multi-category budget calculations
            remaining_after_acc = (
                (request.total_budget - total_cost) if request.total_budget is not None else None
            )
            remaining_budget = (
                (request.total_budget - total_accounted) if request.total_budget is not None else None
            )
            budget_utilization_pct = (
                round((total_accounted / request.total_budget) * 100, 1)
                if request.total_budget is not None and request.total_budget > 0
                else None
            )

            # Explainable match reasons
            reasons = []
            if pricing_model == "per_bed" and beds_needed is not None:
                reasons.append(
                    f"Category: {acc.category} ({acc.accommodation_type.title()}) — {beds_needed} bed{'s' if beds_needed > 1 else ''} (per-bed billing) for {party_size} traveler{'s' if party_size > 1 else ''} across {nights} night{'s' if nights > 1 else ''}"
                )
                reasons.append(
                    f"Estimated tariff: {format_inr(float(price_per_bed))}/bed/night (estimated total stay: {format_inr(total_cost)}, {format_inr(stay_cost_per_traveler)}/traveller)"
                )
            else:
                reasons.append(
                    f"Category: {acc.category} ({acc.accommodation_type.title()}) — {rooms_needed} room{'s' if rooms_needed > 1 else ''} ({capacity}/rm) for {party_size} traveler{'s' if party_size > 1 else ''} across {nights} night{'s' if nights > 1 else ''}"
                )
                reasons.append(
                    f"Estimated tariff: {format_inr(acc.price_per_night)}/room/night benchmark (estimated total stay: {format_inr(total_cost)}, {format_inr(stay_cost_per_traveler)}/traveller)"
                )
            if can_accommodate_group is False and verified_total_cap is not None:
                reasons.append(
                    f"Capacity limitation: verified total property capacity ({verified_total_cap}) is below group size ({party_size})"
                )
            elif can_accommodate_group is None:
                reasons.append(
                    "Estimated room requirement. Actual room availability and group booking eligibility must be confirmed with the property."
                )

            if is_within_budget and allocated_budget:
                reasons.append(
                    f"Fits within target lodging budget (₹{total_cost:,.0f} of ₹{allocated_budget:,.0f} allocated)"
                )
            elif not is_within_budget and allocated_budget:
                reasons.append(
                    f"Exceeds target lodging allocation by ₹{(total_cost - allocated_budget):,.0f}"
                )

            if remaining_budget is not None:
                if remaining_budget >= 0:
                    if transit_cost > 0:
                        reasons.append(
                            f"Leaves ₹{remaining_budget:,.0f} after lodging (₹{total_cost:,.0f}) and transit (₹{transit_cost:,.0f}) for attractions and dining"
                        )
                    else:
                        reasons.append(
                            f"Leaves ₹{remaining_budget:,.0f} after lodging for transit, attractions, and dining"
                        )
                else:
                    reasons.append(
                        f"Over total trip budget by ₹{abs(remaining_budget):,.0f}"
                    )

            if has_valid_rating:
                r_source = prov_dict.get("rating_source")
                src_note = f" from {r_source}" if r_source else ""
                if acc.review_count:
                    plus = "+" if prov_dict.get("review_count_is_floor") else ""
                    reasons.append(f"{acc.rating:.1f}★ rating{src_note} based on {acc.review_count:,}{plus} documented guest reviews")
                else:
                    reasons.append(f"{acc.rating:.1f}★ documented guest rating{src_note}")
            else:
                reasons.append("Guest ratings unavailable (scored on verified tariff and documented amenities)")
            if is_unknown_price:
                reasons.append("Tariff unverified / pricing unavailable — confirm rates directly before booking")

            reasons.append(f"{len(acc.amenities)} documented amenities: {', '.join(acc.amenities[:4])}{'...' if len(acc.amenities) > 4 else ''}")

            if acc.is_verified:
                source_name = acc.provenance.get("source", "Official Tourism Registry")
                reasons.append(f"Verified physical property ({source_name})")
            else:
                reasons.append("Estimated regional benchmark property")

            if loc_explanation:
                reasons.append(loc_explanation)

            # Category-specific rationale
            if acc.category == "Ultra-Luxury":
                reasons.append(f"Recommended for premium luxury hospitality, resort/heritage setting, and curated amenities ({', '.join(acc.amenities[:3])})")
            elif acc.category == "Ultra-Budget":
                reasons.append(f"Recommended for outstanding affordability (₹{acc.price_per_night:,.0f}/night) and transit efficiency")
            else:
                reasons.append("Recommended for balanced comfort, verified pricing, and convenient proximity to planned activities")

            badge = acc.provenance.get("provenance_badge", "VERIFIED" if acc.is_verified else "ESTIMATED")

            booking_note = (
                f"Official booking available via {acc.booking_url}"
                if acc.booking_url
                else "Direct local booking and reception inquiry recommended"
            )

            recommendation_items.append(
                AccommodationRecommendationItem(
                    accommodation=acc,
                    category=acc.category,
                    nights=nights,
                    rooms_needed=rooms_needed,
                    price_per_night=acc.price_per_night,
                    total_cost=total_cost,
                    intercity_transport_cost=request.intercity_transport_cost,
                    total_accounted_cost=total_accounted,
                    budget_fit_score=budget_fit_score,
                    remaining_budget=remaining_budget,
                    remaining_budget_after_accommodation=remaining_after_acc,
                    budget_utilization_pct=budget_utilization_pct,
                    is_within_budget=is_within_budget,
                    match_score=match_score,
                    match_reasons=reasons,
                    provenance_badge=badge,
                    included_cost_categories=included_categories,
                    excluded_cost_categories=excluded_categories,
                    is_estimate_complete=False,
                    booking_note=booking_note,
                    location_suitability_score=location_score,
                    estimated_distance_to_activity_center_km=dist_to_activity_center,
                    estimated_total_hotel_transit_km=total_transit_km,
                    estimated_daily_hotel_transit_km=avg_daily_transit_km,
                    estimated_trip_travel_distance_km=total_trip_km,
                    location_explanation=loc_explanation,
                    distance_reduction_vs_max_km=savings_km,
                    provenance_distance_method="haversine_with_road_winding_factor",
                    road_winding_factor=cls.ROAD_WINDING_FACTOR,
                    pricing_model=pricing_model,
                    pricing_unit=pricing_unit,
                    beds_needed=beds_needed,
                    stay_cost_per_traveler=stay_cost_per_traveler,
                    budget_shortfall=budget_shortfall,
                    is_within_total_budget=is_within_total,
                    can_accommodate_group=can_accommodate_group,
                    verified_total_capacity=verified_total_cap,
                    rating_display=rating_display,
                    normalized_rating_score=rating_score if has_valid_rating else None,
                    rating_confidence=rating_confidence,
                    has_verified_rating=has_valid_rating,
                    is_unknown_price=is_unknown_price,
                    estimated_price_range=estimated_price_range,
                    availability_disclaimer=AVAILABILITY_DISCLAIMER,
                )
            )

        # Optional within-total-budget strict filter (never silently hides options unless user opted in)
        if request.within_budget_only and request.total_budget is not None:
            recommendation_items = [
                it for it in recommendation_items
                if not it.is_unknown_price and it.is_within_total_budget is True
            ]

        # Compute evidence-based earned badges (max 3 per card; never issue 'Guaranteed Group Availability')
        priced_eligible = [
            it for it in recommendation_items
            if it.can_accommodate_group is not False and not it.is_unknown_price
        ]
        lowest_cost_id = (
            min(priced_eligible, key=lambda x: (x.total_cost, x.accommodation.id)).accommodation.id
            if priced_eligible
            else None
        )
        best_value_pool = [it for it in priced_eligible if it.has_verified_rating and it.normalized_rating_score is not None]
        best_value_id = (
            max(
                best_value_pool,
                key=lambda x: (
                    (x.normalized_rating_score or 0.0) / max((x.stay_cost_per_traveler or x.total_cost) / 1000.0, 0.5),
                    -x.total_cost,
                ),
            ).accommodation.id
            if best_value_pool
            else None
        )
        lowest_travel_pool = [it for it in priced_eligible if it.estimated_total_hotel_transit_km is not None]
        lowest_travel_id = (
            min(lowest_travel_pool, key=lambda x: (x.estimated_total_hotel_transit_km or 9999.0, x.accommodation.id)).accommodation.id
            if (is_itinerary_aware and len(lowest_travel_pool) >= 2)
            else None
        )
        top_overall_id = (
            max(
                priced_eligible,
                key=lambda x: (x.match_score, -x.total_cost, x.accommodation.id),
            ).accommodation.id
            if priced_eligible
            else None
        )
        for it in recommendation_items:
            earned: List[str] = []
            if it.accommodation.id == top_overall_id:
                earned.append("Recommended Overall")
            if it.accommodation.id == lowest_cost_id:
                earned.append("Lowest Estimated Price")
            if lowest_travel_id and it.accommodation.id == lowest_travel_id:
                earned.append("Lowest Estimated Travel")
            if it.estimated_distance_to_activity_center_km is not None and it.estimated_distance_to_activity_center_km <= 8.0:
                earned.append("Centrally Located")
            if it.has_verified_rating and it.accommodation.rating is not None and it.accommodation.rating >= 4.3:
                earned.append("Highly Rated")
            if best_value_id and it.accommodation.id == best_value_id:
                earned.append("Best Value")
            if it.category == "Ultra-Luxury":
                star = it.accommodation.star_classification
                if (star and star >= 5) or it.price_per_night >= 12000:
                    earned.append("Luxury Stay")
                else:
                    earned.append("Premium Stay")
            elif it.category == "Ultra-Budget":
                earned.append("Budget Friendly")
            if request.total_budget is not None and not it.is_unknown_price:
                earned.append("Within Budget" if it.is_within_total_budget else "Above Budget")
            it.badges = earned[:3]

        # Deterministic sort honoring requested sort_by (unknown capacity & unknown price always last)
        sort_key_mode = (request.sort_by or "recommended").strip().lower()

        def _sort_key(item: AccommodationRecommendationItem):
            cap_rank = 0 if item.can_accommodate_group is False else 1
            unk_price = 1 if item.is_unknown_price else 0
            if sort_key_mode == "price_asc":
                return (-cap_rank, unk_price, item.total_cost, str(item.accommodation.id))
            if sort_key_mode == "price_desc":
                return (-cap_rank, unk_price, -item.total_cost, str(item.accommodation.id))
            if sort_key_mode == "rating_desc":
                return (
                    -cap_rank,
                    0 if item.has_verified_rating else 1,
                    -(item.normalized_rating_score or 0.0),
                    -(item.accommodation.rating or 0.0),
                    item.total_cost,
                    str(item.accommodation.id),
                )
            if sort_key_mode == "closest_center":
                d = item.estimated_distance_to_activity_center_km
                return (-cap_rank, 1 if d is None else 0, d if d is not None else 99999.0, item.total_cost, str(item.accommodation.id))
            if sort_key_mode == "lowest_travel":
                t = item.estimated_total_hotel_transit_km
                return (-cap_rank, 1 if t is None else 0, t if t is not None else 99999.0, item.total_cost, str(item.accommodation.id))
            if sort_key_mode == "best_value":
                r_norm = item.normalized_rating_score if item.has_verified_rating else 0.70
                denom = max((item.stay_cost_per_traveler or item.total_cost) / 1000.0, 0.5)
                val_ratio = (r_norm or 0.70) / denom
                return (-cap_rank, unk_price, -val_ratio, item.total_cost, str(item.accommodation.id))
            return (-cap_rank, unk_price, -item.match_score, item.total_cost, str(item.accommodation.id))

        recommendation_items.sort(key=_sort_key)

        # Classify explicit Case A-H status and alternatives (never silently empty!)
        eligible_items = [it for it in recommendation_items if it.can_accommodate_group is not False]
        lowest_cost_item = min(priced_eligible, key=lambda x: (x.total_cost, x.accommodation.id)) if priced_eligible else None
        over_budget_items = [
            it for it in recommendation_items
            if (request.total_budget is not None and not it.is_within_total_budget)
            or (request.total_budget is None and not it.is_within_budget)
        ]
        within_total_count = len([it for it in eligible_items if it.is_within_total_budget is not False])
        within_alloc_count = len([it for it in eligible_items if it.is_within_budget])
        additional_needed: Optional[float] = None
        suggested_revised: Optional[float] = None
        status_message: Optional[str] = None

        if not all_dest_inventory:
            result_status = "NO_INVENTORY"
            status_message = (
                f"Accommodation data is currently unavailable for {destination_name}. "
                "No properties have been fabricated."
            )
        elif not recommendation_items:
            result_status = "NO_CATEGORY_MATCH"
            status_message = (
                "No verified properties are currently available in this category for the selected destination."
            )
        elif not eligible_items:
            result_status = "CAPACITY_LIMITED"
            status_message = (
                f"Cataloged properties for {destination_name} have verified total capacity lower than {party_size} travellers."
            )
        elif request.total_budget is not None and within_alloc_count == 0:
            result_status = "INSUFFICIENT_BUDGET"
            if lowest_cost_item is not None:
                if lowest_cost_item.total_cost > request.total_budget:
                    additional_needed = round_inr(lowest_cost_item.total_cost - request.total_budget)
                elif allocated_budget is not None and lowest_cost_item.total_cost > allocated_budget:
                    additional_needed = round_inr(lowest_cost_item.total_cost - allocated_budget)
                # Suggest realistic revised group budget (lodging ~40% or lowest + estimated meals/local)
                est_non_lodging = round_inr(party_size * (nights + 1) * 500.0)
                suggested_revised = round_inr(max(lowest_cost_item.total_cost + est_non_lodging, lowest_cost_item.total_cost / 0.40))
                if within_total_count > 0:
                    status_message = (
                        f"No properties fit the target lodging allocation ({format_inr(allocated_budget or 0)}), "
                        f"but {within_total_count} eligible option(s) fit within your total budget of {format_inr(request.total_budget)}. "
                        f"Lowest stay cost is {format_inr(lowest_cost_item.total_cost)} ({format_inr(lowest_cost_item.stay_cost_per_traveler or 0)}/traveller)."
                    )
                else:
                    status_message = (
                        f"All eligible properties exceed your total budget of {format_inr(request.total_budget)} "
                        f"for {party_size} traveller(s) across {nights} night(s). "
                        f"Lowest estimated stay cost is {format_inr(lowest_cost_item.total_cost)} "
                        f"(requires an additional {format_inr(additional_needed or 0)} for lodging alone)."
                    )
        else:
            result_status = "SUFFICIENT_BUDGET"
            status_message = (
                f"Showing {len(recommendation_items)} benchmark stay option(s) for {party_size} traveller(s) "
                f"across {nights} night(s)."
            )

        # Summary generation
        top_name = recommendation_items[0].accommodation.name if recommendation_items else "lodging options"
        top_cost = recommendation_items[0].total_cost if recommendation_items else 0.0

        if is_itinerary_aware and recommendation_items:
            summary = (
                f"Found {len(recommendation_items)} authentic accommodation option(s) in {destination_name} for "
                f"{nights} night(s) and {party_size} traveler(s), ranked by itinerary location centrality across "
                f"{len(day_waypoints)} planned day(s). Top recommended: {top_name} at {format_inr(top_cost)} total."
            )
        elif allocated_budget and recommendation_items:
            summary = (
                f"Found {len(recommendation_items)} authentic accommodation option(s) in {destination_name} for "
                f"{nights} night(s) and {party_size} traveler(s). Target lodging budget: {format_inr(allocated_budget)} "
                f"({budget_tier} tier). Top recommended: {top_name} at {format_inr(top_cost)} total."
            )
        elif recommendation_items:
            summary = (
                f"Found {len(recommendation_items)} authentic accommodation option(s) in {destination_name} for "
                f"{nights} night(s) and {party_size} traveler(s). Top recommended: {top_name} at {format_inr(top_cost)} total."
            )
        else:
            summary = status_message or f"No accommodation options matched your current filters in {destination_name}."

        # Room capacity for response-level context:
        # Match top recommended accommodation capacity, with fallback to standard double room capacity
        top_rooms = (
            recommendation_items[0].rooms_needed
            if recommendation_items
            else max(1, math.ceil(party_size / 2))
        )
        standard_rooms_est = max(1, math.ceil(party_size / 2))

        selected_cat_display = {
            "ultra_luxury": "Ultra-Luxury",
            "ultra_budget": "Ultra-Budget",
            "moderate": "Moderate / Mid-Range",
        }.get(norm_cat, "All Stays")

        budget_ctx = AccommodationBudgetContext(
            total_budget=request.total_budget,
            allocated_accommodation_budget=allocated_budget,
            budget_tier=budget_tier,
            selected_category=selected_cat_display,
            nights=nights,
            party_size=party_size,
            rooms_needed=top_rooms,
            standard_double_rooms_estimate=standard_rooms_est,
            intercity_transport_cost=request.intercity_transport_cost,
            total_accounted_cost=(top_cost + transit_cost) if recommendation_items else None,
            included_cost_categories=included_categories,
            excluded_cost_categories=excluded_categories,
            is_estimate_complete=False,
        )

        return AccommodationRecommendationResponse(
            destination_id=dest_norm,
            destination_name=destination_name,
            check_in_date=request.check_in_date,
            check_out_date=request.check_out_date,
            nights=nights,
            party_size=party_size,
            rooms_needed=top_rooms,
            budget_context=budget_ctx,
            recommendations=recommendation_items,
            summary=summary,
            is_itinerary_aware=is_itinerary_aware,
            total_itinerary_days_evaluated=len(day_waypoints) if is_itinerary_aware else None,
            activity_center_coordinates=activity_centroid,
            category_filter=norm_cat,
            category_data_status=category_data_status,
            result_status=result_status,
            within_budget_count=within_total_count,
            over_budget_count=len(over_budget_items),
            lowest_cost_option=lowest_cost_item,
            over_budget_recommendations=over_budget_items,
            additional_budget_required=additional_needed,
            suggested_revised_trip_budget=suggested_revised,
            availability_disclaimer=AVAILABILITY_DISCLAIMER,
            status_message=status_message,
        )
