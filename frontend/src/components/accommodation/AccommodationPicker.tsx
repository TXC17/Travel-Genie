import React, { useState, useEffect } from 'react';
import { accommodationService } from '../../services/accommodationService';
import {
  AccommodationRecommendationResponse,
  AccommodationRecommendationItem,
} from '../../types';
import { AccommodationCard } from './AccommodationCard';
import { addDaysUTC, calculateNights, formatINR } from '../../utils/currency';
import {
  Hotel,
  Sparkles,
  ShieldCheck,
  DollarSign,
  Users,
  Calendar,
  Loader2,
  AlertCircle,
  Filter,
  CheckCircle2,
  X,
  MapPin,
  RefreshCw,
} from 'lucide-react';

interface AccommodationPickerProps {
  destinationId: string;
  partySize?: number;
  totalBudget?: number;
  startDate?: string;
  durationDays?: number;
  intercityTransportCost?: number;
  itinerary?: any;
  selectedAccommodation?: AccommodationRecommendationItem | null;
  previewAccommodation?: AccommodationRecommendationItem | null;
  onSelectAccommodation: (item: AccommodationRecommendationItem | null) => void;
  onViewOnMap?: (item: AccommodationRecommendationItem) => void;
  onCandidatesChange?: (items: AccommodationRecommendationItem[]) => void;
  onAdjustBudget?: (suggestedBudget: number) => void;
}

