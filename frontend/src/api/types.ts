/**
 * AdVisor — Typed API Schemas & Contracts
 * Synchronized with backend OpenAPI schemas (P1, P3, P5, P6 compliance)
 */

export type PlatformType = "instagram" | "tiktok";
export type BusinessNiche = "ecommerce" | "b2b_saas" | "fitness" | "creators";
export type CampaignGoal = "reach_discovery" | "engagement_saves" | "audience_loyalty";
export type FormatType = "reel" | "carousel" | "static";

export interface MetaResponse {
  request_id: string;
  model_version: string;
  feature_schema_hash: string;
  generated_at: string;
}

export interface ErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown> | null;
  };
  meta: MetaResponse;
}

// ================= Strategy Recommend =================

export interface StrategyRecommendRequest {
  platform: PlatformType;
  business_niche: BusinessNiche;
  campaign_goal: CampaignGoal;
  follower_count?: number;
  audience_timezone?: string;
  draft_hook?: string | null;
  draft_caption?: string | null;
}

export interface PredictionRow {
  rank: number;
  day_of_week: number;
  day_name: string;
  hour_local: number;
  hour_utc: number;
  format: FormatType;
  predicted_score: number;
  score_p10: number;
  score_p90: number;
  confidence_score: number;
  lift_vs_grid_mean_pct: number;
  confidence_capped?: boolean;
}

export interface FormatSplitItem {
  format: FormatType;
  percentage: number;
  target_posts_per_week: number;
}

export interface FeatureImportanceItem {
  feature_name: string;
  family: "timing" | "format" | "hook" | "hashtags" | "niche";
  importance_score: number;
  direction?: string | null;
}

export interface HookRuleItem {
  rule_id: string;
  feature_name: string;
  direction: string;
  threshold?: number | null;
  delta_mean: number;
  ci_lower_95: number;
  ci_upper_95: number;
  recommendation_text: string;
  badge?: string;
}

export interface ProvenanceResponse {
  observed_training_share: number;
  calibrated_training_share: number;
  calibration_sources: string[];
  warnings: string[];
}

export interface StrategyRecommendResponse {
  strategy_id: string;
  platform: PlatformType;
  business_niche: BusinessNiche;
  campaign_goal: CampaignGoal;
  follower_count_used: number;
  audience_timezone: string;
  top_windows: PredictionRow[];
  format_split: Record<FormatType, number>;
  feature_importance_families: Record<string, number>;
  hook_rules: HookRuleItem[];
  data_provenance: ProvenanceResponse;
  meta: MetaResponse;
}

// ================= Blueprint Generation =================

export interface BlueprintGenerateRequest {
  strategy_id: string;
  slot: {
    day_of_week: number;
    hour_local: number;
    format: FormatType;
  };
  topic: string;
  language: "en" | "ar";
  tone: "educational" | "inspirational" | "playful" | "direct" | "premium";
}

export interface BlueprintContent {
  post_objective: {
    statement: string;
    primary_metric: string;
  };
  hook_3s: {
    text: string;
    char_count: number;
    word_count: number;
    features: {
      hook_has_number: number;
      hook_has_question: number;
      hook_has_exclamation: number;
    };
    badge: string;
  };
  visual_body_pacing: Array<{
    index: number;
    kind: "scene" | "slide" | "image";
    label: string;
    on_screen_text: string;
    visual_direction: string;
    duration_s?: number | null;
  }>;
  cta: {
    type: string;
    text: string;
    placement: string;
  };
  caption: string;
  hashtags: string[];
}

export interface MlRescore {
  draft_predicted_score: number;
  baseline_predicted_score: number;
  beats_baseline: boolean;
}

export interface ValidationSummary {
  numeric_guard_passed: boolean;
  hook_rules_passed: string[];
  hook_rules_failed: string[];
  cta_type_matches_goal: boolean;
  attempts: number;
  used_fallback_template: boolean;
}

export interface BlueprintGenerateResponse {
  blueprint_id: string;
  strategy_id: string;
  format: FormatType;
  goal: CampaignGoal;
  blueprint: BlueprintContent;
  ml_rescore: MlRescore;
  validation: ValidationSummary;
  meta: MetaResponse;
}

// ================= Scheduler Plan =================

export interface ScheduleConstraints {
  min_gap_hours?: number;
  max_posts_per_day?: number;
  blackout_dates?: string[];
  allowed_days?: number[];
}

export interface SchedulePlanRequest {
  strategy_id: string;
  horizon: "weekly" | "monthly";
  start_date: string;
  posts_per_week: number;
  blueprint_ids?: string[];
  constraints?: ScheduleConstraints;
}

export interface ScheduledSlotResponse {
  slot_id: string;
  scheduled_at_utc: string;
  scheduled_at_local: string;
  day_of_week: number;
  hour_local: number;
  format: FormatType;
  predicted_score: number;
  blueprint_id?: string | null;
  status: "draft" | "ready" | "published";
}

export interface ScheduleSummaryResponse {
  total_slots: number;
  format_counts: Record<string, number>;
  mean_predicted_score: number;
  horizon: string;
  posts_per_week: number;
}

export interface SchedulePlanResponse {
  schedule_id: string;
  strategy_id: string;
  horizon: string;
  start_date: string;
  slots: ScheduledSlotResponse[];
  summary: ScheduleSummaryResponse;
  unfilled_slots: Array<{
    slot_id: string;
    format: FormatType;
    scheduled_at_local: string;
    reason: string;
  }>;
  meta: MetaResponse;
}

