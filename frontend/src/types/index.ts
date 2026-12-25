/**
 * Central TypeScript Interfaces matching Backend Domain Models and DTOs.
 */

export type DestinationId = 'dandeli' | 'coorg' | 'hampi' | 'goa' | string;

export interface Destination {
  id: string;
  name: string;
  state: string;
  description: string;
  latitude: number;
  longitude: number;
  hero_image_url?: string;
  best_season: string;
  is_active: boolean;
}

export interface SeasonalData {
  month: number;
  month_name: string;
  suitability_score: number; // 0.0 - 1.0
  climate_type: string;
  avg_temp_min: number;
  avg_temp_max: number;
  rainfall_level: 'Low' | 'Moderate' | 'High' | 'Monsoon';
  crowd_demand: 'Low' | 'Moderate' | 'High';
  advisory_notice?: string;
}

export interface Attraction {
  id: string;
  destination_id: string;
  name: string;
  category: string;
  description: string;
  latitude: number;
  longitude: number;
  average_visit_duration: number; // in hours
  entry_fee: number; // in INR
  popularity_score: number; // 0.0 - 1.0
  rating: number; // 1.0 - 5.0
  opening_time?: string;
  closing_time?: string;
  best_time_to_visit?: string;
  tags?: string[];
  is_verified?: boolean;
  provenance?: Record<string, any>;
}

export interface ScoreBreakdown {
  interest_score: number;
  season_score: number;
  popularity_score: number;
  rating_score: number;
  budget_score: number;
  composite_score: number;
  reason: string;
}

export interface ScoredAttraction {
  attraction: Attraction;
  composite_score: number;
  rank: number;
  breakdown: ScoreBreakdown;
}

export interface RouteLeg {
  from_attraction_id: string;
  from_attraction_name: string;
  to_attraction_id: string;
  to_attraction_name: string;
  distance_km: number;
  travel_time_hours: number;
  transport_mode: string;
  estimated_transit_cost: number;
  leg_type?: 'origin_to_first_attraction' | 'attraction_to_attraction' | 'last_attraction_to_destination' | string;
  from_type?: 'accommodation' | 'attraction' | string;
  to_type?: 'accommodation' | 'attraction' | string;
  provenance_method?: string;
  provenance_classification?: string;
  vehicles_needed?: number;
  passengers_per_vehicle?: number | null;
  billing_type?: string;
  unit_cost?: number | null;
}

export interface ScheduledVisitItem {
  attraction: Attraction;
  visit_order: number;
  arrival_time: string;
  departure_time: string;
  visit_duration_hours: number;
  travel_time_from_prev_hours: number;
  distance_from_prev_km: number;
  item_admission_fee?: number | null;
  item_group_admission_fee?: number | null;
  admission_fee_status?: 'free' | 'paid' | 'unknown' | string;
  is_fee_verified?: boolean;
  waiting_time_hours: number;
  crowd_estimate_score: number;
  crowd_level: 'Low' | 'Moderate' | 'High';
  visit_notes?: string;
  provenance_classification?: string;
}

export interface DayOptimizationMetrics {
  original_route_distance_km: number;
  optimized_route_distance_km: number;
  distance_reduction_km: number;
  distance_reduction_pct: number;
  original_travel_time_hours: number;
  optimized_travel_time_hours: number;
  travel_time_reduction_hours: number;
  solver_status: string;
}

export interface DeferredAttraction {
  attraction_id: string;
  attraction_name: string;
  original_day_number: number;
  reason: string;
  violating_constraint: string;
  mcdm_score?: number;
}

