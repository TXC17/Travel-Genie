"""
Destination and Seasonality Business Logic Service.
"""

import json
from pathlib import Path
from typing import List, Optional, Dict
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.models.destination import Destination, SeasonalData
from app.models.attraction import Attraction
from app.schemas.destination import DestinationResponse, DestinationDetailResponse, SeasonalDataResponse
from app.core.exceptions import EntityNotFoundException


def _load_aliases_index() -> Dict[str, List[str]]:
    base_dir = Path(__file__).resolve().parent.parent.parent
    data_dir = base_dir.parent / "data" if (base_dir.parent / "data").exists() else base_dir / "data"
    aliases_path = data_dir / "destination_aliases.json"
    if aliases_path.is_file():
        try:
            with open(aliases_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            return {k.lower(): [a.lower() for a in v.get("aliases", [])] for k, v in raw.items()}
        except Exception:
            pass
    return {}


class DestinationService:
    @staticmethod
    def resolve_destination_id(destination_id: str) -> str:
        """Resolve an alias or legacy name (e.g. 'port-blair', 'madikeri', 'panaji', 'bangalore') to canonical ID."""
        if not destination_id:
            return destination_id
        clean = destination_id.lower().strip().replace("-", " ").replace("_", " ")
        slug = destination_id.lower().strip().replace("-", "_")
        aliases_map = _load_aliases_index()
        if slug in aliases_map:
            return slug
        for canon_id, alias_list in aliases_map.items():
            if clean == canon_id.replace("_", " ") or clean in alias_list:
                return canon_id
        return destination_id.lower().strip()

    @staticmethod
    def get_all_destinations(
        db: Session,
        active_only: bool = True,
        search_query: Optional[str] = None,
        state: Optional[str] = None,
    ) -> List[DestinationResponse]:
        """Fetch all supported destinations with optional search (name, state, aliases) and state filter."""
        query = db.query(Destination)
        if active_only:
            query = query.filter(Destination.is_active == True)
        if state:
            query = query.filter(Destination.state.ilike(state.strip()))
        destinations = query.order_by(Destination.name).all()

        if search_query and search_query.strip():
            q = search_query.strip().lower()
            aliases_map = _load_aliases_index()
            filtered = []
            for d in destinations:
                alias_hit = any(q in a for a in aliases_map.get(d.id.lower(), []))
                if q in d.name.lower() or q in d.state.lower() or q in d.id.lower() or alias_hit:
                    filtered.append(d)
            destinations = filtered

        return [DestinationResponse.model_validate(d) for d in destinations]

    @staticmethod
    def get_destination_by_id(db: Session, destination_id: str) -> DestinationDetailResponse:
        """Fetch a single destination by ID or alias including seasonal curve and attraction counts."""
        resolved_id = DestinationService.resolve_destination_id(destination_id)
        dest = db.query(Destination).filter(Destination.id == resolved_id).first()
        if not dest:
            raise EntityNotFoundException("Destination", destination_id)

        attractions_count = db.query(Attraction).filter(Attraction.destination_id == dest.id).count()
        seasonal_records = (
            db.query(SeasonalData)
            .filter(SeasonalData.destination_id == dest.id)
            .order_by(SeasonalData.month)
            .all()
        )

        response = DestinationDetailResponse.model_validate(dest)
        response.seasonal_records = [SeasonalDataResponse.model_validate(s) for s in seasonal_records]
        response.attractions_count = attractions_count
        return response

    @staticmethod
    def get_seasonal_records(db: Session, destination_id: str) -> List[SeasonalDataResponse]:
        """Fetch all 12-month climate records for a destination (supports alias lookup)."""
        resolved_id = DestinationService.resolve_destination_id(destination_id)
        dest = db.query(Destination).filter(Destination.id == resolved_id).first()
        if not dest:
            raise EntityNotFoundException("Destination", destination_id)

        records = (
            db.query(SeasonalData)
            .filter(SeasonalData.destination_id == dest.id)
            .order_by(SeasonalData.month)
            .all()
        )
        return [SeasonalDataResponse.model_validate(r) for r in records]
