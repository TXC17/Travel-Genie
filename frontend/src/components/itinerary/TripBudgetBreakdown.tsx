import React, { useState, useEffect } from 'react';
import { budgetService } from '../../services/budgetService';
import {
  BudgetEstimateResponse,
  MultiDayTripOptimizationResponse,
  AccommodationRecommendationItem,
} from '../../types';
import { formatINR } from '../../utils/currency';
import {
  Wallet,
  CheckCircle2,
  AlertTriangle,
  Info,
  Loader2,
  ShieldCheck,
  HelpCircle,
  ChevronDown,
  ChevronUp,
} from 'lucide-react';

interface TripBudgetBreakdownProps {
  itinerary: MultiDayTripOptimizationResponse;
  tripBudget?: number;
  partySize?: number;
  durationDays?: number;
  startDate?: string;
  selectedAccommodation?: AccommodationRecommendationItem | null;
  originCity?: string;
  selectedIntercityMode?: string;
  intercityTripType?: 'one_way' | 'round_trip';
}

const STATUS_BADGE_MAP: Record<string, { label: string; cls: string }> = {
  verified: {
    label: 'Verified',
    cls: 'bg-emerald-100 dark:bg-emerald-950/70 text-emerald-800 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800',
  },
  estimated: {
    label: 'Benchmark Est.',
    cls: 'bg-amber-100 dark:bg-amber-950/70 text-amber-800 dark:text-amber-300 border-amber-200 dark:border-amber-800',
  },
  computed: {
    label: 'Computed Est.',
    cls: 'bg-sky-100 dark:bg-sky-950/70 text-sky-800 dark:text-sky-300 border-sky-200 dark:border-sky-800',
  },
  unknown: {
    label: 'Unknown',
    cls: 'bg-slate-200 dark:bg-neutral-800 text-slate-700 dark:text-neutral-300 border-slate-300 dark:border-neutral-700',
  },
  unselected: {
    label: 'Not Selected',
    cls: 'bg-slate-100 dark:bg-neutral-900 text-slate-600 dark:text-neutral-400 border-slate-200 dark:border-neutral-700',
  },
  not_applicable: {
    label: 'Day Trip (0 Nights)',
    cls: 'bg-slate-100 dark:bg-neutral-900 text-slate-600 dark:text-neutral-400 border-slate-200 dark:border-neutral-700',
  },
};

const SEGMENT_COLORS: Record<string, string> = {
  accommodation: 'bg-emerald-500',
  local_transport: 'bg-sky-500',
  attraction_admissions: 'bg-amber-500',
  intercity_transport: 'bg-indigo-500',
  meals: 'bg-teal-500',
  incidentals: 'bg-slate-400',
};

