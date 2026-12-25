import React, { useState, useEffect, useRef } from 'react';
import { budgetService } from '../../services/budgetService';
import { BudgetEstimateResponse } from '../../types';
import {
  formatINR,
  formatINRNumber,
  parseBudgetInput,
  calculateNights,
  computeAdaptiveSliderMax,
  computeSliderStep,
  MIN_TRIP_BUDGET_INR,
  MAX_SAFE_BUDGET_INR,
} from '../../utils/currency';
import {
  Wallet,
  Users,
  Calendar,
  Moon,
  TrendingUp,
  AlertTriangle,
  CheckCircle2,
  Loader2,
  Info,
  SlidersHorizontal,
  RefreshCw,
} from 'lucide-react';

interface DynamicBudgetPlannerProps {
  destinationId: string;
  partySize: number;
  durationDays: number;
  budget: number;
  onBudgetChange: (value: number) => void;
  startDate?: string;
  travelMonth?: number;
  preferredTransport?: string;
  interests?: string[];
  selectedAccommodationId?: string;
  originCity?: string;
  intercityTripType?: 'one_way' | 'round_trip';
  onAdjustPreferences?: () => void;
  onEstimateUpdated?: (estimate: BudgetEstimateResponse | null) => void;
}

type QuickPreset = 'economical' | 'comfortable' | 'premium' | 'custom';

