/**
 * Indian Currency Formatting, Safe Monetary Parsing, and Stay-Duration Utilities.
 * Single source of truth across planner, accommodation picker, and itinerary breakdown.
 */

export const MAX_SAFE_BUDGET_INR = 100_000_000_000; // ₹10,000 crore IEEE-754 safe limit
export const MIN_TRIP_BUDGET_INR = 500;

/**
 * Format a numeric value using Indian numbering (e.g. 150000 -> "1,50,000", 10000000 -> "1,00,00,000").
 */
export function formatINRNumber(amount: number | null | undefined, maximumFractionDigits = 0): string {
  if (amount === null || amount === undefined || !Number.isFinite(amount)) {
    return '0';
  }
  return new Intl.NumberFormat('en-IN', {
    minimumFractionDigits: 0,
    maximumFractionDigits,
  }).format(amount);
}

/**
 * Format monetary amount with INR symbol using Indian grouping (e.g. "₹1,50,000").
 */
export function formatINR(amount: number | null | undefined, maximumFractionDigits = 0): string {
  if (amount === null || amount === undefined || !Number.isFinite(amount)) {
    return 'Unavailable';
  }
  const neg = amount < 0;
  const formatted = formatINRNumber(Math.abs(amount), maximumFractionDigits);
  return neg ? `-₹${formatted}` : `₹${formatted}`;
}

/**
 * Parse a user-entered budget string safely (supports commas, ₹ symbol, k/L/lakh/crore shorthand).
 * Returns null if invalid, negative, NaN, Infinity, or out of safe storage precision.
 */
export function parseBudgetInput(raw: string): number | null {
  const cleaned = (raw || '').replace(/₹|rs\.?|inr/gi, '').replace(/,/g, '').trim().toLowerCase();
  if (!cleaned) return null;

  const crMatch = cleaned.match(/^(\d+(?:\.\d+)?)\s*(?:crores?|cr)$/);
  if (crMatch) {
    const val = parseFloat(crMatch[1]) * 10_000_000;
    return Number.isFinite(val) && val >= 0 && val <= MAX_SAFE_BUDGET_INR ? Math.round(val * 100) / 100 : null;
  }

  const lMatch = cleaned.match(/^(\d+(?:\.\d+)?)\s*(?:lakhs?|lacs?|l)$/);
  if (lMatch) {
    const val = parseFloat(lMatch[1]) * 100_000;
    return Number.isFinite(val) && val >= 0 && val <= MAX_SAFE_BUDGET_INR ? Math.round(val * 100) / 100 : null;
  }

  const kMatch = cleaned.match(/^(\d+(?:\.\d+)?)\s*k$/);
  if (kMatch) {
    const val = parseFloat(kMatch[1]) * 1_000;
    return Number.isFinite(val) && val >= 0 && val <= MAX_SAFE_BUDGET_INR ? Math.round(val * 100) / 100 : null;
  }

  if (!/^\d+(?:\.\d{1,2})?$/.test(cleaned)) {
    return null;
  }
  const num = Number(cleaned);
  if (!Number.isFinite(num) || num < 0 || num > MAX_SAFE_BUDGET_INR) {
    return null;
  }
  return Math.round(num * 100) / 100;
}

/**
 * Canonical nights rule: max(duration_days - 1, 0).
 * 1 day = 0 nights, 2 days = 1 night, 3 days = 2 nights, 5 days = 4 nights.
 */
export function calculateNights(durationDays: number): number {
  return Math.max(0, Math.floor(durationDays) - 1);
}

/**
 * UTC-safe ISO date addition: returns startDate + nights days in YYYY-MM-DD format.
 */
export function addDaysUTC(isoDate: string, days: number): string {
  try {
    const parts = isoDate.split('-').map(Number);
    if (parts.length !== 3 || parts.some(isNaN)) {
      return isoDate;
    }
    const d = new Date(Date.UTC(parts[0], parts[1] - 1, parts[2]));
    d.setUTCDate(d.getUTCDate() + Math.max(0, Math.floor(days)));
    return d.toISOString().split('T')[0];
  } catch {
    return isoDate;
  }
}

/**
 * Compute adaptive dynamic slider maximum rounded cleanly upward.
 */
export function computeAdaptiveSliderMax(
  currentMax: number,
  selectedBudget: number,
  suggestedMax?: number | null
): number {
  const baseMax = Math.max(suggestedMax || 100_000, currentMax || 100_000, 25_000);
  if (selectedBudget >= baseMax * 0.95) {
    const expanded = selectedBudget * 1.25;
    if (expanded <= 200_000) return Math.ceil(expanded / 25_000) * 25_000;
    if (expanded <= 1_000_000) return Math.ceil(expanded / 50_000) * 50_000;
    if (expanded <= 5_000_000) return Math.ceil(expanded / 250_000) * 250_000;
    if (expanded <= 20_000_000) return Math.ceil(expanded / 1_000_000) * 1_000_000;
    return Math.ceil(expanded / 5_000_000) * 5_000_000;
  }
  return baseMax;
}

export function computeSliderStep(maxVal: number): number {
  if (maxVal <= 50_000) return 500;
  if (maxVal <= 200_000) return 1_000;
  if (maxVal <= 1_000_000) return 5_000;
  if (maxVal <= 5_000_000) return 25_000;
  if (maxVal <= 25_000_000) return 100_000;
  return 500_000;
}