export interface OptimizedDaySchedule {
  day_number: number;
  date?: string;
  cluster_id: number;
  attraction_count: number;
  feasibility_status: 'FEASIBLE' | 'FEASIBLE_AFTER_PRUNING' | 'INFEASIBLE_ALL_PRUNED' | 'LEISURE_DAY';
  recommended_transport: string;
  day_start_time: string;
  day_end_time: string;
  total_sightseeing_duration_hours: number;
  total_travel_duration_hours: number;
  total_waiting_duration_hours: number;
  total_day_duration_hours: number;
  total_travel_distance_km: number;
  day_estimated_admission_cost: number;
  day_estimated_transit_cost: number;
  day_total_estimated_cost: number;
  start_location_type?: 'accommodation' | 'attraction' | string;
  start_location_name?: string;
  end_location_type?: 'accommodation' | 'attraction' | string;
  end_location_name?: string;
  is_round_trip?: boolean;
  accommodation_origin_leg?: RouteLeg;
  accommodation_return_leg?: RouteLeg;
  attraction_to_attraction_distance_km?: number;
  attraction_to_attraction_duration_hours?: number;
  route_sequence: number[];
  ordered_attractions: Attraction[];
  optimization_metrics: DayOptimizationMetrics;
  items: ScheduledVisitItem[];
  legs: RouteLeg[];
  constraint_violations: string[];
}

export interface MultiDayTripOptimizationResponse {
  destination_id: string;
  trip_id?: string;
  total_days: number;
  total_scheduled_attractions: number;
  total_deferred_attractions: number;
  total_travel_distance_km: number;
  total_travel_duration_hours: number;
  total_sightseeing_duration_hours: number;
  total_day_duration_hours: number;
  total_estimated_cost: number;
  aggregate_distance_reduction_pct: number;
  days: OptimizedDaySchedule[];
  deferred_attractions: DeferredAttraction[];
  provenance_metadata?: Record<string, any>;
}

export interface ConstraintChangeItem {
  field: string;
  old_value: any;
  new_value: any;
}

export interface RemovedAttractionItem {
  attraction_id: string;
  name: string;
  reason: string;
}

export interface AddedAttractionItem {
  attraction_id: string;
  name: string;
  day_number: number;
  reason: string;
}

export interface MovedAttractionItem {
  attraction_id: string;
  name: string;
  from_day: number;
  to_day: number;
}

export interface ReplanningDiff {
  is_replanned: boolean;
  changed_constraints: ConstraintChangeItem[];
  removed_attractions: RemovedAttractionItem[];
  added_attractions: AddedAttractionItem[];
  moved_attractions: MovedAttractionItem[];
  distance_change_km: number;
  travel_time_change_hours: number;
  budget_change: number;
  reasoning: string[];
}

export interface ExtractedTripConstraints {
  destination_id?: string;
  destination_name?: string;
  duration_days?: number;
  total_budget?: number;
  party_size?: number;
  interests?: string[];
  pace?: 'Relaxed' | 'Moderate' | 'Intense';
  preferred_transport?: 'walking' | 'auto' | 'car' | 'taxi' | 'rental' | 'public';
  start_date?: string;
  travel_month?: number;
  max_daily_travel_hours?: number;
  budget_tier?: string;
  is_complete: boolean;
  missing_fields: string[];
  clarification_question?: string;
  extraction_method?: string;
}

export interface ChatMessage {
  id: string;
  session_id: string;
  sender: 'user' | 'assistant' | 'system';
  content: string;
  extracted_constraints?: Record<string, any>;
  created_at?: string;
}

export interface ChatSession {
  id: string;
  user_id: string;
  trip_id?: string;
  title: string;
  created_at?: string;
  messages: ChatMessage[];
}

export interface SendMessageResponse {
  session_id: string;
  message_id: string;
  sender: string;
  content: string;
  extracted_constraints: ExtractedTripConstraints;
  itinerary?: MultiDayTripOptimizationResponse;
  persisted_itinerary_id?: string;
  replanning_diff?: ReplanningDiff;
  is_clarification: boolean;
  clarification_question?: string;
}

export interface PipelineStageTelemetry {
  stage_name: string;
  status: string;
  duration_ms: number;
  details: Record<string, any>;
}