export const DynamicBudgetPlanner: React.FC<DynamicBudgetPlannerProps> = ({
  destinationId,
  partySize,
  durationDays,
  budget,
  onBudgetChange,
  startDate,
  travelMonth,
  preferredTransport = 'auto',
  interests = ['heritage'],
  selectedAccommodationId,
  originCity,
  intercityTripType = 'one_way',
  onAdjustPreferences,
  onEstimateUpdated,
}) => {
  const [estimate, setEstimate] = useState<BudgetEstimateResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [rawInput, setRawInput] = useState<string>(formatINRNumber(budget));
  const [isEditing, setIsEditing] = useState(false);
  const [inputError, setInputError] = useState<string | null>(null);
  const [activePreset, setActivePreset] = useState<QuickPreset>('custom');
  const [sliderMax, setSliderMax] = useState<number>(Math.max(100_000, budget * 1.25));
  const [dismissedWarning, setDismissedWarning] = useState(false);
  const [retryToken, setRetryToken] = useState(0);

  const abortRef = useRef<AbortController | null>(null);
  const latestReqIdRef = useRef<number>(0);

  const safeParty = Math.max(1, partySize || 1);
  const safeDays = Math.max(1, durationDays || 1);
  const nights = calculateNights(safeDays);

  // Sync display text when budget changes externally (e.g. preset button or accommodation suggestion)
  useEffect(() => {
    if (!isEditing) {
      setRawInput(formatINRNumber(budget));
      setInputError(null);
    }
    setSliderMax((prev) => computeAdaptiveSliderMax(prev, budget, estimate?.suggested_slider_maximum));
  }, [budget, isEditing, estimate?.suggested_slider_maximum]);

  // Reset dismissed warning when core constraints change
  useEffect(() => {
    setDismissedWarning(false);
  }, [destinationId, safeParty, safeDays, budget]);

  // Debounced dynamic budget estimation with AbortController + stale-response protection
  useEffect(() => {
    const timer = setTimeout(() => {
      if (abortRef.current) {
        abortRef.current.abort();
      }
      const controller = new AbortController();
      abortRef.current = controller;
      const reqId = ++latestReqIdRef.current;

      setLoading(true);
      setError(null);

      budgetService
        .estimateBudget(
          {
            destination_id: destinationId,
            party_size: safeParty,
            duration_days: safeDays,
            selected_total_budget: Number.isFinite(budget) && budget >= 0 ? budget : undefined,
            start_date: startDate,
            travel_month: travelMonth,
            preferred_transport: preferredTransport,
            interests: interests.length > 0 ? interests : ['heritage'],
            selected_accommodation_id: selectedAccommodationId,
            origin_city: originCity?.trim() || undefined,
            intercity_trip_type: intercityTripType,
            estimate_mode: 'pre_itinerary',
          },
          controller.signal
        )
        .then((res) => {
          if (reqId !== latestReqIdRef.current) return;
          setEstimate(res);
          setSliderMax((prev) => computeAdaptiveSliderMax(res.suggested_slider_maximum, budget, Math.max(prev, res.suggested_slider_maximum)));
          if (onEstimateUpdated) onEstimateUpdated(res);
          setLoading(false);
        })
        .catch((err: any) => {
          if (err?.name === 'CanceledError' || err?.name === 'AbortError' || reqId !== latestReqIdRef.current) {
            return;
          }
          setError('Unable to calculate dynamic budget estimates right now.');
          if (onEstimateUpdated) onEstimateUpdated(null);
          setLoading(false);
        });
    }, 280);

    return () => {
      clearTimeout(timer);
    };
  }, [
    destinationId,
    safeParty,
    safeDays,
    budget,
    startDate,
    travelMonth,
    preferredTransport,
    JSON.stringify(interests),
    selectedAccommodationId,
    originCity,
    intercityTripType,
    retryToken,
  ]);

  useEffect(() => {
    return () => {
      if (abortRef.current) {
        abortRef.current.abort();
      }
    };
  }, []);

  const sliderMin = 2000;
  const effectiveSliderMax = Math.max(sliderMax, budget, 25000);
  const sliderStep = computeSliderStep(effectiveSliderMax);

  const handleManualInputChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = e.target.value;
    setRawInput(val);
    setActivePreset('custom');

    const parsed = parseBudgetInput(val);
    if (val.trim() === '') {
      setInputError('Enter a valid total group budget in INR (e.g. 60,000 or 1.5 lakh).');
      return;
    }
    if (parsed === null) {
      setInputError(`Enter a finite amount up to ${formatINR(MAX_SAFE_BUDGET_INR)} (supports commas, k, lakh, crore).`);
      return;
    }
    if (parsed < MIN_TRIP_BUDGET_INR) {
      setInputError(`Minimum supported trip budget is ${formatINR(MIN_TRIP_BUDGET_INR)}.`);
      return;
    }
    setInputError(null);
    onBudgetChange(parsed);
    if (parsed > sliderMax) {
      setSliderMax(computeAdaptiveSliderMax(sliderMax, parsed, estimate?.suggested_slider_maximum));
    }
  };

  const handleManualBlur = () => {
    setIsEditing(false);
    const parsed = parseBudgetInput(rawInput);
    if (parsed !== null && parsed >= MIN_TRIP_BUDGET_INR) {
      onBudgetChange(parsed);
      setRawInput(formatINRNumber(parsed));
      setInputError(null);
    } else {
      setRawInput(formatINRNumber(budget));
      setInputError(null);
    }
  };

  const handlePresetClick = (preset: QuickPreset) => {
    setActivePreset(preset);
    if (preset === 'custom') return;
    const tierVal =
      preset === 'economical'
        ? estimate?.minimum_estimated_budget
        : preset === 'comfortable'
        ? estimate?.recommended_budget
        : estimate?.premium_estimated_budget;
    if (tierVal !== null && tierVal !== undefined && Number.isFinite(tierVal)) {
      const rounded = Math.max(MIN_TRIP_BUDGET_INR, Math.round(tierVal));
      onBudgetChange(rounded);
      setRawInput(formatINRNumber(rounded));
      setInputError(null);
      setSliderMax((prev) => computeAdaptiveSliderMax(prev, rounded, estimate?.suggested_slider_maximum));
    }
  };

  const suitability = estimate?.budget_suitability || 'Loading...';
  const suitabilityClass =
    suitability === 'Below Estimated Minimum'
      ? 'bg-amber-100 dark:bg-amber-950/70 text-amber-900 dark:text-amber-300 border-amber-300 dark:border-amber-800'
      : suitability === 'Economical'
      ? 'bg-sky-100 dark:bg-sky-950/70 text-sky-900 dark:text-sky-300 border-sky-300 dark:border-sky-800'
      : suitability === 'Comfortable'
      ? 'bg-emerald-100 dark:bg-emerald-950/70 text-emerald-900 dark:text-emerald-300 border-emerald-300 dark:border-emerald-800'
      : suitability === 'Premium'
      ? 'bg-purple-100 dark:bg-purple-950/70 text-purple-900 dark:text-purple-300 border-purple-300 dark:border-purple-800'
      : 'bg-slate-100 dark:bg-neutral-800 text-slate-700 dark:text-neutral-300 border-slate-300 dark:border-neutral-700';

  const perPerson = Math.round(budget / safeParty);
  const perPersonPerDay = Math.round(budget / (safeParty * safeDays));

  return (
    <div className="sm:col-span-2 p-5 sm:p-6 rounded-3xl bg-slate-50/80 dark:bg-neutral-900/70 border border-slate-200 dark:border-neutral-800 space-y-5 shadow-xs">
      {/* Header Row */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2 text-emerald-700 dark:text-emerald-400 text-[11px] font-extrabold uppercase tracking-wider">
            <Wallet className="w-4 h-4" />
            <span>Dynamic Group Budget Planner</span>
            {loading && <Loader2 className="w-3.5 h-3.5 animate-spin text-emerald-600" />}
          </div>
          <p className="text-xs text-slate-500 dark:text-neutral-400 mt-0.5">
            Enter your <strong>total group budget</strong> (never multiplied by travellers). Estimates scale automatically with group size, duration, and destination benchmarks.
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <span className={`px-3 py-1 rounded-full text-[11px] font-extrabold border ${suitabilityClass}`}>
            {suitability}
          </span>
          {estimate?.estimate_completeness === 'partial' && (
            <span
              className="px-2.5 py-1 rounded-full text-[10px] font-bold bg-slate-200/80 dark:bg-neutral-800 text-slate-700 dark:text-neutral-300 border border-slate-300 dark:border-neutral-700"
              title={`Missing or unverified: ${estimate.missing_cost_components.join(', ')}`}
            >
              Partial Estimate
            </span>
          )}
        </div>
      </div>

      {/* Prominent Editable Budget Input + Quick Presets */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-end">
        <div className="lg:col-span-5 space-y-1.5">
          <label
            htmlFor="total-group-budget-input"
            className="block text-[11px] font-bold text-slate-700 dark:text-neutral-300 uppercase tracking-wider"
          >
            Total Trip Budget (INR — Entire Group)
          </label>
          <div className="relative flex items-center">
            <span className="absolute left-3.5 text-base font-black text-emerald-700 dark:text-emerald-400 select-none">
              ₹
            </span>
            <input
              id="total-group-budget-input"
              type="text"
              inputMode="decimal"
              value={rawInput}
              onFocus={() => {
                setIsEditing(true);
                setRawInput(String(budget));
              }}
              onChange={handleManualInputChange}
              onBlur={handleManualBlur}
              placeholder="e.g. 150000 or 1.5 lakh"
              aria-label="Total group trip budget in INR"
              className={`w-full pl-8 pr-4 py-3 rounded-2xl bg-white dark:bg-black border-2 text-lg font-black font-mono text-slate-900 dark:text-white focus:outline-none transition-all ${
                inputError
                  ? 'border-rose-400 focus:ring-2 focus:ring-rose-500/30'
                  : 'border-slate-200 dark:border-neutral-700 focus:border-emerald-500 focus:ring-2 focus:ring-emerald-500/20'
              }`}
            />
          </div>
          {inputError ? (
            <p className="text-[11px] font-semibold text-rose-600 dark:text-rose-400">{inputError}</p>
          ) : (
            <p className="text-[10px] text-slate-500 dark:text-neutral-400 font-medium">
              Formatted: <strong>{formatINR(budget)}</strong> &bull; Supports manual amounts like 1.5L, 2 lakh, 1 crore
            </p>
          )}
        </div>

        {/* 4 Quick Selection Buttons */}
        <div className="lg:col-span-7 space-y-1.5">
          <span className="block text-[11px] font-bold text-slate-700 dark:text-neutral-300 uppercase tracking-wider">
            Quick Budget Preset
          </span>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
            {(
              [
                { key: 'economical', label: 'Economical', val: estimate?.minimum_estimated_budget },
                { key: 'comfortable', label: 'Comfortable', val: estimate?.recommended_budget },
                { key: 'premium', label: 'Premium', val: estimate?.premium_estimated_budget },
                { key: 'custom', label: 'Custom', val: budget },
              ] as { key: QuickPreset; label: string; val?: number | null }[]
            ).map((opt) => {
              const disabled = opt.key !== 'custom' && (opt.val === null || opt.val === undefined);
              const isSelected = activePreset === opt.key;
              return (
                <button
                  key={opt.key}
                  type="button"
                  disabled={disabled}
                  onClick={() => handlePresetClick(opt.key)}
                  className={`liquid-btn px-3 py-2.5 rounded-xl border text-left transition-all cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed ${
                    isSelected
                      ? 'bg-emerald-600 dark:bg-emerald-500 text-white dark:text-black border-emerald-600 dark:border-emerald-400 shadow-sm'
                      : 'bg-white dark:bg-neutral-950 text-slate-700 dark:text-neutral-200 border-slate-200 dark:border-neutral-800 hover:border-emerald-400'
                  }`}
                >
                  <div className="text-[11px] font-extrabold leading-tight">{opt.label}</div>
                  <div
                    className={`text-[10px] font-mono font-bold mt-0.5 truncate ${
                      isSelected ? 'text-emerald-50 dark:text-black/80' : 'text-slate-500 dark:text-neutral-400'
                    }`}
                  >
                    {opt.val !== null && opt.val !== undefined ? formatINR(opt.val) : 'N/A'}
                  </div>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Dynamic Adaptive Slider */}
      <div className="space-y-1.5 pt-1">
        <div className="flex items-center justify-between text-[11px] font-bold text-slate-500 dark:text-neutral-400">
          <span>{formatINR(sliderMin)}</span>
          <span className="text-emerald-700 dark:text-emerald-400 flex items-center gap-1">
            <SlidersHorizontal className="w-3 h-3" />
            <span>Dynamic Range (auto-expands for larger budgets &amp; groups)</span>
          </span>
          <span>{formatINR(effectiveSliderMax)}</span>
        </div>
        <input
          type="range"
          min={sliderMin}
          max={effectiveSliderMax}
          step={sliderStep}
          value={Math.min(Math.max(budget, sliderMin), effectiveSliderMax)}
          onChange={(e) => {
            const val = parseInt(e.target.value, 10);
            setActivePreset('custom');
            setIsEditing(false);
            setInputError(null);
            onBudgetChange(val);
            setRawInput(formatINRNumber(val));
          }}
          aria-label="Dynamic total group budget slider"
          className="w-full accent-emerald-600 dark:accent-emerald-400 cursor-pointer h-2.5 bg-slate-200 dark:bg-neutral-800 rounded-lg"
        />
      </div>

      {/* 3 Smart Estimated Budget Cards */}
      {error ? (
        <div className="p-3.5 rounded-2xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 flex flex-wrap items-center justify-between gap-2 text-xs text-rose-700 dark:text-rose-300">
          <div className="flex items-center gap-2 font-semibold">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => setRetryToken((t) => t + 1)}
            className="px-3 py-1 bg-rose-600 hover:bg-rose-700 text-white rounded-lg font-bold flex items-center gap-1 cursor-pointer"
          >
            <RefreshCw className="w-3 h-3" />
            <span>Retry</span>
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {(
            [
              {
                key: 'economical',
                title: 'Minimum Estimated',
                tier: estimate?.tiers?.economical,
                accent: 'border-sky-200 dark:border-sky-900/70 bg-sky-50/50 dark:bg-sky-950/25',
                text: 'text-sky-900 dark:text-sky-300',
              },
              {
                key: 'comfortable',
                title: 'Recommended Budget',
                tier: estimate?.tiers?.comfortable,
                accent: 'border-emerald-300 dark:border-emerald-800/80 bg-emerald-50/60 dark:bg-emerald-950/30 ring-1 ring-emerald-500/20',
                text: 'text-emerald-900 dark:text-emerald-300',
              },
              {
                key: 'premium',
                title: 'Premium Budget',
                tier: estimate?.tiers?.premium,
                accent: 'border-purple-200 dark:border-purple-900/70 bg-purple-50/50 dark:bg-purple-950/25',
                text: 'text-purple-900 dark:text-purple-300',
              },
            ] as const
          ).map((card) => {
            const val = card.tier?.total_estimated_budget;
            return (
              <div
                key={card.key}
                className={`p-4 rounded-2xl border space-y-2 transition-all ${card.accent}`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className={`text-[11px] font-extrabold uppercase tracking-wider ${card.text}`}>
                    {card.title}
                  </span>
                  {card.tier?.is_partial && (
                    <span className="text-[9px] font-bold px-1.5 py-0.5 rounded bg-white/80 dark:bg-neutral-900 text-slate-600 dark:text-neutral-400 border border-slate-200 dark:border-neutral-700">
                      Partial
                    </span>
                  )}
                </div>
                <div className="text-lg font-black font-mono text-slate-900 dark:text-white">
                  {val !== null && val !== undefined ? formatINR(val) : 'Unavailable'}
                </div>
                <div className="text-[11px] text-slate-600 dark:text-neutral-400 space-y-0.5">
                  {card.tier?.per_person_total !== null && card.tier?.per_person_total !== undefined && (
                    <div className="font-semibold">
                      ~{formatINR(card.tier.per_person_total)}/person ({formatINR(card.tier.per_person_per_day)}/day)
                    </div>
                  )}
                  {card.tier?.accommodation_name && nights > 0 && (
                    <div className="truncate text-[10px]" title={card.tier.accommodation_name}>
                      Stay: {card.tier.accommodation_name} ({card.tier.units_needed} {card.tier.pricing_unit}
                      {(card.tier.units_needed || 0) > 1 ? 's' : ''})
                    </div>
                  )}
                  {card.tier && (
                    <div className="text-[10px]">
                      Local: {card.tier.local_transport_mode} ({card.tier.local_vehicles_needed}{' '}
                      {card.tier.local_transport_mode === 'public' ? 'tix' : 'veh'})
                      {card.tier.intercity_mode ? ` • Intercity: ${card.tier.intercity_mode}` : ''}
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Personal Budget Stats Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 text-xs">
        <div className="p-2.5 rounded-xl bg-white dark:bg-neutral-950 border border-slate-200 dark:border-neutral-800">
          <span className="text-[10px] font-bold text-slate-400 dark:text-neutral-500 uppercase flex items-center gap-1">
            <Users className="w-3 h-3" /> Travellers
          </span>
          <div className="font-black text-slate-900 dark:text-white mt-0.5">{safeParty}</div>
        </div>
        <div className="p-2.5 rounded-xl bg-white dark:bg-neutral-950 border border-slate-200 dark:border-neutral-800">
          <span className="text-[10px] font-bold text-slate-400 dark:text-neutral-500 uppercase flex items-center gap-1">
            <Calendar className="w-3 h-3" /> Trip Days
          </span>
          <div className="font-black text-slate-900 dark:text-white mt-0.5">{safeDays}</div>
        </div>
        <div className="p-2.5 rounded-xl bg-white dark:bg-neutral-950 border border-slate-200 dark:border-neutral-800">
          <span className="text-[10px] font-bold text-slate-400 dark:text-neutral-500 uppercase flex items-center gap-1">
            <Moon className="w-3 h-3" /> Nights
          </span>
          <div className="font-black text-slate-900 dark:text-white mt-0.5">
            {nights} {nights === 0 ? '(Day trip)' : ''}
          </div>
        </div>
        <div className="p-2.5 rounded-xl bg-white dark:bg-neutral-950 border border-slate-200 dark:border-neutral-800">
          <span className="text-[10px] font-bold text-slate-400 dark:text-neutral-500 uppercase flex items-center gap-1">
            <TrendingUp className="w-3 h-3" /> / Person
          </span>
          <div className="font-black font-mono text-emerald-700 dark:text-emerald-400 mt-0.5">
            {formatINR(perPerson)}
          </div>
        </div>
        <div className="p-2.5 rounded-xl bg-white dark:bg-neutral-950 border border-slate-200 dark:border-neutral-800 col-span-2 sm:col-span-1">
          <span className="text-[10px] font-bold text-slate-400 dark:text-neutral-500 uppercase flex items-center gap-1">
            <TrendingUp className="w-3 h-3" /> / Person / Day
          </span>
          <div className="font-black font-mono text-emerald-700 dark:text-emerald-400 mt-0.5">
            {formatINR(perPersonPerDay)}
          </div>
        </div>
      </div>

      {/* Smart Budget Warning + 4 Actionable Buttons */}
      {estimate?.warning_message &&
        estimate.budget_suitability === 'Below Estimated Minimum' &&
        !dismissedWarning && (
          <div className="p-4 rounded-2xl bg-amber-50 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-800/80 space-y-3 text-xs">
            <div className="flex items-start gap-2.5 text-amber-950 dark:text-amber-200">
              <AlertTriangle className="w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
              <div className="space-y-1">
                <div className="font-extrabold">Budget Below Estimated Minimum</div>
                <p className="leading-relaxed font-medium">{estimate.warning_message}</p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2 pl-7">
              {estimate.minimum_estimated_budget !== null && estimate.minimum_estimated_budget !== undefined && (
                <button
                  type="button"
                  onClick={() => handlePresetClick('economical')}
                  className="liquid-btn px-3 py-1.5 rounded-xl bg-amber-600 hover:bg-amber-700 text-white font-extrabold text-[11px] cursor-pointer"
                >
                  Use Estimated Minimum ({formatINR(estimate.minimum_estimated_budget)})
                </button>
              )}
              {estimate.recommended_budget !== null && estimate.recommended_budget !== undefined && (
                <button
                  type="button"
                  onClick={() => handlePresetClick('comfortable')}
                  className="liquid-btn px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white font-extrabold text-[11px] cursor-pointer"
                >
                  Use Recommended Budget ({formatINR(estimate.recommended_budget)})
                </button>
              )}
              {onAdjustPreferences && (
                <button
                  type="button"
                  onClick={onAdjustPreferences}
                  className="liquid-btn px-3 py-1.5 rounded-xl bg-white dark:bg-neutral-900 border border-slate-300 dark:border-neutral-700 text-slate-700 dark:text-neutral-200 font-bold text-[11px] cursor-pointer"
                >
                  Adjust Preferences
                </button>
              )}
              <button
                type="button"
                onClick={() => setDismissedWarning(true)}
                className="liquid-btn px-3 py-1.5 rounded-xl bg-transparent hover:bg-amber-100 dark:hover:bg-amber-900/40 text-amber-800 dark:text-amber-300 font-bold text-[11px] cursor-pointer underline"
              >
                Continue With Current Budget
              </button>
            </div>
          </div>
        )}

      {/* Honest Provenance & Partial-Estimate Footnote */}
      {estimate && (
        <div className="flex flex-wrap items-start gap-2 text-[11px] text-slate-500 dark:text-neutral-400 pt-2 border-t border-slate-200/70 dark:border-neutral-800">
          <Info className="w-3.5 h-3.5 text-slate-400 shrink-0 mt-0.5" />
          <div className="space-y-0.5">
            <p>
              <strong>Estimate scope:</strong>{' '}
              {estimate.missing_cost_components.length > 0
                ? `Partial estimate — excludes or has unverified: ${estimate.missing_cost_components.map((c) => c.replace(/_/g, ' ')).join(', ')}.`
                : 'Includes lodging, local transit, intercity transit, known attraction fees, and Tier 2 benchmark meals/incidentals.'}{' '}
              Meals &amp; incidentals are configurable benchmark assumptions, not vendor quotes.
            </p>
          </div>
        </div>
      )}
    </div>
  );
};
