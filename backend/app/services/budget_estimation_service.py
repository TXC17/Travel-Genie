"""
Dynamic Group-Based Budget Estimation Service.
Single reusable source of truth for pre-itinerary and post-itinerary group expense modeling,
minimum/recommended/premium budget tiers, adaptive slider bounds, and transparent provenance.
Zero double-counting with itinerary.total_estimated_cost; zero fabricated prices or ratings.
"""

import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from sqlalchemy.orm import Session

from app.core.money import (
    calculate_nights,
    calculate_rooms_required,
    format_inr,
    nice_slider_step,
    round_inr,
    round_up_nice_inr,
)
from app.models.attraction import Attraction
from app.models.destination import Destination
from app.models.itinerary import Itinerary
from app.models.trip import Trip
from app.schemas.accommodation import AccommodationResponse
from app.schemas.budget import (
    BudgetEstimateRequest,
    BudgetEstimateResponse,
    BudgetLineItemSchema,
    BudgetTierBreakdownSchema,
)
from app.schemas.transport import IntercityRecommendationRequest
from app.services.accommodation_service import AccommodationService
from app.services.destination_service import DestinationService
from app.services.intercity_transport_service import IntercityTransportService


def _get_data_dir() -> Path:
    backend_dir = Path(__file__).resolve().parent.parent.parent
    root_data = backend_dir.parent / "data"
    if root_data.exists():
        return root_data
    return backend_dir / "data"


@lru_cache(maxsize=1)
def load_budget_benchmarks() -> Dict[str, Any]:
    """Load configurable Tier 2 benchmark assumptions from data/budget_benchmarks.json."""
    path = _get_data_dir() / "budget_benchmarks.json"
    if path.is_file():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {
        "schema_version": "1.0",
        "classification": "TIER_2_CURATED_BENCHMARK_ASSUMPTION",
        "daily_meals_per_person_inr": {"economical": 350.0, "comfortable": 650.0, "premium": 1300.0},
        "incidental_contingency_pct": {"economical": 0.05, "comfortable": 0.08, "premium": 0.12},
        "local_transport_benchmarks": {
            "estimated_daily_sightseeing_km": 22.0,
            "default_mode_by_tier": {"economical": "public", "comfortable": "auto", "premium": "car"},
            "vehicle_capacities": {"walking": 999, "auto": 3, "car": 4, "taxi": 6, "rental": 5, "public": 1},
            "billing_models": {
                "walking": "free",
                "auto": "per_vehicle",
                "car": "per_vehicle",
                "taxi": "per_vehicle",
                "rental": "per_vehicle",
                "public": "per_person",
            },
        },
        "slider_configuration": {
            "headroom_multiplier": 1.35,
            "recommended_fallback_multiplier": 1.8,
            "selected_budget_headroom": 1.25,
            "minimum_slider_floor_inr": 2000.0,
            "default_initial_slider_max_inr": 100000.0,
        },
    }


def compute_local_transport_leg_cost(
    mode: str,
    distance_km: float,
    party_size: int = 1,
    include_base_fare: bool = True,
    rates_override: Optional[Dict[str, Dict[str, float]]] = None,
) -> Dict[str, Any]:
    """
    Canonical local group transport pricing helper.
    Distinguishes per-vehicle modes (auto, car, taxi, rental) using ceil(party_size / capacity)
    from per-person modes (public) using party_size * single_fare and free walking.
    """
    from app.algorithms.route_optimizer import IntraDayRouteOptimizer

    mode_key = (mode or "auto").strip().lower()
    rates_map = rates_override or IntraDayRouteOptimizer.TRANSPORT_RATES
    rate = rates_map.get(mode_key, {"per_km": 15.0, "base": 30.0})

    benchmarks = load_budget_benchmarks().get("local_transport_benchmarks", {})
    capacities = benchmarks.get("vehicle_capacities", {})
    billing_models = benchmarks.get("billing_models", {})

    billing_type = billing_models.get(mode_key, "per_person" if mode_key == "public" else ("free" if mode_key == "walking" else "per_vehicle"))
    capacity = int(capacities.get(mode_key, 1 if billing_type == "per_person" else (999 if billing_type == "free" else 3)))
    safe_party = max(1, int(party_size))
    safe_dist = max(0.0, float(distance_km))

    base = float(rate.get("base", 0.0)) if include_base_fare else 0.0
    per_km = float(rate.get("per_km", 0.0))
    unit_cost = round_inr(base + (safe_dist * per_km))

    if billing_type == "free" or mode_key == "walking":
        return {
            "mode": mode_key,
            "billing_type": "free",
            "vehicles_needed": 0,
            "passengers_per_vehicle": capacity,
            "unit_cost": 0.0,
            "total_cost": 0.0,
        }
    if billing_type == "per_person":
        return {
            "mode": mode_key,
            "billing_type": "per_person",
            "vehicles_needed": safe_party,
            "passengers_per_vehicle": 1,
            "unit_cost": unit_cost,
            "total_cost": round_inr(unit_cost * safe_party),
        }

    vehicles_needed = max(1, math.ceil(safe_party / max(1, capacity)))
    return {
        "mode": mode_key,
        "billing_type": "per_vehicle",
        "vehicles_needed": vehicles_needed,
        "passengers_per_vehicle": capacity,
        "unit_cost": unit_cost,
        "total_cost": round_inr(unit_cost * vehicles_needed),
    }