export interface PipelineDiagnostics {
  pipeline_id: string;
  status: string;
  total_duration_ms: number;
  candidate_attractions_count: number;
  recommended_attractions_count: number;
  clusters_count: number;
  total_scheduled_count: number;
  total_deferred_count: number;
  distance_reduction_pct: number;
  stages: PipelineStageTelemetry[];
}

export interface GenerateItineraryResponse {
  trip_id: string;
  itinerary_id: string;
  version: number;
  title: string;
  destination_id: string;
  constraints: ExtractedTripConstraints;
  itinerary: MultiDayTripOptimizationResponse;
  diagnostics: PipelineDiagnostics;
  explanation: string;
}

export interface User {
  id: string;
  email: string;
  full_name: string;
}

export interface AuthState {
  user: User | null;
  token: string | null;
  isAuthenticated: boolean;
  isLoading: boolean;
}

export type IntercityTransportMode = 'car' | 'bike' | 'bus' | 'train' | 'flight' | 'boat';
export type VerificationStatus = 'VERIFIED' | 'ESTIMATED' | 'UNAVAILABLE';
export type BudgetCompatibility = 'WITHIN_BUDGET' | 'OVER_BUDGET' | 'NOT_SPECIFIED';

export interface IntercityOption {
  transport_mode: IntercityTransportMode;
  mode_name: string;
  origin: string;
  destination: string;
  is_available: boolean;
  unavailability_reason?: string;
  distance_km?: number;
  distance_type: string;
  estimated_duration_hours?: number;
  estimated_cost_per_person?: number;
  estimated_total_cost?: number;
  cost_per_km?: number;
  group_suitability_score: number;
  group_suitability_label: string;
  group_suitability_notes: string;
  vehicles_needed?: number | null;
  billing_type?: string;
  trip_type?: 'one_way' | 'round_trip' | string;
  one_way_total_cost?: number | null;
  budget_compatibility: BudgetCompatibility;
  score: number;
  rank: number;
  recommendation_reason: string;
  advantages: string[];
  limitations: string[];
  verification_status: VerificationStatus;
  data_provenance: Record<string, any>;
}

export interface IntercityRecommendationResponse {
  origin: string;
  destination: string;
  destination_id?: string;
  party_size: number;
  budget?: number;
  fastest_mode?: string;
  cheapest_mode?: string;
  best_ranked_mode?: string;
  options: IntercityOption[];
  available_count: number;
  methodology_summary: string;
}

export interface IntercityRecommendationParams {
  origin: string;
  destination: string;
  party_size?: number;
  budget?: number;
  user_preferred_mode?: string;
  trip_type?: 'one_way' | 'round_trip';
}

// ==========================================
// Phase 2: Budget-Based Accommodation Types
// ==========================================

export interface Accommodation {
  id: string;
  destination_id: string;
  name: string;
  accommodation_type: string;
  category?: string;
  description: string;
  latitude: number;
  longitude: number;
  price_per_night: number;
  currency: string;
  rating?: number | null;
  review_count?: number | null;
  room_capacity: number;
  pricing_model?: 'per_room' | 'per_bed' | string;
  price_per_bed?: number | null;
  verified_total_capacity?: number | null;
  locality?: string | null;
  address?: string | null;
  rating_original?: number | null;
  rating_scale?: number | null;
  rating_source?: string | null;
  rating_status?: string | null;
  review_count_is_floor?: boolean;
  star_classification?: number | null;
  official_website?: string | null;
  price_range_min?: number | null;
  price_range_max?: number | null;
  pricing_status?: string | null;
  coordinate_verification_status?: string | null;
  last_verified_date?: string | null;
  booking_note?: string | null;
  amenities: string[];
  image_url?: string;
  booking_url?: string;
  contact_phone?: string;
  is_verified: boolean;
  provenance: Record<string, any>;
  is_active: boolean;
}

