/**
 * AdVisor: Typed API Client
 * Connects frontend UI to FastAPI backend v1 endpoints.
 */
import type {
  HealthResponse,
  LLMStatusResponse,
  ModelInfoResponse,
  StrategyRecommendRequest,
  StrategyRecommendResponse,
  PredictionRow,
  BlueprintGenerateRequest,
  BlueprintGenerateResponse,
  SchedulePlanRequest,
  SchedulePlanResponse,
  FeedbackLogRequest,
  FeedbackLogResponse,
  ResidualsResponse,
  ContentPlanGenerateRequest,
  ContentPlanResponse,
  ContentPlanPost,
  PostUpdateRequest,
  PostRegenerateRequest,
  CalendarScheduleRequest,
  CalendarScheduleResponse,
  CalendarPostsResponse,
  AutomationQueueResponse,
} from "./types";

export class ApiClientError extends Error {
  code: string;
  details?: Record<string, unknown> | null;
  status: number;

  constructor(message: string, status: number, code: string = "API_ERROR", details?: Record<string, unknown> | null) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export class AdVisorApiClient {
  private baseUrl: string;

  constructor(baseUrl?: string) {
    const envApiUrl =
      typeof import.meta !== "undefined" ? import.meta.env?.VITE_API_URL : undefined;
    this.baseUrl =
      baseUrl !== undefined
        ? baseUrl
        : envApiUrl !== undefined
        ? envApiUrl
        : "http://localhost:8000";
  }

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const url = `${this.baseUrl}${endpoint}`;
    const headers = new Headers(options.headers || {});
    if (!headers.has("Content-Type") && options.body && typeof options.body === "string") {
      headers.set("Content-Type", "application/json");
    }

    const response = await fetch(url, {
      ...options,
      headers,
    });

    if (!response.ok) {
      let errorData: any = {};
      try {
        errorData = await response.json();
      } catch {
        errorData = { error: { message: response.statusText, code: "HTTP_ERROR" } };
      }

      const err = errorData?.error || {};
      throw new ApiClientError(
        err.message || `Request failed with status ${response.status}`,
        response.status,
        err.code || `HTTP_${response.status}`,
        err.details
      );
    }

    return response.json() as Promise<T>;
  }

  // Health & Model Telemetry
  async getHealth(): Promise<HealthResponse> {
    const raw = await this.request<HealthResponse>("/api/v1/health");
    return {
      ...raw,
      models_loaded: raw.models_loaded ?? raw.status === "ok",
    };
  }

  async getLlmStatus(): Promise<LLMStatusResponse> {
    return this.request<LLMStatusResponse>("/api/v1/llm/status");
  }

  async getModelInfo(): Promise<ModelInfoResponse> {
    const raw = await this.request<ModelInfoResponse>("/api/v1/model-info");
    return {
      ...raw,
      active_version: raw.active_version || raw.model_version || "v20261101_220213_3ff3cb",
      grid_size: raw.grid_size || raw.candidate_grid_size || 504,
    };
  }

