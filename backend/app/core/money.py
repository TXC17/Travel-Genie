"""
Monetary Validation, Precision Rounding, Duration, and Indian Currency Formatting Utilities.
Provides a single source of truth for safe group-budget arithmetic across Travel Genie.
"""

import math
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Optional

# IEEE-754 double-precision safe upper limit (INR 10,000 crore = 1e11).
# Eliminates arbitrary user-facing caps (like ₹60,000) while rejecting overflow/malformed floats.
MAX_SAFE_BUDGET_INR = 100_000_000_000.0
MIN_TRIP_BUDGET_INR = 500.0


def round_inr(value: float) -> float:
    """Round monetary amount deterministically to 2 decimal places using ROUND_HALF_UP."""
    if value is None or isinstance(value, bool):
        raise ValueError("Monetary amount must be a valid finite number.")
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError(f"Invalid monetary amount: {value!r}") from exc
    if not dec.is_finite():
        raise ValueError("Monetary amount must be finite (NaN/Infinity rejected).")
    return float(dec.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def validate_budget_amount(
    value: Optional[float],
    *,
    min_value: float = 0.0,
    max_value: float = MAX_SAFE_BUDGET_INR,
    allow_none: bool = True,
    field_name: str = "budget",
) -> Optional[float]:
    """
    Validate monetary input across Pydantic schemas and backend services.
    Rejects booleans, NaN, Infinity, negative numbers, malformed values,
    and values exceeding safe storage precision.
    """
    if value is None:
        if allow_none:
            return None
        raise ValueError(f"{field_name} is required.")
    if isinstance(value, bool):
        raise ValueError(f"{field_name} must be a numeric amount, not a boolean.")
    if isinstance(value, str):
        cleaned = value.replace(",", "").replace("₹", "").strip()
        if not cleaned:
            if allow_none:
                return None
            raise ValueError(f"{field_name} cannot be empty.")
        try:
            value = float(cleaned)
        except ValueError as exc:
            raise ValueError(f"{field_name} is not a valid numeric amount: {value!r}") from exc
    try:
        fval = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid numeric amount.") from exc
    if not math.isfinite(fval):
        raise ValueError(f"{field_name} must be a finite number (NaN/Infinity are not allowed).")
    if fval < min_value:
        raise ValueError(f"{field_name} must be at least ₹{format_inr_number(min_value)}.")
    if fval > max_value:
        raise ValueError(
            f"{field_name} exceeds maximum supported storage precision (₹{format_inr_number(max_value)})."
        )
    return round_inr(fval)


def calculate_nights(
    duration_days: int,
    check_in_date: Optional[str] = None,
    check_out_date: Optional[str] = None,
) -> int:
    """
    Calculate number of lodging nights:
    - Respects explicit check-in/check-out ISO dates when both are provided.
    - Otherwise uses canonical rule: max(duration_days - 1, 0).
    """
    if check_in_date and check_out_date:
        d_in = date.fromisoformat(str(check_in_date))
        d_out = date.fromisoformat(str(check_out_date))
        return max(0, (d_out - d_in).days)
    return max(int(duration_days) - 1, 0)


def calculate_checkout_date_for_nights(start_date_str: str, nights: int) -> str:
    """Return ISO check-out date string equal to start_date + max(nights, 0) days."""
    d_start = date.fromisoformat(str(start_date_str))
    return (d_start + timedelta(days=max(0, int(nights)))).isoformat()


def calculate_rooms_required(party_size: int, room_capacity: int) -> int:
    """Required rooms = ceil(party_size / max(room_capacity, 1))."""
    return max(1, math.ceil(max(1, int(party_size)) / max(1, int(room_capacity))))


def format_inr_number(amount: float) -> str:
    """
    Format number using Indian grouping (e.g. 60000 -> '60,000', 100000 -> '1,00,000',
    10000000 -> '1,00,00,000'). Strips '.00' for whole rupee values.
    """
    rounded = round_inr(amount)
    neg = rounded < 0
    abs_val = abs(rounded)
    int_part = int(abs_val)
    frac_part = round((abs_val - int_part) * 100)
    if frac_part >= 100:
        int_part += 1
        frac_part = 0

    s = str(int_part)
    if len(s) > 3:
        last3 = s[-3:]
        rest = s[:-3]
        groups = []
        while len(rest) > 2:
            groups.append(rest[-2:])
            rest = rest[:-2]
        if rest:
            groups.append(rest)
        formatted_int = ",".join(reversed(groups)) + "," + last3
    else:
        formatted_int = s

    sign = "-" if neg else ""
    if frac_part > 0:
        return f"{sign}{formatted_int}.{frac_part:02d}"
    return f"{sign}{formatted_int}"


def format_inr(amount: float) -> str:
    """Format monetary value with INR symbol and Indian grouping (e.g. ₹1,50,000)."""
    formatted = format_inr_number(amount)
    if formatted.startswith("-"):
        return f"-₹{formatted[1:]}"
    return f"₹{formatted}"


def nice_slider_step(max_val: float) -> int:
    """Choose a clean step size for an adaptive dynamic budget slider."""
    if max_val <= 50_000:
        return 500
    if max_val <= 200_000:
        return 1_000
    if max_val <= 1_000_000:
        return 5_000
    if max_val <= 5_000_000:
        return 25_000
    if max_val <= 25_000_000:
        return 100_000
    return 500_000


def round_up_nice_inr(amount: float) -> float:
    """Round slider maximum up to a clean Indian-friendly increment."""
    val = max(2000.0, float(amount))
    if val <= 50_000:
        unit = 5_000
    elif val <= 200_000:
        unit = 25_000
    elif val <= 1_000_000:
        unit = 50_000
    elif val <= 5_000_000:
        unit = 250_000
    elif val <= 20_000_000:
        unit = 1_000_000
    else:
        unit = 5_000_000
    return float(math.ceil(val / unit) * unit)