export interface AccommodationRecommendationRequest {
  destination_id: string;
  check_in_date: string;
  check_out_date: string;
  party_size?: number;
  total_budget?: number;
  intercity_transport_cost?: number;
  accommodation_budget?: number;
  budget_tier?: string;
  category?: string;
  preferred_type?: string;
  required_amenities?: string[];
  max_price_per_night?: number;
  min_rating?: number;
  sort_by?: 'recommended' | 'price_asc' | 'price_desc' | 'rating_desc' | 'closest_center' | 'lowest_travel' | 'best_value' | string;
  within_budget_only?: boolean;
  private_rooms_only?: boolean;
  dormitories_only?: boolean;
  family_friendly?: boolean;
  trip_id?: string;
  itinerary_id?: string;
  itinerary_days?: any[];
}

export interface AccommodationRecommendationItem {
  accommodation: Accommodation;
  category?: string;
  nights: number;
  rooms_needed: number;
  price_per_night: number;
  total_cost: number;
  intercity_transport_cost?: number;
  total_accounted_cost?: number;
  budget_fit_score: number;
  remaining_budget?: number;
  remaining_budget_after_accommodation?: number;
  budget_utilization_pct?: number;
  is_within_budget: boolean;
  match_score: number;
  match_reasons: string[];
  provenance_badge: 'VERIFIED' | 'ESTIMATED' | 'UNAVAILABLE' | string;
  booking_note?: string;
  location_suitability_score?: number;
  estimated_distance_to_activity_center_km?: number;
  estimated_total_hotel_transit_km?: number;
  estimated_daily_hotel_transit_km?: number;
  estimated_trip_travel_distance_km?: number;
  location_explanation?: string;
  distance_reduction_vs_max_km?: number;
  provenance_distance_method?: string;
  road_winding_factor?: number;
  pricing_model?: 'per_room' | 'per_bed' | string;
  pricing_unit?: 'room' | 'bed' | string;
  beds_needed?: number | null;
  stay_cost_per_traveler?: number | null;
  budget_shortfall?: number | null;
  is_within_total_budget?: boolean | null;
  can_accommodate_group?: boolean | null;
  verified_total_capacity?: number | null;
  badges?: string[];
  rating_display?: string | null;
  normalized_rating_score?: number | null;
  rating_confidence?: number | null;
  has_verified_rating?: boolean;
  is_unknown_price?: boolean;
  estimated_price_range?: string | null;
  availability_disclaimer?: string;
}

export interface AccommodationBudgetContext {
  total_budget?: number;
  allocated_accommodation_budget?: number;
  intercity_transport_cost?: number;
  total_accounted_cost?: number;
  remaining_budget_after_accommodation?: number;
  included_cost_categories?: string[];
  excluded_cost_categories?: string[];
  is_estimate_complete?: boolean;
  budget_tier: string;
  selected_category?: string;
  nights: number;
  party_size: number;
  rooms_needed: number;
  standard_double_rooms_estimate?: number;
}

export interface AccommodationRecommendationResponse {
  destination_id: string;
  destination_name: string;
  check_in_date: string;
  check_out_date: string;
  nights: number;
  party_size: number;
  rooms_needed: number;
  budget_context: AccommodationBudgetContext;
  recommendations: AccommodationRecommendationItem[];
  summary: string;
  is_itinerary_aware?: boolean;
  total_itinerary_days_evaluated?: number;
  activity_center_coordinates?: { latitude: number; longitude: number };
  category_filter?: string;
  category_data_status?: string | null;
  result_status?: 'SUFFICIENT_BUDGET' | 'INSUFFICIENT_BUDGET' | 'NO_CATEGORY_MATCH' | 'NO_INVENTORY' | 'CAPACITY_LIMITED' | string;
  within_budget_count?: number;
  over_budget_count?: number;
  lowest_cost_option?: AccommodationRecommendationItem | null;
  over_budget_recommendations?: AccommodationRecommendationItem[];
  additional_budget_required?: number | null;
  suggested_revised_trip_budget?: number | null;
  availability_disclaimer?: string;
  status_message?: string | null;
}