  // Strategy Recommendations (normalizes backend OpenAPI schema into frontend StrategyRecommendResponse)
  private normalizeStrategyResponse(raw: any): StrategyRecommendResponse {
    if (Array.isArray(raw?.top_windows) && raw?.feature_importance_families) {
      return raw as StrategyRecommendResponse;
    }

    const inputs = raw?.inputs_echo || {};
    const windows = Array.isArray(raw?.optimal_windows)
      ? raw.optimal_windows.map((w: any) => ({
          rank: w.rank,
          day_of_week: w.day_of_week,
          day_name: w.day_name,
          hour_local: w.hour_local,
          hour_utc: w.hour_utc,
          format: w.recommended_format || w.format || "reel",
          predicted_score: w.predicted_score,
          score_p10: w.score_p10,
          score_p90: w.score_p90,
          confidence_score: w.confidence_score,
          lift_vs_grid_mean_pct: w.lift_vs_grid_mean_pct,
        }))
      : [];

    const fs = raw?.format_split || {};
    const fi = raw?.feature_family_importance || {};
    const hookRules = Array.isArray(raw?.hook_rules)
      ? raw.hook_rules.map((r: any) => ({
          rule_id: r.rule_id,
          feature_name: r.feature_name || r.feature || "hook_feature",
          direction: r.direction || "positive",
          delta_mean: r.delta_mean ?? r.mean_shap_effect ?? 0,
          ci_lower_95: r.ci_lower_95 ?? (Array.isArray(r.ci95) ? r.ci95[0] : 0),
          ci_upper_95: r.ci_upper_95 ?? (Array.isArray(r.ci95) ? r.ci95[1] : 0),
          recommendation_text: r.recommendation_text || r.text || "",
          badge: r.badge || "3-Second Hook",
        }))
      : [];

    const prov = raw?.data_provenance || {};
    const warnings = Array.isArray(raw?.warnings)
      ? raw.warnings.map((w: any) => (typeof w === "string" ? w : w.message || w.code))
      : [];

    return {
      strategy_id: raw.strategy_id,
      platform: inputs.platform || raw.platform || "instagram",
      business_niche: inputs.business_niche || raw.business_niche || "ecommerce",
      campaign_goal: inputs.campaign_goal || raw.campaign_goal || "engagement_saves",
      follower_count_used: inputs.follower_count ?? raw.follower_count_used ?? 10000,
      audience_timezone: inputs.audience_timezone || raw.audience_timezone || "Africa/Cairo",
      top_windows: windows,
      format_split: {
        reel: Number(fs.reel ?? 0.4),
        carousel: Number(fs.carousel ?? 0.35),
        static: Number(fs.static ?? 0.25),
      },
      feature_importance_families: {
        timing: Number(fi.timing ?? 0.2),
        format: Number(fi.format ?? 0.2),
        hook: Number(fi.hook ?? 0.2),
        hashtags: Number(fi.hashtags ?? 0.2),
        niche: Number(fi.niche ?? 0.2),
      },
      hook_rules: hookRules,
      data_provenance: {
        observed_training_share: Number(prov.observed_training_share ?? prov.observed_share ?? 0.78),
        calibrated_training_share: Number(prov.calibrated_training_share ?? prov.calibrated_share ?? 0.22),
        calibration_sources: prov.calibration_sources || ["Tier A Instagram Insights", "Tier B TikTok", "Tier C Public IG"],
        warnings: prov.warnings || warnings,
      },
      meta: raw.meta,
    };
  }