export const TripBudgetBreakdown: React.FC<TripBudgetBreakdownProps> = ({
  itinerary,
  tripBudget,
  partySize = 1,
  durationDays,
  startDate,
  selectedAccommodation,
  originCity,
  selectedIntercityMode,
  intercityTripType = 'one_way',
}) => {
  const [estimate, setEstimate] = useState<BudgetEstimateResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showAssumptions, setShowAssumptions] = useState(false);

  const safeParty = Math.max(1, partySize || 1);
  const safeDays = Math.max(1, durationDays || itinerary.total_days || 1);

  // Extract exact post-itinerary admissions & transit directly to guarantee ZERO double-counting
  const exactAdmissionCost = itinerary.days.reduce(
    (sum, d) => sum + (Number(d.day_estimated_admission_cost) || 0),
    0
  );
  const exactLocalTransitCost = itinerary.days.reduce(
    (sum, d) => sum + (Number(d.day_estimated_transit_cost) || 0),
    0
  );
  const unknownFeeCount = itinerary.days.reduce(
    (sum, d) =>
      sum +
      (d.items || []).filter(
        (it) =>
          it.admission_fee_status === 'unknown' ||
          it.item_admission_fee === null ||
          it.item_admission_fee === undefined
      ).length,
    0
  );
  const preferredTransport =
    itinerary.days.find((d) => d.feasibility_status !== 'LEISURE_DAY')?.recommended_transport || 'auto';

  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError(null);

    budgetService
      .estimateBudget(
        {
          destination_id: itinerary.destination_id,
          party_size: safeParty,
          duration_days: safeDays,
          selected_total_budget: tripBudget,
          start_date: startDate,
          selected_accommodation_id: selectedAccommodation?.accommodation?.id,
          preferred_transport: preferredTransport,
          origin_city: originCity?.trim() || undefined,
          selected_intercity_mode: selectedIntercityMode,
          intercity_trip_type: intercityTripType,
          estimate_mode: 'post_itinerary',
          itinerary_admission_cost: exactAdmissionCost,
          itinerary_local_transit_cost: exactLocalTransitCost,
          itinerary_total_distance_km: itinerary.total_travel_distance_km,
          itinerary_unknown_fee_count: unknownFeeCount,
        },
        controller.signal
      )
      .then((res) => {
        setEstimate(res);
        setLoading(false);
      })
      .catch((err: any) => {
        if (err?.name === 'CanceledError' || err?.name === 'AbortError') return;
        setError('Unable to load complete trip budget breakdown.');
        setLoading(false);
      });

    return () => controller.abort();
  }, [
    itinerary.destination_id,
    itinerary.total_travel_distance_km,
    exactAdmissionCost,
    exactLocalTransitCost,
    unknownFeeCount,
    safeParty,
    safeDays,
    tripBudget,
    startDate,
    selectedAccommodation?.accommodation?.id,
    preferredTransport,
    originCity,
    selectedIntercityMode,
    intercityTripType,
  ]);

  if (loading && !estimate) {
    return (
      <div className="liquid-glass rounded-3xl p-6 border border-slate-200 dark:border-neutral-800 flex items-center gap-3 text-sm text-slate-500">
        <Loader2 className="w-5 h-5 animate-spin text-emerald-600" />
        <span>Computing complete group trip budget breakdown...</span>
      </div>
    );
  }

  if (error && !estimate) {
    return (
      <div className="liquid-glass rounded-3xl p-5 border border-rose-200 dark:border-rose-900 bg-rose-50/50 dark:bg-rose-950/30 text-xs text-rose-700 dark:text-rose-300 flex items-center gap-2">
        <AlertTriangle className="w-4 h-4 shrink-0" />
        <span>{error}</span>
      </div>
    );
  }

  if (!estimate) return null;

  const includedLines = estimate.line_items.filter((l) => l.included_in_total && (l.amount || 0) > 0);
  const barDenom = Math.max(estimate.estimated_total_expenditure || 0, tripBudget || 0, 1);

  return (
    <div className="liquid-glass rounded-3xl p-6 md:p-7 border border-slate-200 dark:border-neutral-800 shadow-sm space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 dark:border-neutral-800 pb-4">
        <div>
          <div className="flex items-center gap-2 text-emerald-700 dark:text-emerald-400 text-xs font-extrabold uppercase tracking-wider mb-1">
            <Wallet className="w-4 h-4" />
            <span>Complete Trip Budget Breakdown</span>
            {estimate.estimate_completeness === 'partial' && (
              <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-amber-100 dark:bg-amber-950/70 text-amber-900 dark:text-amber-300 border border-amber-200 dark:border-amber-800">
                Partial Estimate
              </span>
            )}
          </div>
          <h3 className="text-lg md:text-xl font-extrabold text-slate-900 dark:text-white">
            Group Financial Summary ({safeParty} Traveller{safeParty > 1 ? 's' : ''}, {safeDays} Day{safeDays > 1 ? 's' : ''}, {estimate.nights} Night{estimate.nights !== 1 ? 's' : ''})
          </h3>
          <p className="text-xs text-slate-500 dark:text-neutral-400 mt-0.5">
            Uses exact itinerary sightseeing &amp; local transit values directly — zero double-counting with the &ldquo;Sightseeing &amp; Local Transit Cost&rdquo; card above.
          </p>
        </div>

        <span
          className={`px-3 py-1 rounded-full text-xs font-extrabold border ${
            estimate.budget_suitability === 'Below Estimated Minimum'
              ? 'bg-amber-100 dark:bg-amber-950/70 text-amber-900 dark:text-amber-300 border-amber-300 dark:border-amber-800'
              : estimate.budget_suitability === 'Insufficient Data'
              ? 'bg-slate-200 dark:bg-neutral-800 text-slate-700 dark:text-neutral-300 border-slate-300 dark:border-neutral-700'
              : 'bg-emerald-100 dark:bg-emerald-950/70 text-emerald-900 dark:text-emerald-300 border-emerald-300 dark:border-emerald-800'
          }`}
        >
          {estimate.budget_suitability}
        </span>
      </div>

      {/* Top KPI Grid */}
      <div className="grid grid-cols-2 md:grid-cols-5 gap-3 text-xs">
        <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-neutral-900/70 border border-slate-200 dark:border-neutral-800">
          <span className="text-[10px] font-bold text-slate-400 uppercase block">Selected Group Budget</span>
          <span className="text-base font-black font-mono text-slate-900 dark:text-white mt-0.5 block">
            {tripBudget !== undefined ? formatINR(tripBudget) : 'Not set'}
          </span>
        </div>
        <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-neutral-900/70 border border-slate-200 dark:border-neutral-800">
          <span className="text-[10px] font-bold text-slate-400 uppercase block">
            Est. Accounted Total{estimate.estimate_completeness === 'partial' ? '*' : ''}
          </span>
          <span className="text-base font-black font-mono text-amber-700 dark:text-amber-300 mt-0.5 block">
            {formatINR(estimate.estimated_total_expenditure)}
          </span>
        </div>
        <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-neutral-900/70 border border-slate-200 dark:border-neutral-800">
          <span className="text-[10px] font-bold text-slate-400 uppercase block">
            {(estimate.remaining_budget ?? 0) >= 0 ? 'Remaining Balance' : 'Shortfall'}
          </span>
          <span
            className={`text-base font-black font-mono mt-0.5 block ${
              (estimate.remaining_budget ?? 0) >= 0
                ? 'text-emerald-700 dark:text-emerald-400'
                : 'text-rose-600 dark:text-rose-400'
            }`}
          >
            {estimate.remaining_budget !== null && estimate.remaining_budget !== undefined
              ? (estimate.remaining_budget >= 0
                  ? formatINR(estimate.remaining_budget)
                  : `-${formatINR(Math.abs(estimate.remaining_budget))}`)
              : 'N/A'}
          </span>
        </div>
        <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-neutral-900/70 border border-slate-200 dark:border-neutral-800">
          <span className="text-[10px] font-bold text-slate-400 uppercase block">Per Traveller</span>
          <span className="text-base font-black font-mono text-slate-900 dark:text-white mt-0.5 block">
            {formatINR(
              tripBudget !== undefined
                ? tripBudget / safeParty
                : (estimate.estimated_total_expenditure || 0) / safeParty
            )}
          </span>
        </div>
        <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-neutral-900/70 border border-slate-200 dark:border-neutral-800 col-span-2 md:col-span-1">
          <span className="text-[10px] font-bold text-slate-400 uppercase block">Per Traveller / Day</span>
          <span className="text-base font-black font-mono text-slate-900 dark:text-white mt-0.5 block">
            {formatINR(
              tripBudget !== undefined
                ? tripBudget / (safeParty * safeDays)
                : (estimate.estimated_total_expenditure || 0) / (safeParty * safeDays)
            )}
          </span>
        </div>
      </div>

      {/* Segmented Visual Bar (Pure Tailwind — Zero New Dependencies) */}
      {includedLines.length > 0 && (
        <div className="space-y-2">
          <div className="w-full h-4 bg-slate-200 dark:bg-neutral-800 rounded-full overflow-hidden flex">
            {includedLines.map((line) => {
              const pct = Math.max(1.5, ((line.amount || 0) / barDenom) * 100);
              return (
                <div
                  key={line.key}
                  style={{ width: `${Math.min(100, pct)}%` }}
                  className={`${SEGMENT_COLORS[line.key] || 'bg-emerald-500'} h-full transition-all border-r border-white/30 dark:border-black/40 last:border-r-0`}
                  title={`${line.label}: ${formatINR(line.amount)}`}
                />
              );
            })}
          </div>
          <div className="flex flex-wrap gap-x-4 gap-y-1 text-[10px] font-bold text-slate-600 dark:text-neutral-400">
            {includedLines.map((line) => (
              <span key={`leg-${line.key}`} className="inline-flex items-center gap-1.5">
                <span className={`w-2.5 h-2.5 rounded-full ${SEGMENT_COLORS[line.key] || 'bg-emerald-500'}`} />
                <span>{line.label}: {formatINR(line.amount)}</span>
              </span>
            ))}
          </div>
        </div>
      )}

      {/* Itemized Rows */}
      <div className="divide-y divide-slate-100 dark:divide-neutral-800 border border-slate-200/80 dark:border-neutral-800 rounded-2xl overflow-hidden bg-white dark:bg-neutral-950/60">
        {estimate.line_items.map((item) => {
          const badge = STATUS_BADGE_MAP[item.status] || STATUS_BADGE_MAP.estimated;
          return (
            <div key={item.key} className="p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs">
              <div className="space-y-0.5 min-w-0 flex-1">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="font-extrabold text-slate-900 dark:text-white">{item.label}</span>
                  <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold border ${badge.cls}`}>
                    {badge.label}
                  </span>
                </div>
                <p className="text-[11px] text-slate-500 dark:text-neutral-400">{item.details}</p>
                {item.formula && (
                  <p className="text-[10px] font-mono text-slate-400 dark:text-neutral-500">Formula: {item.formula}</p>
                )}
              </div>
              <div className="text-right shrink-0">
                <div className={`text-sm font-black font-mono ${item.included_in_total ? 'text-slate-900 dark:text-white' : 'text-slate-400 dark:text-neutral-500'}`}>
                  {item.amount !== null && item.amount !== undefined
                    ? formatINR(item.amount)
                    : 'Not Included'}
                </div>
                {!item.included_in_total && (
                  <span className="text-[10px] text-amber-600 dark:text-amber-400 font-semibold">
                    Excluded from total
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {/* Partial Estimate Disclosure */}
      {estimate.missing_cost_components.length > 0 && (
        <div className="p-3.5 rounded-2xl bg-amber-50/70 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-900/60 flex items-start gap-2.5 text-xs text-amber-900 dark:text-amber-200">
          <AlertTriangle className="w-4 h-4 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
          <div>
            <span className="font-extrabold">*Partial Estimate Notice: </span>
            <span>
              The total above does not yet include{' '}
              <strong>{estimate.missing_cost_components.map((c) => c.replace(/_/g, ' ')).join(', ')}</strong>.
              {estimate.missing_cost_components.includes('unselected_accommodation') && ' Select an accommodation below to include lodging.'}
              {(estimate.missing_cost_components.includes('unselected_intercity_transport') || estimate.missing_cost_components.includes('intercity_transport')) && ' Choose a departure city/mode to refine intercity transit.'}
              {estimate.missing_cost_components.includes('unverified_attraction_fees') && ' Confirm unverified attraction entry fees locally.'}
            </span>
          </div>
        </div>
      )}

      {/* Expandable Methodology & Assumptions */}
      <div className="pt-1">
        <button
          type="button"
          onClick={() => setShowAssumptions((s) => !s)}
          className="text-xs font-bold text-slate-500 dark:text-neutral-400 hover:text-emerald-700 dark:hover:text-emerald-400 flex items-center gap-1 cursor-pointer"
        >
          <Info className="w-3.5 h-3.5" />
          <span>{showAssumptions ? 'Hide Assumptions & Provenance' : 'View Assumptions & Provenance'}</span>
          {showAssumptions ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </button>
        {showAssumptions && (
          <ul className="mt-2.5 space-y-1 text-[11px] text-slate-600 dark:text-neutral-400 bg-slate-50 dark:bg-neutral-900/60 p-3.5 rounded-2xl border border-slate-200 dark:border-neutral-800">
            {estimate.assumptions.map((a, i) => (
              <li key={i} className="flex items-start gap-1.5">
                <CheckCircle2 className="w-3 h-3 text-emerald-500 shrink-0 mt-0.5" />
                <span>{a}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
};