// ==========================================
// Dynamic Group-Based Budget Estimation Types
// ==========================================

export interface BudgetTierBreakdown {
  tier_key: 'economical' | 'comfortable' | 'premium';
  label: string;
  total_estimated_budget?: number | null;
  accommodation_cost?: number | null;
  local_transport_cost: number;
  intercity_transport_cost?: number | null;
  attraction_entry_cost: number;
  meal_cost: number;
  incidental_cost: number;
  per_person_total?: number | null;
  per_person_per_day?: number | null;
  accommodation_name?: string | null;
  accommodation_id?: string | null;
  accommodation_category?: string | null;
  pricing_model: string;
  units_needed?: number | null;
  pricing_unit: string;
  local_transport_mode: string;
  local_vehicles_needed: number;
  intercity_mode?: string | null;
  is_partial: boolean;
  notes: string[];
}

export interface BudgetLineItem {
  key: string;
  label: string;
  amount?: number | null;
  status: 'verified' | 'estimated' | 'computed' | 'unknown' | 'unselected' | 'not_applicable';
  provenance_tier: string;
  is_selected: boolean;
  included_in_total: boolean;
  details: string;
  formula?: string | null;
}

export interface BudgetEstimateRequest {
  destination_id: string;
  party_size: number;
  duration_days: number;
  selected_total_budget?: number;
  start_date?: string;
  check_in_date?: string;
  check_out_date?: string;
  travel_month?: number;
  accommodation_category?: string;
  selected_accommodation_id?: string;
  preferred_transport?: string;
  origin_city?: string;
  selected_intercity_mode?: string;
  intercity_trip_type?: 'one_way' | 'round_trip';
  interests?: string[];
  include_meals?: boolean;
  include_incidentals?: boolean;
  itinerary_id?: string;
  trip_id?: string;
  itinerary_admission_cost?: number;
  itinerary_local_transit_cost?: number;
  itinerary_total_distance_km?: number;
  itinerary_unknown_fee_count?: number;
  estimate_mode?: 'pre_itinerary' | 'post_itinerary';
}

export interface BudgetEstimateResponse {
  destination_id: string;
  destination_name: string;
  estimate_mode: 'pre_itinerary' | 'post_itinerary';
  party_size: number;
  duration_days: number;
  nights: number;
  currency: string;
  minimum_estimated_budget?: number | null;
  recommended_budget?: number | null;
  premium_estimated_budget?: number | null;
  suggested_slider_maximum: number;
  suggested_slider_step: number;
  selected_total_budget?: number | null;
  budget_per_person?: number | null;
  budget_per_person_per_day?: number | null;
  estimated_accommodation_cost?: number | null;
  estimated_local_transport_cost: number;
  estimated_intercity_transport_cost?: number | null;
  estimated_attraction_entry_cost: number;
  estimated_meal_cost?: number | null;
  estimated_incidental_cost?: number | null;
  estimated_total_expenditure?: number | null;
  accommodation_is_selected: boolean;
  proposed_accommodation_cost?: number | null;
  proposed_accommodation_name?: string | null;
  proposed_rooms_needed?: number | null;
  proposed_pricing_model?: string | null;
  intercity_trip_type: 'one_way' | 'round_trip';
  intercity_is_selected: boolean;
  intercity_mode_used?: string | null;
  local_transport_mode: string;
  local_vehicles_needed: number;
  local_vehicle_capacity: number;
  local_billing_type: string;
  paid_attractions_count: number;
  free_attractions_count: number;
  unknown_fee_attractions_count: number;
  remaining_budget?: number | null;
  budget_shortfall?: number | null;
  budget_suitability: string;
  estimate_completeness: 'complete' | 'partial' | 'insufficient_data';
  missing_cost_components: string[];
  tiers: Record<string, BudgetTierBreakdown>;
  line_items: BudgetLineItem[];
  warning_message?: string | null;
  assumptions: string[];
  calculation_methodology: Record<string, any>;
  provenance_information: Record<string, any>;
}