class BudgetEstimationService:
    """Reusable deterministic group budget estimation and breakdown engine."""

    def __init__(self):
        self.transport_service = IntercityTransportService()

    @staticmethod
    def calculate_stay_cost(
        acc: AccommodationResponse,
        party_size: int,
        nights: int,
    ) -> Tuple[float, int, str, str]:
        """
        Compute total accommodation stay expenditure for a real property.
        Supports both room-based billing (default) and per-bed billing when provenance specifies it.
        Returns: (total_cost, units_needed, pricing_model, pricing_unit).
        """
        prov = acc.provenance if isinstance(acc.provenance, dict) else {}
        pricing_model = str(getattr(acc, "pricing_model", None) or prov.get("pricing_model") or "per_room").lower()
        price_per_bed = getattr(acc, "price_per_bed", None)
        if price_per_bed is None and prov.get("price_per_bed") is not None:
            price_per_bed = float(prov["price_per_bed"])

        if nights <= 0:
            unit = "bed" if pricing_model == "per_bed" and price_per_bed is not None else "room"
            return 0.0, 0, ("per_bed" if unit == "bed" else "per_room"), unit

        safe_party = max(1, int(party_size))
        if pricing_model == "per_bed" and price_per_bed is not None:
            total = round_inr(safe_party * float(price_per_bed) * nights)
            return total, safe_party, "per_bed", "bed"

        rooms = calculate_rooms_required(safe_party, acc.room_capacity)
        total = round_inr(rooms * float(acc.price_per_night) * nights)
        return total, rooms, "per_room", "room"

    @classmethod
    def _select_tier_properties(
        cls,
        accommodations: List[AccommodationResponse],
        party_size: int,
        nights: int,
    ) -> Dict[str, Tuple[Optional[AccommodationResponse], Optional[float], List[str]]]:
        """
        Pick genuine destination properties representing economical, comfortable, and premium tiers.
        Guarantees min <= rec <= prem naturally across real property prices without distorting tariffs.
        """
        if not accommodations:
            return {
                "economical": (None, None, ["No accommodation records are cataloged for this destination."]),
                "comfortable": (None, None, ["No accommodation records are cataloged for this destination."]),
                "premium": (None, None, ["No accommodation records are cataloged for this destination."]),
            }

        # Filter out properties with verified total capacity strictly smaller than party_size
        eligible: List[Tuple[AccommodationResponse, float]] = []
        for acc in accommodations:
            vcap = acc.verified_total_capacity
            if vcap is not None and vcap < party_size:
                continue
            cost, _, _, _ = cls.calculate_stay_cost(acc, party_size, nights)
            eligible.append((acc, cost))

        if not eligible:
            note = (
                f"No cataloged property has verified total capacity for {party_size} travellers."
            )
            return {
                "economical": (None, None, [note]),
                "comfortable": (None, None, [note]),
                "premium": (None, None, [note]),
            }

        eligible.sort(key=lambda pair: (pair[1], pair[0].id))

        ultra_budget = [p for p in eligible if p[0].category == "Ultra-Budget"]
        moderate = [p for p in eligible if p[0].category == "Moderate / Mid-Range"]
        ultra_luxury = [p for p in eligible if p[0].category == "Ultra-Luxury"]

        eco_notes: List[str] = []
        if ultra_budget:
            eco_acc, eco_cost = ultra_budget[0]
        else:
            eco_acc, eco_cost = eligible[0]
            eco_notes.append(
                f"No Ultra-Budget property is cataloged; using lowest-priced available benchmark property ({eco_acc.name})."
            )

        comf_notes: List[str] = []
        if moderate:
            mod_candidates = [p for p in moderate if p[1] >= eco_cost] or moderate
            comf_acc, comf_cost = mod_candidates[len(mod_candidates) // 2]
        else:
            mid_candidates = [p for p in eligible if p[1] >= eco_cost] or eligible
            comf_acc, comf_cost = mid_candidates[len(mid_candidates) // 2]
            comf_notes.append(
                f"No Moderate / Mid-Range property is cataloged; using representative available benchmark property ({comf_acc.name})."
            )
        if comf_cost < eco_cost:
            comf_acc, comf_cost = eco_acc, eco_cost

        prem_notes: List[str] = []
        if ultra_luxury:
            lux_candidates = [p for p in ultra_luxury if p[1] >= comf_cost] or ultra_luxury
            prem_acc, prem_cost = lux_candidates[-1]
        else:
            top_candidates = [p for p in eligible if p[1] >= comf_cost] or eligible
            prem_acc, prem_cost = top_candidates[-1]
            prem_notes.append(
                f"No Ultra-Luxury property is cataloged; using highest-tier available benchmark property ({prem_acc.name})."
            )
        if prem_cost < comf_cost:
            prem_acc, prem_cost = comf_acc, comf_cost

        return {
            "economical": (eco_acc, eco_cost, eco_notes),
            "comfortable": (comf_acc, comf_cost, comf_notes),
            "premium": (prem_acc, prem_cost, prem_notes),
        }

    def _estimate_pre_itinerary_admissions(
        self,
        db: Session,
        destination_id: str,
        duration_days: int,
        party_size: int,
        interests: Optional[List[str]] = None,
    ) -> Tuple[float, int, int, int, List[str]]:
        """
        Estimate attraction admission fees from genuine destination Attraction records.
        Never classifies unknown fees as confirmed free entry.
        Returns: (known_group_cost, paid_count, free_count, unknown_count, notes).
        """
        attrs = db.query(Attraction).filter(Attraction.destination_id == destination_id).all()
        if not attrs:
            return 0.0, 0, 0, 0, ["No attraction records found to estimate admission fees."]

        interest_set = {i.strip().lower() for i in (interests or []) if i}
        def sort_key(a: Attraction):
            cat = (a.category or "").lower()
            tags = {str(t).lower() for t in (a.tags or [])}
            hit = 1 if (interest_set and (cat in interest_set or bool(interest_set & tags))) else 0
            return (-hit, -float(a.popularity_score or 0.0), str(a.id))

        ranked = sorted(attrs, key=sort_key)
        sample = ranked[: min(len(ranked), max(1, duration_days) * 4)]

        total_known = 0.0
        paid_count = 0
        free_count = 0
        unknown_count = 0
        for a in sample:
            prov = a.provenance if isinstance(a.provenance, dict) else {}
            if a.entry_fee is None or prov.get("entry_fee_status") == "unknown":
                unknown_count += 1
            elif float(a.entry_fee) <= 0.0:
                free_count += 1
            else:
                paid_count += 1
                total_known += float(a.entry_fee) * party_size

        notes: List[str] = []
        if unknown_count > 0:
            notes.append(
                f"{unknown_count} of {len(sample)} representative attraction(s) have unverified/unknown entry fees and are NOT assumed free."
            )
        return round_inr(total_known), paid_count, free_count, unknown_count, notes

    def _estimate_intercity_by_tier(
        self,
        origin_city: Optional[str],
        destination_id: str,
        party_size: int,
        trip_type: str,
        selected_mode: Optional[str] = None,
    ) -> Tuple[Dict[str, Tuple[Optional[str], Optional[float]]], Optional[str], Optional[float], List[str]]:
        """
        Compute genuine intercity transport fares via IntercityTransportService when origin_city is provided.
        Never fabricates origin coordinates or fares when origin_city is absent.
        """
        tier_map: Dict[str, Tuple[Optional[str], Optional[float]]] = {
            "economical": (None, None),
            "comfortable": (None, None),
            "premium": (None, None),
        }
        if not origin_city or not origin_city.strip():
            return (
                tier_map,
                None,
                None,
                ["Origin city not provided; intercity transport cost is excluded (partial estimate)."],
            )

        try:
            res = self.transport_service.get_recommendations(
                IntercityRecommendationRequest(
                    origin=origin_city.strip(),
                    destination=destination_id,
                    party_size=party_size,
                    trip_type=trip_type,
                )
            )
        except Exception as exc:
            return (
                tier_map,
                None,
                None,
                [f"Intercity transport could not be estimated from '{origin_city}': {exc}"],
            )

        avail = [o for o in res.options if o.is_available and o.estimated_total_cost is not None]
        if not avail:
            return (
                tier_map,
                None,
                None,
                [f"No feasible intercity transport option found from {res.origin} to {res.destination}."],
            )

        avail_sorted = sorted(avail, key=lambda o: (float(o.estimated_total_cost or 0.0), o.transport_mode.value))
        eco_opt = avail_sorted[0]
        comf_opt = avail_sorted[min(len(avail_sorted) - 1, 1 if len(avail_sorted) > 2 else 0)]
        # Prefer bus/train/car reasonably if present while respecting ordering eco <= comf <= prem
        prem_opt = avail_sorted[-1]

        tier_map["economical"] = (eco_opt.transport_mode.value, round_inr(float(eco_opt.estimated_total_cost)))
        tier_map["comfortable"] = (comf_opt.transport_mode.value, round_inr(float(comf_opt.estimated_total_cost)))
        tier_map["premium"] = (prem_opt.transport_mode.value, round_inr(float(prem_opt.estimated_total_cost)))

        sel_mode_out: Optional[str] = None
        sel_cost_out: Optional[float] = None
        if selected_mode:
            match = next((o for o in avail if o.transport_mode.value == selected_mode.lower()), None)
            if match:
                sel_mode_out = match.transport_mode.value
                sel_cost_out = round_inr(float(match.estimated_total_cost))
        return tier_map, sel_mode_out, sel_cost_out, []

    def estimate_budget(
        self,
        db: Session,
        request: BudgetEstimateRequest,
    ) -> BudgetEstimateResponse:
        """
        Execute deterministic dynamic group budget estimation (pre-itinerary or post-itinerary).
        """
        benchmarks = load_budget_benchmarks()
        resolved_dest_id = DestinationService.resolve_destination_id(request.destination_id)
        dest = db.query(Destination).filter(Destination.id == resolved_dest_id).first()
        dest_id = dest.id if dest else resolved_dest_id
        dest_name = dest.name if dest else dest_id.replace("_", " ").title()

        party_size = max(1, int(request.party_size))
        duration_days = max(1, int(request.duration_days))
        nights = calculate_nights(duration_days, request.check_in_date, request.check_out_date)
        trip_type = request.intercity_trip_type

        assumptions: List[str] = []
        missing_components: List[str] = []

        # 1. Fetch real accommodations (no fabrication)
        all_accommodations = AccommodationService.get_accommodations_for_destination(
            db=db,
            destination_id=dest_id,
        )
        tier_accommodations = self._select_tier_properties(all_accommodations, party_size, nights)

        selected_acc_obj: Optional[AccommodationResponse] = None
        selected_acc_cost: Optional[float] = None
        if request.selected_accommodation_id:
            found = next((a for a in all_accommodations if a.id == request.selected_accommodation_id), None)
            if not found:
                found = AccommodationService.get_accommodation_by_id(db, request.selected_accommodation_id)
                if found and found.destination_id.lower() != dest_id.lower():
                    found = None
                    assumptions.append("Selected accommodation does not match destination and was excluded.")
            if found:
                selected_acc_obj = found
                selected_acc_cost, sel_units, sel_model, sel_unit = self.calculate_stay_cost(found, party_size, nights)

        # 2. Load itinerary metrics if post-itinerary mode & trip_id/itinerary_id provided
        adm_cost = 0.0
        paid_cnt = 0
        free_cnt = 0
        unknown_cnt = 0
        local_dist_km = float(benchmarks.get("local_transport_benchmarks", {}).get("estimated_daily_sightseeing_km", 22.0)) * duration_days
        post_transit_cost: Optional[float] = None
        estimate_mode = request.estimate_mode

        if request.itinerary_admission_cost is not None or request.itinerary_local_transit_cost is not None:
            estimate_mode = "post_itinerary"
            adm_cost = round_inr(request.itinerary_admission_cost or 0.0)
            post_transit_cost = round_inr(request.itinerary_local_transit_cost) if request.itinerary_local_transit_cost is not None else None
            if request.itinerary_total_distance_km is not None:
                local_dist_km = max(0.0, float(request.itinerary_total_distance_km))
            unknown_cnt = int(request.itinerary_unknown_fee_count or 0)
            if unknown_cnt > 0:
                assumptions.append(
                    f"{unknown_cnt} scheduled attraction(s) have unverified/unknown admission fees and are NOT assumed free."
                )
        elif request.itinerary_id or request.trip_id:
            itin = None
            if request.itinerary_id:
                itin = db.query(Itinerary).filter(Itinerary.id == request.itinerary_id).first()
            elif request.trip_id:
                itin = (
                    db.query(Itinerary)
                    .filter(Itinerary.trip_id == request.trip_id)
                    .order_by(Itinerary.is_current.desc(), Itinerary.version.desc(), Itinerary.created_at.desc())
                    .first()
                )
            if itin:
                estimate_mode = "post_itinerary"
                total_adm = 0.0
                for d in itin.days:
                    for it in d.items:
                        if it.attraction:
                            prov = it.attraction.provenance if isinstance(it.attraction.provenance, dict) else {}
                            if it.attraction.entry_fee is None or prov.get("entry_fee_status") == "unknown":
                                unknown_cnt += 1
                            elif float(it.attraction.entry_fee) <= 0.0:
                                free_cnt += 1
                            else:
                                paid_cnt += 1
                                total_adm += float(it.attraction.entry_fee) * party_size
                        elif it.item_cost and it.item_cost > 0:
                            paid_cnt += 1
                            total_adm += float(it.item_cost) * party_size
                adm_cost = round_inr(total_adm)
                post_transit_cost = round_inr(max(0.0, float(itin.total_estimated_cost or 0.0) - adm_cost))
                local_dist_km = float(itin.total_travel_distance_km or 0.0)
                if unknown_cnt > 0:
                    assumptions.append(
                        f"{unknown_cnt} scheduled attraction(s) have unverified/unknown entry fees and are NOT assumed free."
                    )

        if estimate_mode == "pre_itinerary":
            adm_cost, paid_cnt, free_cnt, unknown_cnt, adm_notes = self._estimate_pre_itinerary_admissions(
                db=db,
                destination_id=dest_id,
                duration_days=duration_days,
                party_size=party_size,
                interests=request.interests,
            )
            assumptions.extend(adm_notes)

        if unknown_cnt > 0:
            missing_components.append("unverified_attraction_fees")

        # 3. Intercity transport (only computed if origin_city supplied!)
        intercity_tiers, sel_ic_mode, sel_ic_cost, ic_notes = self._estimate_intercity_by_tier(
            origin_city=request.origin_city,
            destination_id=dest_id,
            party_size=party_size,
            trip_type=trip_type,
            selected_mode=request.selected_intercity_mode,
        )
        assumptions.extend(ic_notes)
        if not request.origin_city or sel_ic_cost is None and intercity_tiers["economical"][1] is None:
            if "intercity_transport" not in missing_components:
                missing_components.append("intercity_transport")

        # 4. Build all 3 tier estimates (Economical / Comfortable / Premium)
        meal_rates = benchmarks.get("daily_meals_per_person_inr", {"economical": 350.0, "comfortable": 650.0, "premium": 1300.0})
        inc_pcts = benchmarks.get("incidental_contingency_pct", {"economical": 0.05, "comfortable": 0.08, "premium": 0.12})
        default_local_modes = benchmarks.get("local_transport_benchmarks", {}).get(
            "default_mode_by_tier", {"economical": "public", "comfortable": "auto", "premium": "car"}
        )

        daily_km_avg = local_dist_km / max(1, duration_days)
        tiers_out: Dict[str, BudgetTierBreakdownSchema] = {}
        tier_labels = {
            "economical": "Economical / Minimum",
            "comfortable": "Comfortable / Recommended",
            "premium": "Premium / Luxury",
        }

        for tier_key in ("economical", "comfortable", "premium"):
            acc_obj, acc_cost, acc_notes = tier_accommodations[tier_key]
            local_mode = default_local_modes.get(tier_key, "auto")
            # For post-itinerary, reuse itinerary distance per day (scaled by tier mode)
            per_day_calc = compute_local_transport_leg_cost(
                mode=local_mode,
                distance_km=daily_km_avg,
                party_size=party_size,
                include_base_fare=(daily_km_avg > 0),
            )
            local_cost = round_inr(per_day_calc["total_cost"] * duration_days) if daily_km_avg > 0 else 0.0

            ic_mode, ic_cost = intercity_tiers[tier_key]
            meal_cost = round_inr(party_size * duration_days * float(meal_rates.get(tier_key, 650.0))) if request.include_meals else 0.0

            known_subtotal = (
                (acc_cost if acc_cost is not None else 0.0)
                + local_cost
                + (ic_cost if ic_cost is not None else 0.0)
                + adm_cost
                + meal_cost
            )
            inc_cost = round_inr(known_subtotal * float(inc_pcts.get(tier_key, 0.08))) if request.include_incidentals else 0.0
            total_tier = round_inr(known_subtotal + inc_cost) if (acc_cost is not None or nights == 0) else None

            units_needed = None
            pricing_model = "per_room"
            pricing_unit = "room"
            if acc_obj is not None:
                _, units_needed, pricing_model, pricing_unit = self.calculate_stay_cost(acc_obj, party_size, nights)

            is_partial = (acc_cost is None and nights > 0) or (ic_cost is None) or (unknown_cnt > 0)
            tiers_out[tier_key] = BudgetTierBreakdownSchema(
                tier_key=tier_key,
                label=tier_labels[tier_key],
                total_estimated_budget=total_tier,
                accommodation_cost=acc_cost,
                local_transport_cost=local_cost,
                intercity_transport_cost=ic_cost,
                attraction_entry_cost=adm_cost,
                meal_cost=meal_cost,
                incidental_cost=inc_cost,
                per_person_total=round_inr(total_tier / party_size) if total_tier is not None else None,
                per_person_per_day=round_inr(total_tier / (party_size * duration_days)) if total_tier is not None else None,
                accommodation_name=acc_obj.name if acc_obj else None,
                accommodation_id=acc_obj.id if acc_obj else None,
                accommodation_category=acc_obj.category if acc_obj else None,
                pricing_model=pricing_model,
                units_needed=units_needed,
                pricing_unit=pricing_unit,
                local_transport_mode=local_mode,
                local_vehicles_needed=per_day_calc["vehicles_needed"],
                intercity_mode=ic_mode,
                is_partial=is_partial,
                notes=acc_notes,
            )

        min_est = tiers_out["economical"].total_estimated_budget
        rec_est = tiers_out["comfortable"].total_estimated_budget
        prem_est = tiers_out["premium"].total_estimated_budget

        # Enforce mathematical ordering only if user/mode quirk caused inversion (never distort property prices!)
        if min_est is not None and rec_est is not None and rec_est < min_est:
            rec_est = min_est
            tiers_out["comfortable"].total_estimated_budget = rec_est
        if rec_est is not None and prem_est is not None and prem_est < rec_est:
            prem_est = rec_est
            tiers_out["premium"].total_estimated_budget = prem_est

        # 5. Active Trip Estimate (respects actual selected accommodation, preferred transport, & post-itinerary costs!)
        user_local_mode = (request.preferred_transport or "auto").strip().lower()
        if post_transit_cost is not None:
            active_local_calc = compute_local_transport_leg_cost(
                mode=user_local_mode,
                distance_km=daily_km_avg,
                party_size=party_size,
                include_base_fare=(daily_km_avg > 0),
            )
            active_local_cost = post_transit_cost
        else:
            active_local_calc = compute_local_transport_leg_cost(
                mode=user_local_mode,
                distance_km=daily_km_avg,
                party_size=party_size,
                include_base_fare=(daily_km_avg > 0),
            )
            active_local_cost = round_inr(active_local_calc["total_cost"] * duration_days) if daily_km_avg > 0 else 0.0

        # Active accommodation: NEVER silently deduct an unselected stay in post-itinerary breakdown!
        proposed_acc_obj, proposed_acc_cost, _ = tier_accommodations["comfortable"]
        if request.accommodation_category:
            cat_norm = AccommodationService.normalize_category(request.accommodation_category)
            if cat_norm == "ultra_budget":
                proposed_acc_obj, proposed_acc_cost, _ = tier_accommodations["economical"]
            elif cat_norm == "ultra_luxury":
                proposed_acc_obj, proposed_acc_cost, _ = tier_accommodations["premium"]

        proposed_units = None
        proposed_model = None
        if proposed_acc_obj is not None:
            _, proposed_units, proposed_model, _ = self.calculate_stay_cost(proposed_acc_obj, party_size, nights)

        acc_is_selected = selected_acc_obj is not None
        if nights == 0:
            active_acc_cost: Optional[float] = 0.0
            assumptions.append("One-day itinerary: 0 overnight stays included (no overnight accommodation required).")
        elif acc_is_selected:
            active_acc_cost = selected_acc_cost
        elif estimate_mode == "pre_itinerary":
            # Pre-itinerary estimate includes representative tier property so users see realistic trip totals
            active_acc_cost = proposed_acc_cost
            if active_acc_cost is None:
                missing_components.append("accommodation")
        else:
            # Post-itinerary without user-selected hotel: DO NOT silently deduct unselected hotel!
            active_acc_cost = None
            missing_components.append("unselected_accommodation")

        ic_is_selected = sel_ic_cost is not None
        if ic_is_selected:
            active_ic_cost: Optional[float] = sel_ic_cost
            active_ic_mode = sel_ic_mode
        elif estimate_mode == "pre_itinerary" and intercity_tiers["comfortable"][1] is not None:
            active_ic_mode, active_ic_cost = intercity_tiers["comfortable"]
        else:
            active_ic_cost = None
            active_ic_mode = None
            if request.origin_city and estimate_mode == "post_itinerary" and "unselected_intercity_transport" not in missing_components:
                missing_components.append("unselected_intercity_transport")

        active_meal_cost: Optional[float] = (
            round_inr(party_size * duration_days * float(meal_rates.get("comfortable", 650.0)))
            if request.include_meals
            else None
        )
        subtotal_active = (
            (active_acc_cost or 0.0)
            + active_local_cost
            + (active_ic_cost or 0.0)
            + adm_cost
            + (active_meal_cost or 0.0)
        )
        active_inc_cost: Optional[float] = (
            round_inr(subtotal_active * float(inc_pcts.get("comfortable", 0.08)))
            if request.include_incidentals
            else None
        )
        active_total = round_inr(subtotal_active + (active_inc_cost or 0.0))

        # Completeness determination
        if nights > 0 and not all_accommodations:
            completeness = "insufficient_data"
        elif missing_components:
            completeness = "partial"
        else:
            completeness = "complete"

        # 6. Dynamic Slider Maximum
        slider_cfg = benchmarks.get("slider_configuration", {})
        candidates_max = [
            float(slider_cfg.get("default_initial_slider_max_inr", 100000.0)),
        ]
        if prem_est is not None:
            candidates_max.append(prem_est * float(slider_cfg.get("headroom_multiplier", 1.35)))
        if rec_est is not None:
            candidates_max.append(rec_est * float(slider_cfg.get("recommended_fallback_multiplier", 1.8)))
        if request.selected_total_budget is not None:
            candidates_max.append(
                request.selected_total_budget * float(slider_cfg.get("selected_budget_headroom", 1.25))
            )
        suggested_slider_max = round_up_nice_inr(max(candidates_max))
        suggested_step = nice_slider_step(suggested_slider_max)

        # 7. Selected Budget, Per-Person, Shortfall & Suitability
        sel_budget = round_inr(request.selected_total_budget) if request.selected_total_budget is not None else None
        per_person = round_inr(sel_budget / party_size) if sel_budget is not None else None
        per_person_per_day = round_inr(sel_budget / (party_size * duration_days)) if sel_budget is not None else None

        remaining = round_inr(sel_budget - active_total) if sel_budget is not None else None
        shortfall = round_inr(max(0.0, active_total - sel_budget)) if sel_budget is not None else None

        warning_msg: Optional[str] = None
        if completeness == "insufficient_data":
            suitability = "Insufficient Data"
            warning_msg = f"Accommodation inventory data is unavailable for {dest_name}; totals reflect partial known costs only."
        elif sel_budget is None:
            suitability = "Partial Estimate" if completeness == "partial" else "Comfortable"
        elif min_est is not None and sel_budget < min_est:
            suitability = "Below Estimated Minimum"
            shortfall_vs_min = round_inr(min_est - sel_budget)
            warning_msg = (
                f"Your selected budget is {format_inr(sel_budget)} for {party_size} traveller{'s' if party_size > 1 else ''}. "
                f"This provides approximately {format_inr(per_person or 0)} per person for the trip. "
                f"The estimated minimum expenditure is {format_inr(min_est)}"
                f"{' (partial estimate)' if completeness == 'partial' else ''}. "
                f"You may need an additional {format_inr(shortfall_vs_min)}."
            )
        elif rec_est is not None and sel_budget < rec_est:
            suitability = "Economical"
        elif prem_est is not None and sel_budget < prem_est:
            suitability = "Comfortable"
        else:
            suitability = "Premium"

        # 8. Build transparent itemized line items
        line_items: List[BudgetLineItemSchema] = []

        if nights == 0:
            line_items.append(
                BudgetLineItemSchema(
                    key="accommodation",
                    label="Accommodation",
                    amount=0.0,
                    status="not_applicable",
                    provenance_tier="TIER_3_COMPUTED",
                    is_selected=False,
                    included_in_total=True,
                    details="One-day trip (0 nights). No overnight stay required.",
                    formula="max(duration_days - 1, 0) = 0 nights",
                )
            )
        elif acc_is_selected and selected_acc_obj is not None:
            _, u_cnt, u_mod, u_name = self.calculate_stay_cost(selected_acc_obj, party_size, nights)
            rate_val = selected_acc_obj.price_per_bed if u_mod == "per_bed" and selected_acc_obj.price_per_bed is not None else selected_acc_obj.price_per_night
            line_items.append(
                BudgetLineItemSchema(
                    key="accommodation",
                    label="Accommodation (Selected)",
                    amount=active_acc_cost,
                    status="verified" if selected_acc_obj.is_verified else "estimated",
                    provenance_tier="TIER_2_BENCHMARK_TARIFF",
                    is_selected=True,
                    included_in_total=True,
                    details=f"{selected_acc_obj.name} — {u_cnt} {u_name}{'s' if u_cnt != 1 else ''} × {nights} night{'s' if nights != 1 else ''}",
                    formula=f"{u_cnt} × {format_inr(rate_val)} × {nights} nights",
                )
            )
        elif estimate_mode == "post_itinerary":
            line_items.append(
                BudgetLineItemSchema(
                    key="accommodation",
                    label="Accommodation (Not Selected)",
                    amount=proposed_acc_cost,
                    status="unselected",
                    provenance_tier="TIER_2_BENCHMARK_TARIFF",
                    is_selected=False,
                    included_in_total=False,
                    details=(
                        f"Not deducted from total. Proposed estimate: {proposed_acc_obj.name} ({proposed_units} rooms × {nights} nights)"
                        if proposed_acc_obj
                        else "No property selected and no cataloged accommodation available."
                    ),
                )
            )
        else:
            line_items.append(
                BudgetLineItemSchema(
                    key="accommodation",
                    label="Accommodation (Estimated)",
                    amount=active_acc_cost,
                    status="estimated" if active_acc_cost is not None else "unknown",
                    provenance_tier="TIER_2_BENCHMARK_TARIFF",
                    is_selected=False,
                    included_in_total=active_acc_cost is not None,
                    details=(
                        f"Representative benchmark: {proposed_acc_obj.name} ({proposed_units} units × {nights} nights)"
                        if proposed_acc_obj
                        else "Unavailable — no accommodation data for this destination."
                    ),
                )
            )

        adm_details = (
            f"Known admissions for {party_size} traveller{'s' if party_size > 1 else ''}"
            + (f" ({unknown_cnt} stop(s) have unverified/unknown fees)" if unknown_cnt > 0 else "")
        )
        line_items.append(
            BudgetLineItemSchema(
                key="attraction_admissions",
                label="Attraction Entry Fees",
                amount=adm_cost,
                status="unknown" if (unknown_cnt > 0 and adm_cost == 0.0) else ("computed" if estimate_mode == "post_itinerary" else "estimated"),
                provenance_tier="TIER_1_AND_TIER_2_MIXED" if unknown_cnt == 0 else "PARTIAL_UNVERIFIED_FEES",
                is_selected=True,
                included_in_total=True,
                details=adm_details,
                formula="sum(known_entry_fee × party_size)",
            )
        )

        local_desc = (
            f"{user_local_mode.title()} — {active_local_calc['vehicles_needed']} "
            f"{'ticket' if active_local_calc['billing_type'] == 'per_person' else 'vehicle'}"
            f"{'s' if active_local_calc['vehicles_needed'] != 1 else ''}"
            if active_local_calc["billing_type"] != "free"
            else "Walking (zero transit fare)"
        )
        line_items.append(
            BudgetLineItemSchema(
                key="local_transport",
                label="Local Transportation",
                amount=active_local_cost,
                status="computed",
                provenance_tier="TIER_3_COMPUTED",
                is_selected=True,
                included_in_total=True,
                details=f"{local_desc} across ~{round(local_dist_km, 1)} km ({'itinerary route' if post_transit_cost is not None else 'benchmark estimate'})",
                formula="ceil(party_size / capacity) × vehicle_fare" if active_local_calc["billing_type"] == "per_vehicle" else "party_size × per_person_fare",
            )
        )

        if active_ic_cost is not None:
            line_items.append(
                BudgetLineItemSchema(
                    key="intercity_transport",
                    label=f"Intercity Transport ({trip_type.replace('_', '-')})",
                    amount=active_ic_cost,
                    status="computed" if ic_is_selected else "estimated",
                    provenance_tier="TIER_2_BENCHMARK_TARIFF",
                    is_selected=ic_is_selected,
                    included_in_total=True,
                    details=f"{(active_ic_mode or 'estimated').title()} from {request.origin_city} to {dest_name} for {party_size} traveller{'s' if party_size > 1 else ''}",
                )
            )
        else:
            line_items.append(
                BudgetLineItemSchema(
                    key="intercity_transport",
                    label="Intercity Transport",
                    amount=None,
                    status="unselected" if request.origin_city else "unknown",
                    provenance_tier="TIER_2_BENCHMARK_TARIFF",
                    is_selected=False,
                    included_in_total=False,
                    details=(
                        "Select an intercity transport mode to include fare."
                        if request.origin_city
                        else "Not included — enter a departure city to estimate intercity transit."
                    ),
                )
            )

        if request.include_meals:
            line_items.append(
                BudgetLineItemSchema(
                    key="meals",
                    label="Estimated Meals",
                    amount=active_meal_cost,
                    status="estimated",
                    provenance_tier="TIER_2_CURATED_BENCHMARK_ASSUMPTION",
                    is_selected=True,
                    included_in_total=True,
                    details=f"Benchmark ₹{int(meal_rates.get('comfortable', 650))}/person/day × {party_size} × {duration_days} day(s)",
                    formula=f"{party_size} × {duration_days} × ₹{int(meal_rates.get('comfortable', 650))}",
                )
            )

        if request.include_incidentals:
            line_items.append(
                BudgetLineItemSchema(
                    key="incidentals",
                    label="Incidentals & Contingency",
                    amount=active_inc_cost,
                    status="estimated",
                    provenance_tier="TIER_2_CURATED_BENCHMARK_ASSUMPTION",
                    is_selected=True,
                    included_in_total=True,
                    details=f"Optional {int(round(float(inc_pcts.get('comfortable', 0.08)) * 100))}% buffer for water, parking, tips & unforeseen costs",
                )
            )

        # Standard transparent assumptions
        assumptions.insert(0, "Entered budget represents the TOTAL GROUP BUDGET (never multiplied by traveller count).")
        assumptions.append("No real-time room availability, dynamic surge pricing, or live carrier booking is implied.")
        assumptions.append("Meal and incidental lines are configurable Tier 2 benchmark assumptions, not vendor quotes.")

        return BudgetEstimateResponse(
            destination_id=dest_id,
            destination_name=dest_name,
            estimate_mode=estimate_mode,
            party_size=party_size,
            duration_days=duration_days,
            nights=nights,
            minimum_estimated_budget=min_est,
            recommended_budget=rec_est,
            premium_estimated_budget=prem_est,
            suggested_slider_maximum=suggested_slider_max,
            suggested_slider_step=suggested_step,
            selected_total_budget=sel_budget,
            budget_per_person=per_person,
            budget_per_person_per_day=per_person_per_day,
            estimated_accommodation_cost=active_acc_cost,
            estimated_local_transport_cost=active_local_cost,
            estimated_intercity_transport_cost=active_ic_cost,
            estimated_attraction_entry_cost=adm_cost,
            estimated_meal_cost=active_meal_cost,
            estimated_incidental_cost=active_inc_cost,
            estimated_total_expenditure=active_total,
            accommodation_is_selected=acc_is_selected,
            proposed_accommodation_cost=proposed_acc_cost if not acc_is_selected else None,
            proposed_accommodation_name=proposed_acc_obj.name if (proposed_acc_obj and not acc_is_selected) else None,
            proposed_rooms_needed=proposed_units if not acc_is_selected else None,
            proposed_pricing_model=proposed_model if not acc_is_selected else None,
            intercity_trip_type=trip_type,
            intercity_is_selected=ic_is_selected,
            intercity_mode_used=active_ic_mode,
            local_transport_mode=user_local_mode,
            local_vehicles_needed=active_local_calc["vehicles_needed"],
            local_vehicle_capacity=active_local_calc["passengers_per_vehicle"],
            local_billing_type=active_local_calc["billing_type"],
            paid_attractions_count=paid_cnt,
            free_attractions_count=free_cnt,
            unknown_fee_attractions_count=unknown_cnt,
            remaining_budget=remaining,
            budget_shortfall=shortfall,
            budget_suitability=suitability,
            estimate_completeness=completeness,
            missing_cost_components=missing_components,
            tiers=tiers_out,
            line_items=line_items,
            warning_message=warning_msg,
            assumptions=assumptions,
            calculation_methodology={
                "nights_formula": "max(duration_days - 1, 0) unless explicit check-in/out dates provided",
                "rooms_formula": "ceil(party_size / room_capacity) for room-based; party_size beds for per-bed",
                "local_transport_formula": "ceil(party_size / vehicle_capacity) × vehicle_fare or party_size × ticket_fare",
                "total_formula": "accommodation + local_transport + intercity_transport + attraction_admissions + meals + incidentals",
                "double_count_protection": "post_itinerary mode reads itinerary.total_estimated_cost components directly without re-adding",
            },
            provenance_information={
                "benchmarks_source": "data/budget_benchmarks.json",
                "classification": benchmarks.get("classification", "TIER_2_CURATED_BENCHMARK_ASSUMPTION"),
                "tiers": {
                    "tier_1": "Verified factual prices when documented",
                    "tier_2": "Curated regional benchmark estimates & configurable assumptions",
                    "tier_3": "Deterministic computed values using documented formulas",
                },
            },
        )
