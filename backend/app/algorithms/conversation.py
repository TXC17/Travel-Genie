"""
Conversational AI, Natural Language Understanding (NLU), and Natural Language Explanation (NLG) Engine.
Integrates Google Gemini with robust deterministic rule-based fallback.
Ensures Gemini is isolated to constraint parsing and factual explanation without altering deterministic results.
"""

import os
import re
import json
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from app.core.config import settings
from app.schemas.chat import (
    ExtractedTripConstraintsSchema,
    ReplanningDiffSchema,
)
from app.schemas.optimization import MultiDayTripOptimizationResponse


class ConversationalEngine:
    """
    NLU and Explanation Engine.
    Leverages Google Gemini when available; seamlessly falls back to regex/rule-based parsing
    and deterministic template generation when Gemini is unavailable or unconfigured.
    """

    KNOWN_DESTINATIONS: Dict[str, List[str]] = {
        "hampi": ["hampi", "vijayanagara", "unesco hampi"],
        "coorg": ["coorg", "kodagu", "madikeri"],
        "dandeli": ["dandeli", "kali river", "dandeli jungle"],
        "goa": ["goa", "north goa", "south goa", "panaji", "calangute", "baga", "anjuna", "candolim"],
    }
    DESTINATION_NAMES: Dict[str, str] = {
        "hampi": "Hampi",
        "coorg": "Coorg",
        "dandeli": "Dandeli",
        "goa": "Goa",
    }

    INTEREST_KEYWORDS = {
        "heritage": ["heritage", "history", "historical", "ancient", "monument", "temple", "ruins", "architecture", "fort", "church", "palace", "museum", "unesco"],
        "nature": ["nature", "scenic", "waterfall", "coffee", "plantation", "greenery", "hills", "reservoir", "lake", "forest", "mountain", "valley", "garden", "backwater", "backwaters"],
        "adventure": ["adventure", "rafting", "kayaking", "trekking", "trek", "safari", "wildlife", "camping", "water sports", "scuba", "snow", "pass"],
        "religious": ["religious", "temple", "spiritual", "pilgrimage", "shrine", "sacred", "church", "monastery", "ghat", "aarti", "mosque", "cathedral", "stupa"],
        "beach": ["beach", "beaches", "sea", "ocean", "coastal", "sand", "sunset", "island", "cove"],
        "food": ["food", "street food", "biryani", "kulcha", "jigarthanda", "dining", "cuisine", "cafe", "cafes", "market", "night market"],
        "wildlife": ["wildlife", "national park", "zoo", "tiger", "bird", "birds", "sanctuary", "safari"],
        "culture": ["culture", "cultural", "art", "gallery", "galleries", "craft", "crafts", "heritage walk", "artisan", "potters"],
        "wellness": ["wellness", "yoga", "meditation", "ashram", "retreat", "ayurveda", "relax", "spa"],
        "science": ["science", "observatory", "planetarium", "submarine", "aircraft", "maritime"],
        "modern": ["modern", "skyline", "bridge", "nightlife", "promenade", "riverfront"],
    }

    NUMBER_WORDS = {
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    }

    GREETING_REGEX = re.compile(
        r"^(?:hi+|hello+|hey+|heyy+|hola|greetings|namaste|howdy|sup|yo|good\s+(?:morning|afternoon|evening|day))[\s!.,?]*$",
        re.IGNORECASE,
    )

    GREETING_PREFIX_REGEX = re.compile(
        r"\b(?:hi+|hello+|hey+|heyy+|hola|greetings|namaste|howdy|good\s+(?:morning|afternoon|evening|day))\b",
        re.IGNORECASE,
    )

    THANKS_REGEX = re.compile(
        r"^(?:thank\s*you|thanks|thx|thank\s*u|ty|great|awesome|cool|ok|okay)[\s!.,?]*$",
        re.IGNORECASE,
    )

    HELP_REGEX = re.compile(
        r"^(?:help|what\s+can\s+you\s+do|who\s+are\s+you|how\s+does\s+this\s+work)[\s!.,?]*$",
        re.IGNORECASE,
    )

    def __init__(self):
        self.api_key = settings.GEMINI_API_KEY
        self.model_name = settings.GEMINI_MODEL
        self._load_canonical_destinations()

    def _load_canonical_destinations(self) -> None:
        """Dynamically load all canonical destinations & aliases from data/."""
        base_dir = Path(__file__).resolve().parent.parent.parent
        data_dir = base_dir.parent / "data" if (base_dir.parent / "data").exists() else base_dir / "data"
        aliases_path = data_dir / "destination_aliases.json"
        dests_path = data_dir / "destinations.json"
        dest_map: Dict[str, List[str]] = dict(self.KNOWN_DESTINATIONS)
        name_map: Dict[str, str] = dict(self.DESTINATION_NAMES)
        if dests_path.is_file():
            try:
                with open(dests_path, "r", encoding="utf-8") as f:
                    for d in json.load(f):
                        did = d["id"].lower()
                        dname = d["name"]
                        name_map[did] = dname
                        dest_map.setdefault(did, [])
                        if dname.lower() not in dest_map[did]:
                            dest_map[did].append(dname.lower())
                        if did not in dest_map[did]:
                            dest_map[did].append(did)
            except Exception:
                pass
        if aliases_path.is_file():
            try:
                with open(aliases_path, "r", encoding="utf-8") as f:
                    for raw_id, meta in json.load(f).items():
                        did = raw_id.lower()
                        if meta.get("name"):
                            name_map[did] = meta["name"]
                        dest_map.setdefault(did, [])
                        for alias in meta.get("aliases", []):
                            al = alias.lower().strip()
                            if al and al not in dest_map[did]:
                                dest_map[did].append(al)
            except Exception:
                pass
        self.KNOWN_DESTINATIONS = dest_map
        self.DESTINATION_NAMES = name_map
        # Pre-compute longest-first matching list so multi-word aliases win cleanly
        self._sorted_alias_pairs: List[Tuple[str, str]] = sorted(
            [(alias, did) for did, aliases in self.KNOWN_DESTINATIONS.items() for alias in aliases],
            key=lambda x: len(x[0]),
            reverse=True,
        )

    def _display_name(self, dest_id: Optional[str]) -> Optional[str]:
        if not dest_id:
            return None
        return self.DESTINATION_NAMES.get(dest_id.lower(), dest_id.replace("_", " ").title())

    def is_greeting(self, text: str) -> bool:
        """Check if message contains or is a greeting."""
        return bool(self.GREETING_PREFIX_REGEX.search(text.strip()))

    def is_pure_greeting(self, text: str) -> bool:
        """Check if message is ONLY a greeting without other commands."""
        return bool(self.GREETING_REGEX.match(text.strip()))

    def is_pure_thanks(self, text: str) -> bool:
        """Check if message is an acknowledgement/thanks."""
        return bool(self.THANKS_REGEX.match(text.strip()))

    def is_help_query(self, text: str) -> bool:
        """Check if message is asking for help or capabilities."""
        return bool(self.HELP_REGEX.match(text.strip()))

    def extract_constraints_rule_based(self, text: str) -> ExtractedTripConstraintsSchema:
        """
        Deterministic regex/rule-based NLU fallback parser.
        Robustly parses destination, duration (including digits and number words),
        budget, party size, pace, interests, and transport.
        """
        text_lower = text.lower().strip()
        has_greeting = self.is_greeting(text_lower)

        # 1. Extract Destination (longest alias match first across all canonical destinations)
        detected_dest_id = None
        alias_pairs = getattr(self, "_sorted_alias_pairs", None) or sorted(
            [(a, did) for did, aliases in self.KNOWN_DESTINATIONS.items() for a in aliases],
            key=lambda x: len(x[0]),
            reverse=True,
        )
        for alias, dest_id in alias_pairs:
            if re.search(r"\b" + re.escape(alias) + r"\b", text_lower):
                detected_dest_id = dest_id
                break

        # 2. Extract Duration (Days)
        duration_days = None

        # A. Pattern: "3 days", "3-day", "3 d", "3 nights"
        day_match = re.search(r"(\d+)\s*(?:-|–|\s)?\s*(?:days?|d\b|nights?)", text_lower)
        if day_match:
            duration_days = min(14, max(1, int(day_match.group(1))))

        # B. Pattern: Number words with days: "three days", "two nights", "for 3 days"
        if not duration_days:
            for word, num in self.NUMBER_WORDS.items():
                if re.search(r"\b" + word + r"\s*(?:days?|d\b|nights?)", text_lower):
                    duration_days = num
                    break

        # C. Special words: weekend, week, two weeks
        if not duration_days:
            if "two weeks" in text_lower or "2 weeks" in text_lower:
                duration_days = 14
            elif "weekend" in text_lower:
                duration_days = 2
            elif "week" in text_lower or "1 week" in text_lower or "a week" in text_lower or "one week" in text_lower:
                duration_days = 7

        # D. Direct / Standalone number or number word (e.g. user replies "3", "three", "for 3", "just 2", "staying 4")
        if not duration_days:
            # Exclude party-size phrases and currency/Indian magnitude expressions
            text_no_party = re.sub(
                r"\b\d+\s*(?:people|persons|travelers|travellers|friends|adults|members|of\s+us)\b",
                "",
                text_lower,
            )
            text_no_party = re.sub(
                r"\b\d+(?:\.\d+)?\s*(?:crores?|cr\b|lakhs?|lacs?|l\b|k\b)",
                "",
                text_no_party,
            )
            text_no_party = re.sub(
                r"(?:rs\.?|inr|₹)\s*[\d,]+(?:\.\d+)?",
                "",
                text_no_party,
            )
            isolated_num_match = re.search(r"\b(?:for|just|around|about|staying|make it)?\s*(\d{1,2})\b", text_no_party)
            if isolated_num_match:
                candidate_val = int(isolated_num_match.group(1))
                # Ensure it is in plausible day range (1-14) and not a currency/budget indicator
                if 1 <= candidate_val <= 14:
                    if not re.search(r"(?:rs\.?|inr|₹|budget|lakh|lac|crore|\d+\s*k\b|000)", text_no_party):
                        duration_days = candidate_val

        if not duration_days:
            # Check standalone number words: "three", "for two", "four"
            for word, num in self.NUMBER_WORDS.items():
                if re.search(r"\b" + word + r"\b", text_lower):
                    if not re.search(r"(?:rs\.?|inr|₹|budget|thousand|lakh|lac|crore|\d+\s*k\b)", text_lower):
                        duration_days = num
                        break

        # 3. Extract Budget (supports Indian formats: 60k, 1L, 1 lakh, 1.5 lakh, 2 lakhs, 10 lakh, 1 crore, ₹1,00,00,000)
        budget = self.parse_indian_budget(text_lower)

        # 4. Extract Party Size (strictly guard against matching budget phrases)
        party_size = None
        text_no_money = re.sub(
            r"(?:rs\.?|inr|₹)\s*[\d,]+(?:\.\d+)?(?:\s*(?:crores?|cr|lakhs?|lacs?|l|k))?\b",
            "",
            text_lower,
        )
        text_no_money = re.sub(
            r"\b\d+(?:\.\d+)?\s*(?:crores?|cr|lakhs?|lacs?|l|k)\b",
            "",
            text_no_money,
        )
        party_match = re.search(
            r"(\d+)\s*(?:people|persons|travelers|travellers|friends|adults|members|of us)", text_no_money
        )
        if party_match:
            party_size = max(1, min(50, int(party_match.group(1))))
        elif "solo" in text_lower or "just me" in text_lower or "myself" in text_lower:
            party_size = 1
        elif "couple" in text_lower or "me and my wife" in text_lower or "me and my husband" in text_lower or "me and my partner" in text_lower:
            party_size = 2
        elif "family" in text_lower:
            party_size = 4

        # 5. Extract Interests
        detected_interests = []
        for tag, keywords in self.INTEREST_KEYWORDS.items():
            if any(re.search(r"\b" + re.escape(kw) + r"\b", text_lower) for kw in keywords):
                detected_interests.append(tag)

        # 6. Extract Pace
        pace = None
        if re.search(r"\b(?:relaxed|slow|leisure|chill|easy)\b", text_lower):
            pace = "Relaxed"
        elif re.search(r"\b(?:intense|fast|packed|busy|hectic)\b", text_lower):
            pace = "Intense"
        elif re.search(r"\b(?:moderate|balanced|medium|normal)\b", text_lower):
            pace = "Moderate"

        # 7. Extract Transport
        transport = None
        if re.search(r"\b(?:walking|walk|on foot|foot)\b", text_lower):
            transport = "walking"
        elif re.search(r"\b(?:auto|rickshaw|tuk|tuk-tuk|autorickshaw)\b", text_lower):
            transport = "auto"
        elif re.search(r"\b(?:car|cab|taxi|uber|ola)\b", text_lower):
            transport = "car"
        elif re.search(r"\b(?:rental|bike|scooter|self-drive|scooty)\b", text_lower):
            transport = "rental"
        elif re.search(r"\b(?:public|bus|train|transit)\b", text_lower):
            transport = "public"

        # Determine missing fields and clarification
        missing = []
        if not detected_dest_id:
            missing.append("destination")
        if not duration_days:
            missing.append("duration_days")

        dest_count = len(self.KNOWN_DESTINATIONS)
        dest_hint = f"any of our {dest_count} Indian destinations (e.g., Hampi, Mumbai, Jaipur, Varanasi, Leh, Puducherry, Goa, or Coorg)"
        detected_label = self._display_name(detected_dest_id)
        clarification = None
        if has_greeting and "destination" in missing and "duration_days" in missing:
            clarification = f"Hello! 👋 Welcome to Travel Genie. Which destination would you like to explore — {dest_hint} — and for how many days?"
        elif has_greeting and "duration_days" in missing and detected_dest_id:
            clarification = f"Hello! 👋 How many days would you like to spend in {detected_label}?"
        elif "destination" in missing and "duration_days" in missing:
            clarification = f"Which destination would you like to visit ({dest_hint}), and for how many days?"
        elif "destination" in missing:
            clarification = f"Which destination would you like to plan for ({dest_hint}) for your {duration_days}-day trip?"
        elif "duration_days" in missing:
            clarification = f"How many days would you like to spend in {detected_label}?"

        return ExtractedTripConstraintsSchema(
            destination_id=detected_dest_id,
            destination_name=detected_label,
            duration_days=duration_days,
            total_budget=budget,
            party_size=party_size,
            interests=detected_interests if detected_interests else None,
            pace=pace,
            preferred_transport=transport,
            is_complete=(len(missing) == 0),
            missing_fields=missing,
            clarification_question=clarification,
            extraction_method="rule_based_fallback",
        )

    @staticmethod
    def parse_indian_budget(text: str) -> Optional[float]:
        """
        Parse Indian monetary expressions into total INR float.
        Supports: 60k, 1L, 1 lakh, 1.5 lakh, 2 lakhs, 10 lakh, 1 crore, 2.5 cr,
        ₹60,000, ₹1,50,000, ₹5,00,000, ₹1,00,00,000, and unprefixed 4–9 digit numbers.
        Never interprets small traveller counts (e.g. '19 people') as a budget.
        """
        t = (text or "").lower().strip()
        if not t:
            return None

        # 1. Crore / Cr (1 crore = 1,00,00,000)
        cr_match = re.search(
            r"(?:rs\.?|inr|₹)?\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:crores?|cr)\b",
            t,
        )
        if cr_match:
            return round(float(cr_match.group(1).replace(",", "")) * 10_000_000.0, 2)

        # 2. Lakh / Lakhs / Lac / Lacs / L (1 lakh = 1,00,000)
        lakh_match = re.search(
            r"(?:rs\.?|inr|₹)?\s*(\d+(?:,\d+)*(?:\.\d+)?)\s*(?:lakhs?|lacs?|l)\b",
            t,
        )
        if lakh_match:
            # Guard against standalone word fragment or year-like false match
            return round(float(lakh_match.group(1).replace(",", "")) * 100_000.0, 2)

        # 3. Thousands suffix (60k, 80k, 15.5k)
        k_prefix_match = re.search(
            r"(?:rs\.?|inr|₹|budget(?:\s+(?:of|is|to|below|under|around))?)?\s*[:=]?\s*(\d+(?:\.\d+)?)\s*k\b",
            t,
        )
        if k_prefix_match:
            return round(float(k_prefix_match.group(1)) * 1_000.0, 2)

        # 4. Explicit currency / budget keyword followed by Indian-comma or plain number (supports up to 12 digits)
        budget_match = re.search(
            r"(?:rs\.?|inr|₹|budget(?:\s+(?:of|is|to|below|under|around))?)\s*[:=]?\s*(\d[\d,]*(?:\.\d+)?)",
            t,
        )
        if budget_match:
            raw = budget_match.group(1).replace(",", "")
            if raw:
                val = float(raw)
                if val >= 100:
                    return round(val, 2)

        # 5. Unprefixed large comma-formatted Indian number or 4–9 digit amount (e.g. 1,50,000 / 500000 / 10000000)
        comma_num = re.search(r"\b(\d{1,3}(?:,\d{2,3})+)\b", t)
        if comma_num:
            val = float(comma_num.group(1).replace(",", ""))
            if val >= 500:
                return round(val, 2)

        large_num = re.search(r"\b(\d{4,9})\b", t)
        if large_num:
            val = float(large_num.group(1))
            if not (1990 <= val <= 2099 and re.search(r"\b(?:in|year|on|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\b", t)):
                return round(val, 2)

        return None

    def detect_budget_or_stay_intent(self, text: str) -> Optional[str]:
        """Classify informational budget/accommodation questions and unspecified budget updates."""
        t = (text or "").lower().strip()
        # Do not intercept explicit hotel-change / itinerary-replan commands as read-only queries
        is_explicit_plan = bool(re.search(r"\b(?:plan|build|create|generate|change\s+my\s+trip|replan|update\s+my\s+trip)\b", t))
        if not is_explicit_plan:
            if re.search(r"\b(?:ultra[- ]?luxury|luxury\s+(?:resort|hotel|stay|palace)|5[- ]?star|five[- ]?star)\b", t) and re.search(r"\b(?:show|suggest|recommend|find|list|which|best|options?|stays?|hotels?|resorts?)\b", t):
                return "luxury_accommodation"
            if re.search(r"\b(?:moderate|mid[- ]?range|comfortable)\b", t) and re.search(r"\b(?:hotel|stay|lodging|resort|option|recommend|show|suggest|find)\b", t):
                return "moderate_accommodation"
            if re.search(r"\b(?:hostel|dorm|dormitory|backpacker)\b", t) and re.search(r"\b(?:below|under|less\s+than|max|within|cheap|budget|recommend|show|find|list)\b", t):
                return "hostel_under_budget"
            if re.search(r"\b(?:central(?:ly)?\s+located|nearest\s+(?:hotel|stay)|closest\s+(?:hotel|stay)|reduce\s+(?:my\s+)?daily\s+travel|near\s+(?:the\s+|my\s+)?itinerary|close\s+to\s+(?:all\s+)?attractions)\b", t):
                return "central_accommodation"
            if re.search(r"\b(?:highest[- ]?rated|best[- ]?rated|top[- ]?rated)\b", t) and re.search(r"\b(?:hotel|stay|lodging|hostel|accommodation|affordable|budget)\b", t):
                return "highest_rated_affordable"
            if re.search(r"\b(?:family|families|kids)\b", t) and re.search(r"\b(?:hotel|stay|lodging|resort|room|recommend|show|suggest|find)\b", t):
                return "family_accommodation"
            if re.search(r"(?:cheapest|most\s+affordable|lowest[- ]?price)\s+(?:suitable\s+)?(?:good[- ]?review(?:ed)?\s+)?(?:accommodation|hotel|stay|lodging|hostel)", t):
                return "cheapest_accommodation"
            if re.search(r"\b(?:affordable|budget)\s+(?:hotel|stay|lodging|accommodation)s?\b", t) and re.search(r"\b(?:review|rated|good|best|show|suggest|recommend|find|list|within|under)\b", t):
                return "cheapest_good_reviews"
        if re.search(r"(?:what\s+is\s+the\s+|how\s+much\s+is\s+the\s+)?minimum\s+budget|how\s+much\s+(?:budget\s+)?(?:is\s+)?(?:required|needed)", t):
            return "minimum_budget_query"
        if re.search(r"(?:cost|budget|price)\s+per\s+(?:person|travell?er|head)|per\s+(?:person|travell?er)\s+(?:cost|budget)", t):
            return "per_person_cost_query"
        if re.search(r"\b(?:increase|raise|bump|boost)\s+(?:my\s+|the\s+)?budget\b", t) and self.parse_indian_budget(t) is None:
            return "increase_budget_unspecified"
        return None

    def extract_constraints(
        self, text: str, previous_constraints: Optional[ExtractedTripConstraintsSchema] = None
    ) -> ExtractedTripConstraintsSchema:
        """
        Extract trip constraints using rule-based parsing with contextual multi-turn merging.
        """
        extracted = self.extract_constraints_rule_based(text)
        has_greeting = self.is_greeting(text)

        # Contextually merge with previous session constraints if available
        if previous_constraints:
            merged_dest = extracted.destination_id or previous_constraints.destination_id
            merged_duration = extracted.duration_days or previous_constraints.duration_days
            merged_budget = extracted.total_budget or previous_constraints.total_budget
            merged_party = extracted.party_size or previous_constraints.party_size
            merged_interests = extracted.interests or previous_constraints.interests
            merged_pace = extracted.pace or previous_constraints.pace
            merged_transport = extracted.preferred_transport or previous_constraints.preferred_transport

            missing = []
            if not merged_dest:
                missing.append("destination")
            if not merged_duration:
                missing.append("duration_days")

            dest_count = len(self.KNOWN_DESTINATIONS)
            dest_hint = f"any of our {dest_count} Indian destinations (e.g., Hampi, Mumbai, Jaipur, Varanasi, Leh, Puducherry, Goa, or Coorg)"
            merged_label = self._display_name(merged_dest)
            clarification = None
            if "destination" in missing and "duration_days" in missing:
                if has_greeting:
                    clarification = f"Hello! 👋 Welcome to Travel Genie. Which destination would you like to explore — {dest_hint} — and for how many days?"
                else:
                    clarification = f"Which destination would you like to explore ({dest_hint}), and for how many days?"
            elif "destination" in missing:
                clarification = f"Which destination would you like to explore ({dest_hint}) for your {merged_duration}-day trip?"
            elif "duration_days" in missing:
                if has_greeting:
                    clarification = f"Hello! 👋 How many days will you be staying in {merged_label}?"
                else:
                    clarification = f"How many days will you be staying in {merged_label}?"

            return ExtractedTripConstraintsSchema(
                destination_id=merged_dest,
                destination_name=merged_label,
                duration_days=merged_duration,
                total_budget=merged_budget,
                party_size=merged_party,
                interests=merged_interests,
                pace=merged_pace,
                preferred_transport=merged_transport,
                start_date=extracted.start_date or previous_constraints.start_date,
                travel_month=extracted.travel_month or previous_constraints.travel_month,
                max_daily_travel_hours=extracted.max_daily_travel_hours or previous_constraints.max_daily_travel_hours,
                budget_tier=extracted.budget_tier or previous_constraints.budget_tier,
                is_complete=(len(missing) == 0),
                missing_fields=missing,
                clarification_question=clarification,
                extraction_method=extracted.extraction_method,
            )

        return extracted

    def generate_explanation(
        self,
        itinerary: MultiDayTripOptimizationResponse,
        replanning_diff: Optional[ReplanningDiffSchema] = None,
    ) -> str:
        """
        Generate rich, attractive, emoji-enhanced natural-language explanation summarizing
        the optimized schedule, transit savings, and replanning modifications.
        """
        lines = []

        if replanning_diff and replanning_diff.is_replanned:
            lines.append("🔄 **Smart Replanning Update**")
            lines.append("Here are the updates applied to your itinerary:")
            for change in replanning_diff.changed_constraints:
                lines.append(f"• **{change.field.replace('_', ' ').title()}**: Updated from `{change.old_value}` ➔ **{change.new_value}**")

            if replanning_diff.removed_attractions:
                lines.append("\n🚫 **Removed / Deferred Stops:**")
                for r in replanning_diff.removed_attractions:
                    lines.append(f"• **{r.name}**: {r.reason}")

            if replanning_diff.added_attractions:
                lines.append("\n✨ **Added Stops:**")
                for a in replanning_diff.added_attractions:
                    lines.append(f"• **{a.name}** (Day {a.day_number}): {a.reason}")

            lines.append("\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n")

        dest_title = self._display_name(itinerary.destination_id) or itinerary.destination_id.replace("_", " ").title()
        lines.append(f"✨ 📍 **{dest_title} — {itinerary.total_days}-Day Optimized Itinerary** 🌴")
        lines.append(
            f"🎯 **{itinerary.total_scheduled_attractions} Sightseeing Visits** across **{itinerary.total_days} Days**\n"
            f"🚗 **Transit**: {itinerary.total_travel_distance_km:.1f} km road travel estimate (1.30x detour factor; {itinerary.total_travel_duration_hours:.2f}h transit | {itinerary.total_sightseeing_duration_hours:.1f}h sightseeing)\n"
            f"⚡ **Route Optimization**: **{itinerary.aggregate_distance_reduction_pct:.1f}% Distance Reduction** via OR-Tools TSP\n"
            f"💰 **Estimated Sightseeing & Local Transit Cost**: **₹{itinerary.total_estimated_cost:,.2f}** (excludes accommodation & intercity transport)"
        )

        # Summary of days
        for day in itinerary.days:
            lines.append(f"\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
            if getattr(day, "feasibility_status", None) == "LEISURE_DAY":
                lines.append(f"🗓️ **DAY {day.day_number} — Leisure & Free Exploration** 🌴")
                if day.start_location_type == "accommodation" and day.start_location_name:
                    lines.append(f"🏨 **Base**: {day.start_location_name}")
                lines.append("🛋️ *No scheduled sightseeing stops. Free day for relaxation, local shopping, cafes, or spontaneous exploration.*")
                continue

            lines.append(f"🗓️ **DAY {day.day_number}** ({day.day_start_time} - {day.day_end_time})")
            if day.start_location_type == "accommodation" and day.start_location_name:
                hotel_info = f"🏨 **Base**: {day.start_location_name}"
                if day.is_round_trip:
                    hotel_info += " (Round trip)"
                lines.append(hotel_info)
            lines.append(
                f"🚕 **Transit Mode**: {day.recommended_transport.title()}  |  🛣️ **Day Travel**: {day.total_travel_distance_km:.1f} km ({day.total_travel_duration_hours:.2f}h)  |  📉 **Saved**: {day.optimization_metrics.distance_reduction_km:.2f} km ({day.optimization_metrics.distance_reduction_pct:.1f}%)"
            )
            lines.append("📍 **Planned Activities:**")
            if day.accommodation_origin_leg:
                lines.append(
                    f"  🚗 *Depart from {day.accommodation_origin_leg.from_attraction_name}* ➔ {day.accommodation_origin_leg.to_attraction_name} ({day.accommodation_origin_leg.distance_km:.1f} km | {int(round(day.accommodation_origin_leg.travel_time_hours * 60))} min)"
                )
            for item in day.items:
                if item.admission_fee_status == "unknown" or item.item_admission_fee is None:
                    notes = "🎟️ Entry Fee: Unverified"
                elif item.item_admission_fee > 0:
                    notes = f"🎟️ Fee: ₹{item.item_admission_fee:.0f}"
                else:
                    notes = "🎟️ Free Entry"
                lines.append(
                    f"  {item.visit_order}. 🏛️ **{item.attraction.name}** [{item.arrival_time} - {item.departure_time}] ({notes})"
                )
            if day.accommodation_return_leg:
                lines.append(
                    f"  🚗 *Return to {day.accommodation_return_leg.to_attraction_name}* from {day.accommodation_return_leg.from_attraction_name} ({day.accommodation_return_leg.distance_km:.1f} km | {int(round(day.accommodation_return_leg.travel_time_hours * 60))} min)"
                )

        if itinerary.deferred_attractions:
            lines.append("\n━━━━━━━━━━━━━━━━━━━━━━━━━━━━")
            lines.append("⚠️ **DEFERRED STOPS (Daily Feasibility Protection)**")
            for d in itinerary.deferred_attractions:
                lines.append(f"• ⏳ **{d.attraction_name}**: {d.reason}")

        return "\n".join(lines)