  async recommendStrategy(payload: StrategyRecommendRequest): Promise<StrategyRecommendResponse> {
    const raw = await this.request<any>("/api/v1/strategy/recommend", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return this.normalizeStrategyResponse(raw);
  }

  async getStrategy(strategyId: string): Promise<StrategyRecommendResponse> {
    const raw = await this.request<any>(`/api/v1/strategy/${strategyId}`);
    return this.normalizeStrategyResponse(raw);
  }

  async getStrategyGrid(strategyId: string): Promise<{ strategy_id: string; total_candidates: number; grid: PredictionRow[] }> {
    const raw = await this.request<any>(`/api/v1/strategy/${strategyId}/grid`);
    const dayNames = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
    const sourceRows: any[] = Array.isArray(raw?.grid)
      ? raw.grid
      : Array.isArray(raw?.candidates)
      ? raw.candidates
      : [];

    const normalizedGrid: PredictionRow[] = sourceRows.map((row: any, idx: number) => {
      const dow = Number(row.day_of_week ?? 0) % 7;
      const hour = Number(row.hour_local ?? 0) % 24;
      return {
        rank: row.rank ?? idx + 1,
        day_of_week: dow,
        day_name: row.day_name || dayNames[dow],
        hour_local: hour,
        hour_utc: row.hour_utc ?? (hour - 2 + 24) % 24,
        format: row.format || row.recommended_format || "reel",
        predicted_score: Number(row.predicted_score ?? 0),
        score_p10: Number(row.score_p10 ?? 0),
        score_p90: Number(row.score_p90 ?? 0),
        confidence_score: Number(row.confidence_score ?? 0.5),
        lift_vs_grid_mean_pct: Number(row.lift_vs_grid_mean_pct ?? 0),
      };
    });

    return {
      strategy_id: raw?.strategy_id || strategyId,
      total_candidates: raw?.total_candidates ?? normalizedGrid.length,
      grid: normalizedGrid,
    };
  }

  // AI Content Director & Weekly Content Plans (Groq-backed)
  async generateContentPlan(payload: ContentPlanGenerateRequest): Promise<ContentPlanResponse> {
    return this.request<ContentPlanResponse>("/api/v1/content-plan/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async getLatestContentPlan(): Promise<ContentPlanResponse | null> {
    return this.request<ContentPlanResponse | null>("/api/v1/content-plan/latest");
  }

  async updateContentPlanPost(postId: string, payload: PostUpdateRequest): Promise<ContentPlanPost> {
    return this.request<ContentPlanPost>(`/api/v1/content-plan/posts/${postId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  }

  async regenerateContentPlanPost(
    postId: string,
    payload: PostRegenerateRequest = {}
  ): Promise<ContentPlanPost> {
    return this.request<ContentPlanPost>(`/api/v1/content-plan/posts/${postId}/regenerate`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  // Interactive Content Calendar & Multi-Platform Queue
  async scheduleCalendar(payload: CalendarScheduleRequest): Promise<CalendarScheduleResponse> {
    return this.request<CalendarScheduleResponse>("/api/v1/calendar/schedule", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async getCalendarPosts(planId?: string): Promise<CalendarPostsResponse> {
    const qs = planId ? `?plan_id=${encodeURIComponent(planId)}` : "";
    return this.request<CalendarPostsResponse>(`/api/v1/calendar/posts${qs}`);
  }

  async getAutomationQueue(planId?: string): Promise<AutomationQueueResponse> {
    const qs = planId ? `?plan_id=${encodeURIComponent(planId)}` : "";
    return this.request<AutomationQueueResponse>(`/api/v1/automation/queue${qs}`);
  }

  // Content Blueprints
  async generateBlueprint(payload: BlueprintGenerateRequest): Promise<BlueprintGenerateResponse> {
    return this.request<BlueprintGenerateResponse>("/api/v1/blueprint/generate", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async getBlueprint(blueprintId: string): Promise<BlueprintGenerateResponse> {
    return this.request<BlueprintGenerateResponse>(`/api/v1/blueprint/${blueprintId}`);
  }

  // Scheduling & Calendar
  async planSchedule(payload: SchedulePlanRequest): Promise<SchedulePlanResponse> {
    return this.request<SchedulePlanResponse>("/api/v1/scheduler/plan", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async getSchedule(scheduleId: string): Promise<SchedulePlanResponse> {
    return this.request<SchedulePlanResponse>(`/api/v1/scheduler/${scheduleId}`);
  }

  getExportIcsUrl(scheduleId: string): string {
    return `${this.baseUrl}/api/v1/scheduler/${scheduleId}/export.ics`;
  }

  // Feedback & Residual Tracking
  async logFeedback(payload: FeedbackLogRequest, idempotencyKey: string): Promise<FeedbackLogResponse> {
    return this.request<FeedbackLogResponse>("/api/v1/feedback/log-actuals", {
      method: "POST",
      headers: {
        "Idempotency-Key": idempotencyKey,
      },
      body: JSON.stringify(payload),
    });
  }

  async getStrategyResiduals(strategyId: string): Promise<{ strategy_id: string; residuals: ResidualsResponse[] }> {
    return this.request<{ strategy_id: string; residuals: ResidualsResponse[] }>(
      `/api/v1/feedback/strategy/${strategyId}/residuals`
    );
  }
}

export const apiClient = new AdVisorApiClient();
export default apiClient;