export const AccommodationPicker: React.FC<AccommodationPickerProps> = ({
  destinationId,
  partySize,
  totalBudget,
  startDate,
  durationDays,
  intercityTransportCost,
  itinerary,
  selectedAccommodation,
  previewAccommodation,
  onSelectAccommodation,
  onViewOnMap,
  onCandidatesChange,
  onAdjustBudget,
}) => {
  const [data, setData] = useState<AccommodationRecommendationResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedCategory, setSelectedCategory] = useState<string>('all');
  const [selectedType, setSelectedType] = useState<string>('All');
  const [sortBy, setSortBy] = useState<string>('recommended');
  const [withinBudgetOnly, setWithinBudgetOnly] = useState<boolean>(false);
  const [minRating4, setMinRating4] = useState<boolean>(false);
  const [privateRoomsOnly, setPrivateRoomsOnly] = useState<boolean>(false);
  const [dormitoriesOnly, setDormitoriesOnly] = useState<boolean>(false);
  const [familyFriendly, setFamilyFriendly] = useState<boolean>(false);
  const [showCandidatesOnMap, setShowCandidatesOnMap] = useState<boolean>(false);
  const [planOptionalNightForDayTrip, setPlanOptionalNightForDayTrip] = useState<boolean>(false);
  const [retryToken, setRetryToken] = useState<number>(0);

  // Sync filtered candidate markers to parent map ONLY when toggled ON
  useEffect(() => {
    if (!onCandidatesChange) return;
    if (showCandidatesOnMap && data?.recommendations) {
      onCandidatesChange(data.recommendations);
    } else {
      onCandidatesChange([]);
    }
  }, [showCandidatesOnMap, data, onCandidatesChange]);

  const clearAllFilters = () => {
    setSelectedCategory('all');
    setSelectedType('All');
    setSortBy('recommended');
    setWithinBudgetOnly(false);
    setMinRating4(false);
    setPrivateRoomsOnly(false);
    setDormitoriesOnly(false);
    setFamilyFriendly(false);
  };

  // Reset optional day-trip stay toggle when duration changes
  useEffect(() => {
    setPlanOptionalNightForDayTrip(false);
  }, [durationDays, destinationId]);

  const isOneDayTrip = Boolean(durationDays && durationDays === 1);
  const nightsCount = durationDays
    ? (isOneDayTrip && planOptionalNightForDayTrip ? 1 : calculateNights(durationDays))
    : 0;
  const checkInDate = startDate;
  const checkOutDate = (startDate && nightsCount > 0) ? addDaysUTC(startDate, nightsCount) : undefined;
  const hasRequiredConstraints = Boolean(
    destinationId && startDate && durationDays && durationDays > 0 && partySize && partySize > 0
  );
  const shouldFetchOvernight = hasRequiredConstraints && nightsCount > 0 && Boolean(checkOutDate);

  // Auto-reset selected accommodation if destination has changed
  useEffect(() => {
    if (selectedAccommodation && selectedAccommodation.accommodation.destination_id !== destinationId) {
      onSelectAccommodation(null);
    }
  }, [destinationId, selectedAccommodation, onSelectAccommodation]);

  useEffect(() => {
    let isCancelled = false;

    if (!shouldFetchOvernight) {
      setData(null);
      setLoading(false);
      setError(null);
      return;
    }

    setLoading(true);
    setError(null);
    accommodationService.getRecommendations({
      destination_id: destinationId,
      check_in_date: checkInDate!,
      check_out_date: checkOutDate!,
      party_size: partySize!,
      total_budget: totalBudget,
      intercity_transport_cost: intercityTransportCost,
      category: selectedCategory !== 'all' ? selectedCategory : undefined,
      preferred_type: selectedType !== 'All' ? selectedType.toLowerCase() : undefined,
      sort_by: sortBy,
      min_rating: minRating4 ? 4.0 : undefined,
      within_budget_only: withinBudgetOnly && totalBudget !== undefined ? true : undefined,
      private_rooms_only: privateRoomsOnly || undefined,
      dormitories_only: dormitoriesOnly || undefined,
      family_friendly: familyFriendly || undefined,
      trip_id: itinerary?.trip_id,
      itinerary_days: itinerary?.days,
    }).then((res) => {
      if (!isCancelled) {
        setData(res);
        setLoading(false);
      }
    }).catch((err: any) => {
      if (!isCancelled) {
        console.error('Failed to load accommodation recommendations', err);
        const msg = err.response?.data?.detail || 'Unable to fetch accommodation recommendations.';
        setError(typeof msg === 'string' ? msg : JSON.stringify(msg));
        setData(null);
        setLoading(false);
      }
    });

    return () => {
      isCancelled = true;
    };
  }, [
    destinationId,
    partySize,
    totalBudget,
    checkInDate,
    checkOutDate,
    selectedCategory,
    selectedType,
    sortBy,
    withinBudgetOnly,
    minRating4,
    privateRoomsOnly,
    dormitoriesOnly,
    familyFriendly,
    intercityTransportCost,
    shouldFetchOvernight,
    itinerary,
    retryToken,
  ]);

  const handleSelect = (item: AccommodationRecommendationItem) => {
    if (selectedAccommodation?.accommodation.id === item.accommodation.id) {
      // Toggle unselect
      onSelectAccommodation(null);
    } else {
      onSelectAccommodation(item);
    }
  };

  return (
    <div className="liquid-glass rounded-3xl p-6 sm:p-8 border border-slate-200 dark:border-neutral-800 shadow-sm space-y-6">
      {/* Component Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-b border-slate-100 dark:border-neutral-800 pb-4">
        <div>
          <div className="flex items-center gap-2 text-emerald-700 dark:text-emerald-400 text-xs font-bold uppercase tracking-wider mb-1 flex-wrap">
            <div className="flex items-center gap-1.5">
              <Hotel className="w-4 h-4" />
              <span>Phase 2 Budget-Based Accommodations</span>
            </div>
            {data?.is_itinerary_aware && (
              <span className="inline-flex items-center gap-1 px-2.5 py-0.5 rounded-full text-[10px] font-extrabold bg-blue-100 dark:bg-blue-950/70 text-blue-900 dark:text-blue-300 border border-blue-200 dark:border-blue-800">
                <MapPin className="w-3 h-3 text-blue-600 dark:text-blue-400" />
                <span>Itinerary-Aware Proximity ({data.total_itinerary_days_evaluated} Days Evaluated)</span>
              </span>
            )}
          </div>
          <h2 className="text-lg sm:text-xl font-extrabold text-slate-900 dark:text-white flex items-center gap-2">
            <span>Curated Lodging & Room Capacity Optimizer</span>
          </h2>
          <p className="text-xs text-slate-500 dark:text-neutral-400 mt-0.5">
            {data?.is_itinerary_aware
              ? 'Ranked by multi-day itinerary location centrality to reduce estimated daily transit across all planned activities.'
              : 'Transparent room capacity, stay duration, and budget impact analysis with verified regional benchmarks.'}
          </p>
        </div>

        {/* Selected Lodging Summary Chip */}
        {selectedAccommodation && (
          <div className="flex items-center gap-3 p-2.5 bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 rounded-2xl shrink-0">
            <div className="space-y-0.5">
              <div className="text-[11px] font-black text-emerald-900 dark:text-emerald-300 flex items-center gap-1">
                <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                <span>Selected: {selectedAccommodation.accommodation.name}</span>
              </div>
              <div className="text-[10px] font-bold text-emerald-700 dark:text-emerald-400 font-mono">
                ₹{selectedAccommodation.total_cost.toLocaleString('en-IN')} total (
                {selectedAccommodation.pricing_model === 'per_bed'
                  ? `${selectedAccommodation.beds_needed || selectedAccommodation.rooms_needed} bed${(selectedAccommodation.beds_needed || selectedAccommodation.rooms_needed) > 1 ? 's' : ''}`
                  : `${selectedAccommodation.rooms_needed} room${selectedAccommodation.rooms_needed > 1 ? 's' : ''}`}
                )
              </div>
            </div>
            <button
              type="button"
              onClick={() => onSelectAccommodation(null)}
              className="p-1 text-slate-400 hover:text-rose-600 dark:hover:text-rose-400 rounded-lg cursor-pointer"
              title="Remove selection"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        )}
      </div>

      {/* Missing Required Constraints Notice (Case E) */}
      {!hasRequiredConstraints && (
        <div className="py-10 px-4 text-center space-y-3 bg-slate-50/50 dark:bg-neutral-900/40 rounded-2xl border border-slate-200/80 dark:border-neutral-800">
          <div className="inline-flex p-3 bg-amber-50 dark:bg-amber-950/40 text-amber-600 dark:text-amber-400 rounded-2xl border border-amber-200 dark:border-amber-900/60">
            <AlertCircle className="w-6 h-6" />
          </div>
          <h3 className="text-sm font-bold text-slate-800 dark:text-neutral-200">
            Trip Constraints Required for Lodging
          </h3>
          <p className="text-xs text-slate-500 dark:text-neutral-400 max-w-md mx-auto">
            Accurate accommodation recommendations and room capacity planning require confirmed trip dates and party size.
          </p>
        </div>
      )}

      {/* One-Day Trip Notice (Case F) */}
      {hasRequiredConstraints && isOneDayTrip && !planOptionalNightForDayTrip && (
        <div className="py-8 px-4 text-center space-y-3 bg-sky-50/60 dark:bg-sky-950/25 rounded-2xl border border-sky-200/80 dark:border-sky-900/60">
          <div className="inline-flex p-3 bg-sky-100 dark:bg-sky-900/50 text-sky-700 dark:text-sky-300 rounded-2xl">
            <Calendar className="w-6 h-6" />
          </div>
          <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
            No overnight accommodation is normally required for this one-day itinerary.
          </h3>
          <p className="text-xs text-slate-600 dark:text-neutral-400 max-w-md mx-auto">
            A 1-day trip includes 0 overnight stays. If you plan to stay overnight before or after sightseeing, you can browse optional 1-night benchmark options below.
          </p>
          <button
            type="button"
            onClick={() => setPlanOptionalNightForDayTrip(true)}
            className="liquid-btn px-4 py-2 rounded-xl bg-sky-600 hover:bg-sky-700 text-white text-xs font-bold cursor-pointer"
          >
            Plan Optional 1-Night Stay
          </button>
        </div>
      )}

      {/* Filter Toolbar */}
      {shouldFetchOvernight && (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs">
            {/* Category Filter */}
            <div className="flex items-center gap-1.5 flex-wrap">
              <span className="text-[11px] font-bold text-slate-500 dark:text-neutral-400 uppercase tracking-wider mr-1">
                Category:
              </span>
              {[
                { id: 'all', label: 'All Stays' },
                { id: 'ultra_budget', label: 'Ultra-Budget' },
                { id: 'moderate', label: 'Moderate / Mid-Range' },
                { id: 'ultra_luxury', label: 'Ultra-Luxury' },
              ].map((cat) => (
                <button
                  key={`cat-${cat.id}`}
                  type="button"
                  onClick={() => setSelectedCategory(cat.id)}
                  className={`liquid-btn px-3 py-1.5 rounded-xl font-bold transition-all cursor-pointer ${
                    selectedCategory === cat.id
                      ? 'bg-emerald-600 dark:bg-emerald-500 text-white dark:text-black font-extrabold shadow-sm'
                      : 'bg-slate-100 dark:bg-neutral-800 hover:bg-slate-200 dark:hover:bg-neutral-800 text-slate-700 dark:text-neutral-300 border border-slate-200 dark:border-neutral-800'
                  }`}
                >
                  {cat.label}
                </button>
              ))}
            </div>

            {/* Type Filter */}
            <div className="flex items-center gap-1.5 flex-wrap">
              <span className="text-[11px] font-bold text-slate-500 dark:text-neutral-400 uppercase tracking-wider mr-1">
                Type:
              </span>
              {['All', 'Resort', 'Hotel', 'Homestay', 'Hostel', 'Guesthouse'].map((t) => (
                <button
                  key={`type-${t}`}
                  type="button"
                  onClick={() => setSelectedType(t)}
                  className={`liquid-btn px-3 py-1.5 rounded-xl font-bold transition-all cursor-pointer ${
                    selectedType === t
                      ? 'bg-emerald-600 dark:bg-emerald-500 text-white dark:text-black font-extrabold shadow-sm'
                      : 'bg-slate-100 dark:bg-neutral-800 hover:bg-slate-200 dark:hover:bg-neutral-800 text-slate-700 dark:text-neutral-300 border border-slate-200 dark:border-neutral-800'
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>
          </div>

          {/* Sort, Real-Data Filter Chips & Map Overlay Toggle */}
          <div className="flex flex-wrap items-center justify-between gap-2.5 pt-2 border-t border-slate-100 dark:border-neutral-800 text-xs">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[11px] font-bold text-slate-500 dark:text-neutral-400 uppercase tracking-wider mr-0.5 flex items-center gap-1">
                <Filter className="w-3 h-3" /> Filters:
              </span>
              {totalBudget !== undefined && (
                <button
                  type="button"
                  onClick={() => setWithinBudgetOnly((v) => !v)}
                  className={`liquid-btn px-2.5 py-1 rounded-xl font-bold border cursor-pointer transition-all ${
                    withinBudgetOnly
                      ? 'bg-emerald-600 text-white border-emerald-600'
                      : 'bg-slate-50 dark:bg-neutral-900 text-slate-700 dark:text-neutral-300 border-slate-200 dark:border-neutral-800'
                  }`}
                >
                  Within Budget
                </button>
              )}
              <button
                type="button"
                onClick={() => setMinRating4((v) => !v)}
                className={`liquid-btn px-2.5 py-1 rounded-xl font-bold border cursor-pointer transition-all ${
                  minRating4
                    ? 'bg-amber-600 text-white border-amber-600'
                    : 'bg-slate-50 dark:bg-neutral-900 text-slate-700 dark:text-neutral-300 border-slate-200 dark:border-neutral-800'
                }`}
              >
                Rating 4+
              </button>
              <button
                type="button"
                onClick={() => {
                  setPrivateRoomsOnly((v) => !v);
                  if (!privateRoomsOnly) setDormitoriesOnly(false);
                }}
                className={`liquid-btn px-2.5 py-1 rounded-xl font-bold border cursor-pointer transition-all ${
                  privateRoomsOnly
                    ? 'bg-blue-600 text-white border-blue-600'
                    : 'bg-slate-50 dark:bg-neutral-900 text-slate-700 dark:text-neutral-300 border-slate-200 dark:border-neutral-800'
                }`}
              >
                Private Rooms
              </button>
              <button
                type="button"
                onClick={() => {
                  setDormitoriesOnly((v) => !v);
                  if (!dormitoriesOnly) setPrivateRoomsOnly(false);
                }}
                className={`liquid-btn px-2.5 py-1 rounded-xl font-bold border cursor-pointer transition-all ${
                  dormitoriesOnly
                    ? 'bg-teal-600 text-white border-teal-600'
                    : 'bg-slate-50 dark:bg-neutral-900 text-slate-700 dark:text-neutral-300 border-slate-200 dark:border-neutral-800'
                }`}
              >
                Dormitories
              </button>
              <button
                type="button"
                onClick={() => setFamilyFriendly((v) => !v)}
                className={`liquid-btn px-2.5 py-1 rounded-xl font-bold border cursor-pointer transition-all ${
                  familyFriendly
                    ? 'bg-indigo-600 text-white border-indigo-600'
                    : 'bg-slate-50 dark:bg-neutral-900 text-slate-700 dark:text-neutral-300 border-slate-200 dark:border-neutral-800'
                }`}
              >
                Family Friendly
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              {onCandidatesChange && (
                <button
                  type="button"
                  onClick={() => setShowCandidatesOnMap((v) => !v)}
                  className={`liquid-btn px-2.5 py-1 rounded-xl font-bold border flex items-center gap-1 cursor-pointer transition-all ${
                    showCandidatesOnMap
                      ? 'bg-purple-600 text-white border-purple-600'
                      : 'bg-slate-50 dark:bg-neutral-900 text-slate-700 dark:text-neutral-300 border-slate-200 dark:border-neutral-800'
                  }`}
                >
                  <MapPin className="w-3 h-3" />
                  <span>{showCandidatesOnMap ? 'Hide Map Pins' : 'Show Candidates on Map'}</span>
                </button>
              )}

              <label className="flex items-center gap-1.5 text-[11px] font-bold text-slate-500 dark:text-neutral-400">
                <span>Sort:</span>
                <select
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value)}
                  aria-label="Sort accommodation recommendations"
                  className="px-2.5 py-1 rounded-xl border border-slate-200 dark:border-neutral-700 bg-white dark:bg-neutral-900 text-slate-800 dark:text-neutral-200 font-bold text-xs cursor-pointer"
                >
                  <option value="recommended">Recommended</option>
                  <option value="price_asc">Price: Low to High</option>
                  <option value="price_desc">Price: High to Low</option>
                  <option value="rating_desc">Rating: High to Low</option>
                  <option value="closest_center">Closest to Center</option>
                  <option value="lowest_travel">Lowest Travel</option>
                  <option value="best_value">Best Value</option>
                </select>
              </label>
            </div>
          </div>

          {/* Dataset Depth / Regional Availability Disclosure */}
          {data?.category_data_status && (
            <div className="p-3 bg-blue-50/70 dark:bg-blue-950/30 border border-blue-200/80 dark:border-blue-900/50 rounded-2xl flex items-start gap-2 text-xs text-blue-900 dark:text-blue-300">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5 text-blue-600 dark:text-blue-400" />
              <div>
                <span className="font-bold">Data Provenance & Category Scope: </span>
                <span>{data.category_data_status}</span>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Budget Breakdown Indicator */}
      {shouldFetchOvernight && data?.budget_context && (
        <div className="p-3.5 bg-slate-50 dark:bg-neutral-900/60 rounded-2xl border border-slate-200 dark:border-neutral-800 space-y-2.5 text-xs">
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div>
              <span className="text-[10px] font-bold text-slate-400 dark:text-neutral-500 uppercase">
                Total Budget
              </span>
              <div className="text-sm font-black text-slate-900 dark:text-white font-mono mt-0.5">
                {totalBudget !== undefined ? `₹${totalBudget.toLocaleString('en-IN')}` : 'Not Specified'}
              </div>
            </div>
            <div>
              <span className="text-[10px] font-bold text-slate-400 dark:text-neutral-500 uppercase">
                Target Lodging ({data.budget_context.budget_tier})
              </span>
              <div className="text-sm font-black text-emerald-700 dark:text-emerald-400 font-mono mt-0.5">
                {data.budget_context.allocated_accommodation_budget !== null && data.budget_context.allocated_accommodation_budget !== undefined
                  ? `₹${data.budget_context.allocated_accommodation_budget.toLocaleString('en-IN')}`
                  : 'Flexible'}
              </div>
            </div>
            <div>
              <span className="text-[10px] font-bold text-slate-400 dark:text-neutral-500 uppercase">
                {data.recommendations[0]?.pricing_model === 'per_bed'
                  ? 'Beds / Std. Rooms'
                  : 'Required Rooms'}
              </span>
              <div className="text-sm font-black text-slate-800 dark:text-neutral-200 mt-0.5">
                {data.recommendations[0]?.pricing_model === 'per_bed'
                  ? `${partySize} Bed(s) (per-bed) · ${data.budget_context.standard_double_rooms_estimate ?? data.budget_context.rooms_needed} std. rm`
                  : `${data.budget_context.rooms_needed} Room(s) (${partySize} guest${partySize && partySize > 1 ? 's' : ''})`}
              </div>
            </div>
            <div>
              <span className="text-[10px] font-bold text-slate-400 dark:text-neutral-500 uppercase">
                Stay Duration
              </span>
              <div className="text-sm font-black text-slate-800 dark:text-neutral-200 mt-0.5">
                {data.nights} Night{data.nights > 1 ? 's' : ''} ({checkInDate} to {checkOutDate})
              </div>
            </div>
          </div>

          {/* Explicit Accounting Notice */}
          <div className="pt-2 border-t border-slate-200/60 dark:border-neutral-800/60 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-neutral-400">
            <div>
              <span className="font-semibold text-slate-700 dark:text-neutral-300">Accounted in remaining balance: </span>
              <span>Lodging{data.budget_context.intercity_transport_cost ? ` + Intercity Transit (₹${Math.round(data.budget_context.intercity_transport_cost).toLocaleString('en-IN')})` : ''}</span>
            </div>
            <div className="text-amber-700 dark:text-amber-400 font-medium">
              ⚠️ Local transit, admissions & meals are excluded from this preliminary estimate.
            </div>
          </div>
        </div>
      )}

      {/* Error Banner (Case G — Never masquerade as empty results) */}
      {error && (
        <div className="p-4 bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 rounded-2xl flex flex-wrap items-center justify-between gap-3 text-rose-700 dark:text-rose-300 text-xs">
          <div className="flex items-center gap-2.5">
            <AlertCircle className="w-5 h-5 shrink-0" />
            <span className="font-semibold">{error}</span>
          </div>
          <button
            type="button"
            onClick={() => setRetryToken((t) => t + 1)}
            className="liquid-btn px-3 py-1.5 bg-rose-600 hover:bg-rose-700 text-white font-bold rounded-xl flex items-center gap-1.5 cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" />
            <span>Retry</span>
          </button>
        </div>
      )}

      {/* Loading State */}
      {loading && (
        <div className="py-12 flex flex-col items-center justify-center gap-2">
          <Loader2 className="w-6 h-6 animate-spin text-emerald-600 dark:text-emerald-400" />
          <span className="text-xs font-semibold text-slate-500 dark:text-neutral-400">
            Calculating optimal accommodation options & capacity...
          </span>
        </div>
      )}

      {/* Case B / H Actionable Status Banner */}
      {shouldFetchOvernight && !loading && data && data.result_status === 'INSUFFICIENT_BUDGET' && data.status_message && (
        <div className="p-4 bg-amber-50/80 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-800 rounded-2xl space-y-2.5 text-xs text-amber-950 dark:text-amber-200">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="w-5 h-5 text-amber-600 dark:text-amber-400 shrink-0 mt-0.5" />
            <div className="space-y-1">
              <div className="font-extrabold">Budget Warning — Showing Lowest-Cost &amp; Over-Budget Alternatives</div>
              <p className="font-medium leading-relaxed">{data.status_message}</p>
            </div>
          </div>
          {onAdjustBudget && data.suggested_revised_trip_budget && (
            <div className="flex flex-wrap gap-2 pl-7">
              <button
                type="button"
                onClick={() => onAdjustBudget(Math.round(data.suggested_revised_trip_budget!))}
                className="liquid-btn px-3.5 py-1.5 bg-amber-600 hover:bg-amber-700 text-white font-extrabold rounded-xl text-[11px] cursor-pointer"
              >
                Adjust Budget to {formatINR(data.suggested_revised_trip_budget)}
              </button>
            </div>
          )}
        </div>
      )}

      {/* Recommendations Cards Grid — separates affordable vs over-total-budget when applicable (Cases A & B) */}
      {shouldFetchOvernight && !loading && data && data.recommendations.length > 0 && (() => {
        const withinList = data.recommendations.filter((r) => r.is_within_total_budget !== false);
        const overList = data.recommendations.filter((r) => r.is_within_total_budget === false);
        const showSplit = totalBudget !== undefined && overList.length > 0 && withinList.length > 0;

        return (
          <div className="space-y-5">
            {showSplit && (
              <div className="text-xs font-extrabold uppercase tracking-wider text-emerald-700 dark:text-emerald-400">
                Eligible Options Within Total Budget ({withinList.length})
              </div>
            )}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {(showSplit ? withinList : data.recommendations).map((item) => (
                <AccommodationCard
                  key={item.accommodation.id}
                  item={item}
                  isSelected={selectedAccommodation?.accommodation.id === item.accommodation.id}
                  isPreviewed={previewAccommodation?.accommodation.id === item.accommodation.id}
                  onSelect={handleSelect}
                  onViewOnMap={onViewOnMap}
                  totalBudget={totalBudget}
                />
              ))}
            </div>
            {showSplit && (
              <div className="space-y-3 pt-2 border-t border-slate-200/70 dark:border-neutral-800">
                <div className="text-xs font-extrabold uppercase tracking-wider text-amber-700 dark:text-amber-400">
                  Over Total Budget Alternatives ({overList.length})
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {overList.map((item) => (
                    <AccommodationCard
                      key={item.accommodation.id}
                      item={item}
                      isSelected={selectedAccommodation?.accommodation.id === item.accommodation.id}
                      isPreviewed={previewAccommodation?.accommodation.id === item.accommodation.id}
                      onSelect={handleSelect}
                      onViewOnMap={onViewOnMap}
                      totalBudget={totalBudget}
                    />
                  ))}
                </div>
              </div>
            )}
            <p className="text-[10px] text-slate-500 dark:text-neutral-400 text-center italic pt-1">
              {data.availability_disclaimer || 'Estimated room requirement. Actual room availability and group booking eligibility must be confirmed with the property.'}
            </p>
          </div>
        );
      })()}

      {/* Empty State (Cases C & D) */}
      {shouldFetchOvernight && !loading && data && data.recommendations.length === 0 && (
        <div className="py-8 px-4 text-center text-xs text-slate-600 dark:text-neutral-400 space-y-2.5 bg-slate-50/70 dark:bg-neutral-900/50 rounded-2xl border border-slate-200 dark:border-neutral-800">
          <p className="font-bold text-slate-800 dark:text-neutral-200">
            {data.result_status === 'NO_INVENTORY'
              ? `Accommodation data is currently unavailable for ${data.destination_name}.`
              : 'No verified properties are currently available in this category for the selected destination.'}
          </p>
          {(data.status_message || data.category_data_status) && (
            <p className="text-blue-700 dark:text-blue-300 max-w-md mx-auto font-medium">
              {data.status_message || data.category_data_status}
            </p>
          )}
          {data.result_status !== 'NO_INVENTORY' && (
            <button
              type="button"
              onClick={clearAllFilters}
              className="liquid-btn px-4 py-2 bg-emerald-600 hover:bg-emerald-700 text-white font-bold rounded-xl cursor-pointer"
            >
              Clear Filters &amp; View All Stays
            </button>
          )}
        </div>
      )}
    </div>
  );
};
