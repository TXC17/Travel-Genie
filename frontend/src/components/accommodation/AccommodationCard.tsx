import React, { useState } from 'react';
import { AccommodationRecommendationItem } from '../../types';
import {
  Hotel,
  Home,
  Tent,
  Star,
  CheckCircle2,
  ShieldCheck,
  AlertTriangle,
  Info,
  DollarSign,
  Users,
  Calendar,
  ExternalLink,
  Phone,
  Sparkles,
  ChevronDown,
  ChevronUp,
  MapPin,
} from 'lucide-react';

interface AccommodationCardProps {
  item: AccommodationRecommendationItem;
  isSelected: boolean;
  isPreviewed?: boolean;
  onSelect: (item: AccommodationRecommendationItem) => void;
  onViewOnMap?: (item: AccommodationRecommendationItem) => void;
  totalBudget?: number;
}

const TYPE_ICONS: Record<string, React.ReactNode> = {
  hotel: <Hotel className="w-3.5 h-3.5" />,
  resort: <Sparkles className="w-3.5 h-3.5" />,
  homestay: <Home className="w-3.5 h-3.5" />,
  hostel: <Users className="w-3.5 h-3.5" />,
  guesthouse: <Tent className="w-3.5 h-3.5" />,
  heritage_hotel: <Hotel className="w-3.5 h-3.5" />,
  lodge: <Tent className="w-3.5 h-3.5" />,
};

const CATEGORY_VISUALS: Record<string, { bg: string; label: string; accent: string }> = {
  'Ultra-Luxury': {
    bg: 'from-purple-950/90 via-indigo-900/80 to-amber-900/70',
    label: 'Luxury & Heritage',
    accent: 'text-amber-200',
  },
  'Ultra-Budget': {
    bg: 'from-emerald-900/85 via-teal-900/80 to-cyan-900/70',
    label: 'Budget & Backpacker',
    accent: 'text-emerald-200',
  },
  'Moderate / Mid-Range': {
    bg: 'from-slate-800/90 via-blue-900/80 to-slate-900/80',
    label: 'Comfort & Mid-Range',
    accent: 'text-sky-200',
  },
};