// ================= Feedback Logging =================

export interface ActualMetrics {
  follower_count_at_publish: number;
  reach?: number | null;
  views?: number | null;
  likes: number;
  comments: number;
  shares: number;
  saves?: number | null;
}

export interface FeedbackLogRequest {
  strategy_id: string;
  slot_id: string;
  blueprint_id?: string | null;
  platform: PlatformType;
  published_at: string;
  actuals: ActualMetrics;
  actuals_source?: "manual" | "csv_import" | "api_import";
  observed_at: string;
}

export interface ActualScoresResponse {
  S_reach?: number | null;
  S_save?: number | null;
  S_loyalty: number;
}

export interface ResidualsResponse {
  primary_objective: string;
  actual_normalized: number;
  predicted_normalized: number;
  residual: number;
  within_p10_p90: boolean;
}

export interface AccountRollupResponse {
  n_logged_posts: number;
  mean_residual: number;
  residual_std: number;
}

export interface TrainingEligibilityResponse {
  eligible_for_phase4_residual_learning: boolean;
  reasons: string[];
}

export interface FeedbackLogResponse {
  feedback_id: string;
  strategy_id: string;
  slot_id: string;
  maturity_hours: number;
  actual_scores: ActualScoresResponse;
  predicted_scores: {
    primary_objective: string;
    predicted_score_normalized: number;
  };
  residuals: ResidualsResponse;
  account_rollup: AccountRollupResponse;
  training_eligibility: TrainingEligibilityResponse;
  meta: MetaResponse;
}

// ================= Health & Telemetry =================

export interface HealthResponse {
  status: string;
  timestamp: string;
  database?: string;
  llm_ready?: boolean;
  version?: string;
  environment?: string;
  models_loaded?: boolean;
}

export interface LLMStatusResponse {
  configured: boolean;
  reachable: boolean;
  base_url: string;
  model: string;
  error: string | null;
}

export interface ModelInfoResponse {
  active_version?: string;
  model_version?: string;
  feature_schema_hash: string;
  feature_count?: number;
  features?: string[];
  grid_size?: number;
  candidate_grid_size?: number;
  objectives?: string[];
  bagging_k?: number;
  created_at?: string | null;
}

// ================= AI Content Studio & Interactive Calendar =================

export type PostPlatform = "instagram" | "tiktok" | "both";
export type PostStatus = "draft" | "edited" | "approved" | "scheduled" | "published_queued";
export type ContentLanguage = "en" | "ar";

export interface ContentPlanPost {
  id: string;
  plan_id: string;
  platform: PostPlatform;
  format: FormatType;
  day_of_week: number;
  day_name: string;
  time_slot: string;
  scheduled_at: string;
  objective: string;
  hook_3s: string;
  visual_body: string;
  cta: string;
  caption: string;
  hashtags: string[];
  status: PostStatus;
  ml_confidence_score: number;
  rationale: string;
  created_at: string;
  updated_at: string;
}

export interface ContentPlanResponse {
  plan_id: string;
  strategy_id: string | null;
  platform: PlatformType;
  business_niche: string;
  campaign_goal: string;
  audience_timezone: string;
  language: ContentLanguage;
  brand_brief: string | null;
  generation_source: "groq" | "fallback" | string;
  llm_model: string | null;
  created_at: string;
  updated_at: string;
  posts: ContentPlanPost[];
}

export interface ContentPlanGenerateRequest {
  strategy_id?: string | null;
  platform: PlatformType;
  business_niche: string;
  campaign_goal: string;
  audience_timezone: string;
  top_windows: PredictionRow[];
  format_split: Record<FormatType, number>;
  feature_importance_families?: Record<string, number>;
  hook_rules?: HookRuleItem[];
  brand_brief?: string | null;
  language: ContentLanguage;
  num_posts?: number;
}

export interface PostUpdateRequest {
  platform?: PostPlatform;
  format?: FormatType;
  day_of_week?: number;
  time_slot?: string;
  scheduled_at?: string;
  objective?: string;
  hook_3s?: string;
  visual_body?: string;
  cta?: string;
  caption?: string;
  hashtags?: string[];
  status?: PostStatus;
}

export interface PostRegenerateRequest {
  instruction?: string;
  language?: ContentLanguage;
}

export interface CalendarScheduleRequest {
  plan_id?: string | null;
  post_ids?: string[];
  approve_all?: boolean;
  queue_status?: "scheduled" | "published_queued";
}

export interface CalendarScheduleResponse {
  plan_id: string;
  scheduled_count: number;
  posts: ContentPlanPost[];
}

export interface CalendarPostsResponse {
  plan_id: string | null;
  total: number;
  posts: ContentPlanPost[];
}

export interface AutomationQueueItem {
  queue_item_id: string;
  post_id: string;
  plan_id: string;
  target_platform: PlatformType;
  cross_posted: boolean;
  format: FormatType;
  day_of_week: number;
  day_name: string;
  time_slot: string;
  scheduled_at: string;
  status: PostStatus;
  ml_confidence_score: number;
  rationale: string;
  blueprint: {
    objective: string;
    hook_3s: string;
    visual_body: string;
    cta: string;
    caption: string;
    hashtags: string[];
  };
}

export interface AutomationQueueResponse {
  schema_version: string;
  generated_at: string;
  plan_id: string | null;
  total_queued: number;
  platforms: PlatformType[];
  queue: AutomationQueueItem[];
}