export const AccommodationCard: React.FC<AccommodationCardProps> = ({
  item,
  isSelected,
  isPreviewed = false,
  onSelect,
  onViewOnMap,
}) => {
  const [showDetails, setShowDetails] = useState(false);
  const { accommodation, nights, rooms_needed, total_cost, is_within_budget, match_score } = item;

  const typeIcon = TYPE_ICONS[accommodation.accommodation_type.toLowerCase()] || <Hotel className="w-3.5 h-3.5" />;
  const catName = accommodation.category || item.category || 'Moderate / Mid-Range';
  const visual = CATEGORY_VISUALS[catName] || CATEGORY_VISUALS['Moderate / Mid-Range'];
  const isPerBed = item.pricing_model === 'per_bed' && Boolean(accommodation.price_per_bed);
  const unitRate = isPerBed && accommodation.price_per_bed ? accommodation.price_per_bed : accommodation.price_per_night;
  const unitsNeeded = isPerBed ? (item.beds_needed || rooms_needed) : rooms_needed;
  const hasRealRating =
    item.has_verified_rating !== undefined
      ? item.has_verified_rating
      : accommodation.rating !== null &&
        accommodation.rating !== undefined &&
        accommodation.rating > 0 &&
        (accommodation.provenance as Record<string, any> | undefined)?.rating_status !== 'unavailable';
  const officialUrl = accommodation.official_website || accommodation.booking_url;
  const localityText = accommodation.locality || (accommodation.provenance as Record<string, any> | undefined)?.locality;

  return (
    <div
      className={`liquid-card rounded-2xl border-2 transition-all p-4 sm:p-5 flex flex-col justify-between relative ${
        isSelected
          ? 'border-emerald-600 dark:border-emerald-500 bg-emerald-50/50 dark:bg-emerald-950/30 shadow-md ring-2 ring-emerald-500/20'
          : isPreviewed
          ? 'border-purple-500 dark:border-purple-400 bg-purple-50/30 dark:bg-purple-950/20 shadow-md ring-2 ring-purple-500/20'
          : 'border-slate-200 dark:border-neutral-800 bg-white dark:bg-neutral-900/80 hover:border-emerald-300 dark:hover:border-emerald-500/60'
      }`}
    >
      <div className="space-y-3.5">
        {/* Category Fallback Visual Banner (never relies on broken external stock photos) */}
        <div className={`rounded-xl px-3 py-2 bg-gradient-to-r ${visual.bg} text-white flex items-center justify-between gap-2 text-[11px]`}>
          <div className="flex items-center gap-2 min-w-0">
            <span className="p-1 rounded-lg bg-white/15 shrink-0">{typeIcon}</span>
            <div className="truncate">
              <span className={`font-black uppercase tracking-wider text-[10px] ${visual.accent}`}>{visual.label}</span>
              {localityText && (
                <span className="text-white/85 font-medium"> &bull; {localityText}</span>
              )}
            </div>
          </div>
          {accommodation.star_classification ? (
            <span className="px-1.5 py-0.5 rounded bg-white/15 font-bold text-[10px] shrink-0">
              {accommodation.star_classification}★ Class
            </span>
          ) : (
            <span className="font-mono font-bold text-[10px] text-white/90 shrink-0">
              {Math.round(match_score * 100)}% Match
            </span>
          )}
        </div>

        {/* Earned Recommendation Badges (max 3 evidence-based badges) */}
        {item.badges && item.badges.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {item.badges.slice(0, 3).map((b) => (
              <span
                key={`badge-${accommodation.id}-${b}`}
                className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-extrabold border ${
                  b === 'Above Budget'
                    ? 'bg-amber-50 dark:bg-amber-950/50 text-amber-800 dark:text-amber-300 border-amber-200 dark:border-amber-800'
                    : b === 'Recommended Overall' || b === 'Lowest Estimated Price' || b === 'Best Value'
                    ? 'bg-emerald-50 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800'
                    : b === 'Centrally Located' || b === 'Lowest Estimated Travel'
                    ? 'bg-blue-50 dark:bg-blue-950/60 text-blue-800 dark:text-blue-300 border-blue-200 dark:border-blue-800'
                    : b === 'Luxury Stay' || b === 'Premium Stay'
                    ? 'bg-purple-50 dark:bg-purple-950/60 text-purple-800 dark:text-purple-300 border-purple-200 dark:border-purple-800'
                    : 'bg-slate-50 dark:bg-neutral-800 text-slate-700 dark:text-neutral-300 border-slate-200 dark:border-neutral-700'
                }`}
              >
                {b}
              </span>
            ))}
          </div>
        )}
        {/* Top Header: Image / Type / Badges */}
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2 flex-wrap">
            {/* Category badge */}
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-extrabold uppercase tracking-wider border ${
                (accommodation.category || item.category) === 'Ultra-Luxury'
                  ? 'bg-purple-100 dark:bg-purple-950/70 text-purple-900 dark:text-purple-300 border-purple-200 dark:border-purple-800'
                  : (accommodation.category || item.category) === 'Ultra-Budget'
                  ? 'bg-emerald-100 dark:bg-emerald-950/70 text-emerald-900 dark:text-emerald-300 border-emerald-200 dark:border-emerald-800'
                  : 'bg-slate-100 dark:bg-neutral-800 text-slate-800 dark:text-neutral-200 border-slate-200 dark:border-neutral-700'
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" />
              <span>{accommodation.category || item.category || 'Moderate / Mid-Range'}</span>
            </span>

            {/* Type badge */}
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-extrabold uppercase tracking-wider bg-slate-100 dark:bg-neutral-800 text-slate-700 dark:text-neutral-300 border border-slate-200 dark:border-neutral-700">
              {typeIcon}
              <span>{accommodation.accommodation_type}</span>
            </span>

            {/* Rating & Review Count (honest labelling with original scale + source) */}
            {hasRealRating ? (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-extrabold bg-amber-50 dark:bg-amber-950/60 text-amber-900 dark:text-amber-300 border border-amber-200 dark:border-amber-800">
                <Star className="w-3 h-3 fill-amber-400 text-amber-500 shrink-0" />
                <span>
                  {item.rating_display || (
                    <>
                      {accommodation.rating?.toFixed(1)}
                      {accommodation.review_count
                        ? ` (${accommodation.review_count.toLocaleString('en-IN')}${accommodation.review_count_is_floor ? '+' : ''})`
                        : ''}
                    </>
                  )}
                </span>
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-semibold bg-slate-100 dark:bg-neutral-800 text-slate-600 dark:text-neutral-400 border border-slate-200 dark:border-neutral-700">
                <span>Guest ratings unavailable</span>
              </span>
            )}

            {/* Provenance Badge */}
            {item.provenance_badge === 'VERIFIED' ? (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-extrabold bg-emerald-100 dark:bg-emerald-950/70 text-emerald-900 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400" />
                <span>Verified Benchmark</span>
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-extrabold bg-amber-100 dark:bg-amber-950/70 text-amber-900 dark:text-amber-300 border border-amber-200 dark:border-amber-800">
                <Info className="w-3.5 h-3.5 text-amber-600 dark:text-amber-400" />
                <span>Estimated</span>
              </span>
            )}

            {/* Match Score Badge */}
            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-extrabold bg-emerald-700 dark:bg-emerald-500 text-white dark:text-black shadow-xs">
              <Sparkles className="w-3 h-3" />
              <span>{Math.round(match_score * 100)}% Match</span>
            </span>

            {/* Location Suitability Badge */}
            {item.location_suitability_score !== undefined && item.location_suitability_score !== null && (
              <span
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-extrabold bg-blue-50 dark:bg-blue-950/70 text-blue-900 dark:text-blue-300 border border-blue-200 dark:border-blue-800"
                title="Geographically evaluated against planned itinerary activity coordinates (Haversine × 1.30 detour factor)"
              >
                <MapPin className="w-3.5 h-3.5 text-blue-600 dark:text-blue-400" />
                <span>
                  {item.estimated_distance_to_activity_center_km !== undefined && item.estimated_distance_to_activity_center_km !== null
                    ? `~${item.estimated_distance_to_activity_center_km} km from activity center`
                    : item.estimated_daily_hotel_transit_km !== undefined
                    ? `~${item.estimated_daily_hotel_transit_km} km/day transit`
                    : 'Location-Optimized'}
                </span>
              </span>
            )}
          </div>

          {/* Pricing Highlight */}
          <div className="text-left sm:text-right shrink-0">
            <div className="text-base sm:text-lg font-black text-slate-900 dark:text-white font-mono">
              ₹{total_cost.toLocaleString('en-IN')}
            </div>
            <div className="text-[11px] font-semibold text-slate-500 dark:text-neutral-400">
              {item.pricing_model === 'per_bed' && accommodation.price_per_bed
                ? `₹${accommodation.price_per_bed.toLocaleString('en-IN')}/bed/night • ${item.beds_needed || rooms_needed} bed${(item.beds_needed || rooms_needed) > 1 ? 's' : ''}`
                : `₹${accommodation.price_per_night.toLocaleString('en-IN')}/room/night • ${rooms_needed} room${rooms_needed > 1 ? 's' : ''}`}
            </div>
            {item.stay_cost_per_traveler !== undefined && item.stay_cost_per_traveler !== null && (
              <div className="text-[10px] font-bold text-emerald-700 dark:text-emerald-400">
                ₹{Math.round(item.stay_cost_per_traveler).toLocaleString('en-IN')} / traveller
              </div>
            )}
          </div>
        </div>

        {/* Accommodation Name & Description */}
        <div>
          <h3 className="text-base sm:text-lg font-black text-slate-900 dark:text-white tracking-tight">
            {accommodation.name}
          </h3>
          <p className="text-xs text-slate-600 dark:text-neutral-300 font-medium line-clamp-2 mt-1">
            {accommodation.description}
          </p>
        </div>

        {/* Tier Presentation Strip (AUDIT-08 Part 7) */}
        <div className="flex flex-wrap items-center justify-between gap-2 p-2.5 rounded-xl bg-slate-50 dark:bg-neutral-800/80 border border-slate-100 dark:border-neutral-800 text-xs">
          <div className="flex items-center gap-2">
            <span
              className={`px-2 py-0.5 rounded-md font-black uppercase text-[10px] tracking-wider ${
                (accommodation.category || item.category) === 'Ultra-Luxury'
                  ? 'bg-purple-100 dark:bg-purple-950/80 text-purple-900 dark:text-purple-300'
                  : (accommodation.category || item.category) === 'Ultra-Budget'
                  ? 'bg-emerald-100 dark:bg-emerald-950/80 text-emerald-900 dark:text-emerald-300'
                  : 'bg-blue-100 dark:bg-blue-950/80 text-blue-900 dark:text-blue-300'
              }`}
            >
              {accommodation.category || item.category || 'Moderate / Mid-Range'}
            </span>
            <span className="font-extrabold text-slate-900 dark:text-white">
              {item.is_unknown_price
                ? 'Tariff unavailable'
                : isPerBed
                ? `₹${unitRate.toLocaleString('en-IN')}/bed/night`
                : `₹${unitRate.toLocaleString('en-IN')}/room/night`}
            </span>
            {item.estimated_price_range && !isPerBed && (
              <span className="text-[10px] text-slate-500 dark:text-neutral-400 font-medium">
                ({item.estimated_price_range})
              </span>
            )}
          </div>

          <div className="flex items-center gap-3 text-slate-600 dark:text-neutral-300 text-[11px] font-medium flex-wrap">
            <span className="flex items-center gap-1">
              {hasRealRating && accommodation.rating ? (
                <>
                  <Star className="w-3 h-3 fill-amber-400 text-amber-500" />
                  <span className="font-bold text-slate-800 dark:text-neutral-200">
                    {accommodation.rating.toFixed(1)} / 5 normalized
                  </span>
                </>
              ) : (
                <span className="text-slate-500 italic">Guest ratings unavailable</span>
              )}
            </span>

            {item.estimated_distance_to_activity_center_km !== undefined && item.estimated_distance_to_activity_center_km !== null ? (
              <span className="flex items-center gap-1 text-blue-700 dark:text-blue-300 font-bold">
                <MapPin className="w-3 h-3 text-blue-600 dark:text-blue-400" />
                <span>~{item.estimated_distance_to_activity_center_km} km from activity center</span>
              </span>
            ) : item.estimated_daily_hotel_transit_km !== undefined && item.estimated_daily_hotel_transit_km !== null ? (
              <span className="flex items-center gap-1 text-blue-700 dark:text-blue-300 font-medium">
                <MapPin className="w-3 h-3 text-blue-600 dark:text-blue-400" />
                <span>~{item.estimated_daily_hotel_transit_km} km/day transit</span>
              </span>
            ) : null}
          </div>
        </div>

        {/* Stay & Room Capacity Metrics Bar */}
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 pt-1 text-xs">
          <div className="p-2 rounded-xl bg-slate-50 dark:bg-neutral-800 border border-slate-100 dark:border-neutral-800 flex flex-col">
            <span className="text-[10px] font-bold text-slate-400 dark:text-neutral-500 uppercase flex items-center gap-1">
              <Calendar className="w-3 h-3" /> Duration
            </span>
            <span className="font-extrabold text-slate-800 dark:text-neutral-200 mt-0.5">
              {nights} Night{nights > 1 ? 's' : ''}
            </span>
          </div>

          <div className="p-2 rounded-xl bg-slate-50 dark:bg-neutral-800 border border-slate-100 dark:border-neutral-800 flex flex-col">
            <span className="text-[10px] font-bold text-slate-400 dark:text-neutral-500 uppercase flex items-center gap-1">
              <Users className="w-3 h-3" /> Capacity
            </span>
            <span className="font-extrabold text-slate-800 dark:text-neutral-200 mt-0.5">
              {item.pricing_model === 'per_bed'
                ? `${item.beds_needed || rooms_needed} Bed${(item.beds_needed || rooms_needed) > 1 ? 's' : ''} (per-bed)`
                : `${rooms_needed} Room${rooms_needed > 1 ? 's' : ''} (${accommodation.room_capacity}/rm)`}
            </span>
          </div>

          <div className="p-2 rounded-xl bg-slate-50 dark:bg-neutral-800 border border-slate-100 dark:border-neutral-800 flex flex-col">
            <span className="text-[10px] font-bold text-slate-400 dark:text-neutral-500 uppercase flex items-center gap-1">
              <DollarSign className="w-3 h-3" /> Budget Fit
            </span>
            <span
              className={`font-extrabold mt-0.5 ${
                item.is_within_total_budget === false
                  ? 'text-rose-600 dark:text-rose-400'
                  : is_within_budget
                  ? 'text-emerald-700 dark:text-emerald-400'
                  : 'text-amber-700 dark:text-amber-400'
              }`}
            >
              {item.is_within_total_budget === false
                ? 'Over Total Budget'
                : is_within_budget
                ? 'Within Target'
                : 'Above Lodging %'}
            </span>
          </div>

          <div className="p-2 rounded-xl bg-slate-50 dark:bg-neutral-800 border border-slate-100 dark:border-neutral-800 flex flex-col">
            <span className="text-[10px] font-bold text-slate-400 dark:text-neutral-500 uppercase flex items-center gap-1">
              {item.budget_shortfall && item.budget_shortfall > 0 ? 'Shortfall' : 'Remaining'}
            </span>
            <span
              className={`font-extrabold mt-0.5 font-mono ${
                item.remaining_budget !== undefined
                  ? item.remaining_budget >= 0
                    ? 'text-emerald-700 dark:text-emerald-400'
                    : 'text-rose-600 dark:text-rose-400'
                  : 'text-slate-800 dark:text-neutral-200'
              }`}
            >
              {item.budget_shortfall && item.budget_shortfall > 0
                ? `+₹${Math.round(item.budget_shortfall).toLocaleString('en-IN')} needed`
                : item.remaining_budget !== undefined
                ? item.remaining_budget >= 0
                  ? `₹${Math.round(item.remaining_budget).toLocaleString('en-IN')} left`
                  : `-₹${Math.round(Math.abs(item.remaining_budget)).toLocaleString('en-IN')} over`
                : 'N/A'}
            </span>
          </div>
        </div>

        {/* Capacity Warning & Honest Availability Disclaimer */}
        {item.can_accommodate_group === false && item.verified_total_capacity && (
          <div className="p-2 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 text-[10px] font-semibold text-rose-700 dark:text-rose-300 flex items-start gap-1.5">
            <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
            <span>Verified property total capacity ({item.verified_total_capacity}) is lower than your group size.</span>
          </div>
        )}
        <p className="text-[10px] text-slate-500 dark:text-neutral-400 italic">
          {item.availability_disclaimer || 'Estimated room requirement. Actual room availability and group booking eligibility must be confirmed with the property.'}
        </p>

        {/* Amenities Chips */}
        {accommodation.amenities && accommodation.amenities.length > 0 && (
          <div className="flex flex-wrap gap-1.5 pt-1">
            {accommodation.amenities.slice(0, 5).map((amenity, i) => (
              <span
                key={`am-${i}`}
                className="px-2 py-0.5 bg-slate-100 dark:bg-neutral-800 text-slate-600 dark:text-neutral-300 rounded-lg text-[11px] font-semibold border border-slate-200 dark:border-neutral-700"
              >
                {amenity}
              </span>
            ))}
            {accommodation.amenities.length > 5 && (
              <span className="px-2 py-0.5 bg-slate-50 dark:bg-neutral-900 text-slate-400 dark:text-neutral-500 rounded-lg text-[10px] font-bold">
                +{accommodation.amenities.length - 5} more
              </span>
            )}
          </div>
        )}

        {/* Expandable Match Explanations & Provenance Notes */}
        {showDetails && (
          <div className="pt-3 border-t border-slate-200 dark:border-neutral-800 space-y-2 text-xs">
            <div className="text-[11px] font-bold text-slate-500 dark:text-neutral-400 uppercase tracking-wider">
              Deterministic Recommendation Reasons:
            </div>
            <ul className="space-y-1">
              {item.match_reasons.map((reason, idx) => (
                <li
                  key={`r-${idx}`}
                  className="flex items-start gap-1.5 text-slate-700 dark:text-neutral-300 font-medium"
                >
                  <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
                  <span>{reason}</span>
                </li>
              ))}
            </ul>

            {item.estimated_total_hotel_transit_km !== undefined && (
              <div className="p-2.5 rounded-xl bg-blue-50/70 dark:bg-blue-950/30 border border-blue-200/80 dark:border-blue-900/50 text-[11px] text-blue-900 dark:text-blue-300">
                <span className="font-bold">Itinerary Activity Proximity: </span>
                <span>
                  {item.estimated_distance_to_activity_center_km !== undefined
                    ? `~${item.estimated_distance_to_activity_center_km} km from your planned itinerary activity center. `
                    : ''}
                  Estimated ~{item.estimated_total_hotel_transit_km} km total hotel transit across trip days (~{item.estimated_daily_hotel_transit_km} km/day avg). Road distances are estimates computed using Haversine × 1.30 road winding factor.
                </span>
              </div>
            )}

            {/* Direct Links and Booking Contact */}
            <div className="pt-2 flex flex-wrap items-center gap-3 text-[11px]">
              {officialUrl && (
                <a
                  href={officialUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1 text-emerald-700 dark:text-emerald-400 hover:underline font-bold"
                >
                  <ExternalLink className="w-3 h-3" />
                  <span>Official Website</span>
                </a>
              )}
              {accommodation.last_verified_date && (
                <span className="text-[10px] text-slate-400 dark:text-neutral-500">
                  Checked: {accommodation.last_verified_date}
                </span>
              )}
              {accommodation.contact_phone && (
                <span className="inline-flex items-center gap-1 text-slate-500 dark:text-neutral-400 font-semibold">
                  <Phone className="w-3 h-3" />
                  <span>{accommodation.contact_phone}</span>
                </span>
              )}
            </div>
          </div>
        )}
      </div>

      {/* Card Action Footer */}
      <div className="pt-4 border-t border-slate-100 dark:border-neutral-800 mt-3 flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => setShowDetails(!showDetails)}
          className="text-xs font-bold text-slate-500 dark:text-neutral-400 hover:text-emerald-700 dark:hover:text-emerald-400 flex items-center gap-1 cursor-pointer transition-colors"
        >
          <span>{showDetails ? 'Hide Details' : 'Reasons & Sources'}</span>
          {showDetails ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
        </button>

        <div className="flex items-center gap-2">
          {onViewOnMap && (
            <button
              type="button"
              onClick={() => onViewOnMap(item)}
              className={`liquid-btn px-3 py-2 rounded-xl text-xs font-bold flex items-center gap-1 transition-all cursor-pointer border ${
                isPreviewed
                  ? 'bg-purple-600 text-white border-purple-600'
                  : 'bg-blue-50 dark:bg-blue-950/40 hover:bg-blue-100 dark:hover:bg-blue-900/50 text-blue-800 dark:text-blue-300 border-blue-200 dark:border-blue-800'
              }`}
              title="Preview this property on the route map without changing your saved hotel"
            >
              <MapPin className="w-3.5 h-3.5" />
              <span>{isPreviewed ? 'On Map' : 'View on Map'}</span>
            </button>
          )}
          <button
            type="button"
            onClick={() => onSelect(item)}
            className={`liquid-btn px-4 py-2 rounded-xl text-xs font-extrabold flex items-center gap-1.5 transition-all cursor-pointer ${
              isSelected
                ? 'bg-emerald-600 dark:bg-emerald-500 text-white dark:text-black shadow-md'
                : 'bg-slate-100 dark:bg-neutral-800 hover:bg-emerald-50 dark:hover:bg-neutral-700 text-slate-700 dark:text-neutral-200 border border-slate-200 dark:border-neutral-700'
            }`}
          >
            {isSelected ? (
              <>
                <CheckCircle2 className="w-3.5 h-3.5" />
                <span>Selected</span>
              </>
            ) : (
              <span>Select Lodging</span>
            )}
          </button>
        </div>
      </div>
    </div>
  );
};
