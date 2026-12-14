import React, { useState } from "react";
import { useLocale } from "@/i18n/useLocale";
import { apiClient } from "@/api/client";
import type {
  StrategyRecommendRequest,
  StrategyRecommendResponse,
  PredictionRow,
} from "@/api/types";
import StrategyForm from "@/components/strategy/StrategyForm";
import TimingHeatmap from "@/components/strategy/TimingHeatmap";
import TopWindowsList from "@/components/strategy/TopWindowsList";
import FormatSplitDonut from "@/components/strategy/FormatSplitDonut";
import ImportanceBars from "@/components/strategy/ImportanceBars";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { cn } from "@/lib/utils";
import { ArrowRight, Sparkles, Calendar, Clock, AlertCircle } from "lucide-react";

export interface StrategyPageProps {
  onProceedToBlueprint?: (strategyId: string, slot: PredictionRow) => void;
  onGenerateContentPlan?: (strategy: StrategyRecommendResponse) => void;
  onStrategyGenerated?: (strategy: StrategyRecommendResponse) => void;
  initialStrategy?: StrategyRecommendResponse | null;
  className?: string;
}

// Clean fallback sample plan when previewing offline
export const FALLBACK_STRATEGY: StrategyRecommendResponse = {
  strategy_id: "sample-weekly-plan",
  platform: "instagram",
  business_niche: "ecommerce",
  campaign_goal: "engagement_saves",
  follower_count_used: 12500,
  audience_timezone: "Africa/Cairo",
  top_windows: [
    {
      rank: 1,
      day_of_week: 3,
      day_name: "Thursday",
      hour_local: 20,
      hour_utc: 18,
      format: "carousel",
      predicted_score: 0.84,
      score_p10: 0.65,
      score_p90: 0.96,
      confidence_score: 0.82,
      lift_vs_grid_mean_pct: 38.5,
    },
    {
      rank: 2,
      day_of_week: 6,
      day_name: "Sunday",
      hour_local: 19,
      hour_utc: 17,
      format: "reel",
      predicted_score: 0.79,
      score_p10: 0.58,
      score_p90: 0.91,
      confidence_score: 0.76,
      lift_vs_grid_mean_pct: 29.8,
    },
    {
      rank: 3,
      day_of_week: 1,
      day_name: "Tuesday",
      hour_local: 21,
      hour_utc: 19,
      format: "carousel",
      predicted_score: 0.75,
      score_p10: 0.54,
      score_p90: 0.88,
      confidence_score: 0.68,
      lift_vs_grid_mean_pct: 23.4,
    },
    {
      rank: 4,
      day_of_week: 5,
      day_name: "Saturday",
      hour_local: 11,
      hour_utc: 9,
      format: "reel",
      predicted_score: 0.72,
      score_p10: 0.51,
      score_p90: 0.85,
      confidence_score: 0.62,
      lift_vs_grid_mean_pct: 18.2,
    },
    {
      rank: 5,
      day_of_week: 0,
      day_name: "Monday",
      hour_local: 12,
      hour_utc: 10,
      format: "static",
      predicted_score: 0.68,
      score_p10: 0.48,
      score_p90: 0.82,
      confidence_score: 0.55,
      lift_vs_grid_mean_pct: 12.0,
    },
  ],
  format_split: {
    reel: 0.45,
    carousel: 0.4,
    static: 0.15,
  },
  feature_importance_families: {
    timing: 0.38,
    format: 0.28,
    hook: 0.18,
    niche: 0.11,
    hashtags: 0.05,
  },
  hook_rules: [
    {
      rule_id: "rule_number_save",
      feature_name: "hook_has_number",
      direction: "positive",
      delta_mean: 0.24,
      ci_lower_95: 0.11,
      ci_upper_95: 0.37,
      recommendation_text: "Open with a clear number (e.g. '3 quick tips')",
      badge: "Opening Hook",
    },
  ],
  data_provenance: {
    observed_training_share: 0.54,
    calibrated_training_share: 0.46,
    calibration_sources: [],
    warnings: [],
  },
  meta: {
    request_id: "sample-plan",
    model_version: "active",
    feature_schema_hash: "active",
    generated_at: new Date().toISOString(),
  },
};

export function generateFullCandidateGrid(topWindows: PredictionRow[]): PredictionRow[] {
  const formats: Array<"reel" | "carousel" | "static"> = ["reel", "carousel", "static"];
  const grid: PredictionRow[] = [];
  const dayNames = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

  const topMap = new Map<string, PredictionRow>();
  topWindows.forEach((tw) => {
    topMap.set(`${tw.day_of_week}_${tw.hour_local}_${tw.format}`, tw);
  });

  // Keep synthetic background filler strictly below real top-window scores
  const minTopScore =
    topWindows.length > 0
      ? Math.min(...topWindows.map((w) => w.predicted_score))
      : 0.7;
  const maxFillerScore = Math.max(0.15, minTopScore - 0.04);
  const minFillerScore = Math.max(0.05, maxFillerScore * 0.25);

  let rankCounter = topWindows.length + 1;

  for (let dow = 0; dow < 7; dow++) {
    for (let hour = 0; hour < 24; hour++) {
      for (const fmt of formats) {
        const key = `${dow}_${hour}_${fmt}`;
        if (topMap.has(key)) {
          grid.push(topMap.get(key)!);
        } else {
          const normHour = (Math.sin((hour / 24) * 2 * Math.PI - 1.5) + 1) / 2;
          const weekendBoost = dow >= 5 ? 0.12 : 0.0;
          const tNorm = Math.min(1, normHour * 0.85 + weekendBoost);
          const score = minFillerScore + tNorm * (maxFillerScore - minFillerScore);

          grid.push({
            rank: rankCounter++,
            day_of_week: dow,
            day_name: dayNames[dow],
            hour_local: hour,
            hour_utc: (hour - 2 + 24) % 24,
            format: fmt,
            predicted_score: parseFloat(score.toFixed(2)),
            score_p10: parseFloat((score - 0.2).toFixed(2)),
            score_p90: parseFloat((score + 0.2).toFixed(2)),
            confidence_score: 0.5,
            lift_vs_grid_mean_pct: parseFloat((((score - 0.4) / 0.4) * 100).toFixed(1)),
          });
        }
      }
    }
  }

  return grid.sort((a, b) => a.rank - b.rank);
}

export const StrategyPage: React.FC<StrategyPageProps> = ({
  onGenerateContentPlan,
  onStrategyGenerated,
  initialStrategy = null,
  className,
}) => {
  const { dir, t } = useLocale();

  const [isLoading, setIsLoading] = useState(false);
  const [strategy, setStrategy] = useState<StrategyRecommendResponse | null>(initialStrategy);
  const [grid, setGrid] = useState<PredictionRow[]>(() =>
    initialStrategy ? generateFullCandidateGrid(initialStrategy.top_windows) : []
  );
  const [selectedSlot, setSelectedSlot] = useState<PredictionRow | null>(
    () => initialStrategy?.top_windows[0] || null
  );
  const [connectionWarning, setConnectionWarning] = useState<string | null>(null);

  const handleGenerate = async (payload: StrategyRecommendRequest) => {
    setIsLoading(true);
    setConnectionWarning(null);

    try {
      const response = await apiClient.recommendStrategy(payload);
      setStrategy(response);
      onStrategyGenerated?.(response);
      setSelectedSlot(response.top_windows[0] || null);

      try {
        const gridRes = await apiClient.getStrategyGrid(response.strategy_id);
        if (gridRes.grid && gridRes.grid.length > 0) {
          setGrid(gridRes.grid);
        } else {
          setGrid(generateFullCandidateGrid(response.top_windows));
        }
      } catch {
        setGrid(generateFullCandidateGrid(response.top_windows));
      }
    } catch {
      setConnectionWarning(t.common.connectionError);
      const sampleStrategy: StrategyRecommendResponse = {
        ...FALLBACK_STRATEGY,
        platform: payload.platform,
        business_niche: payload.business_niche,
        campaign_goal: payload.campaign_goal,
        follower_count_used: payload.follower_count || 10000,
        audience_timezone: payload.audience_timezone || "Africa/Cairo",
      };
      setStrategy(sampleStrategy);
      onStrategyGenerated?.(sampleStrategy);
      setSelectedSlot(sampleStrategy.top_windows[0]);
      setGrid(generateFullCandidateGrid(sampleStrategy.top_windows));
    } finally {
      setIsLoading(false);
    }
  };

  const handleLoadSample = () => {
    setConnectionWarning(null);
    setStrategy(FALLBACK_STRATEGY);
    onStrategyGenerated?.(FALLBACK_STRATEGY);
    setSelectedSlot(FALLBACK_STRATEGY.top_windows[0]);
    setGrid(generateFullCandidateGrid(FALLBACK_STRATEGY.top_windows));
  };

  return (
    <div className={cn("space-y-8", className)}>
      {/* Polite Human-Friendly Connection Notice (only on error) */}
      {connectionWarning && (
        <div className="p-4 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm flex items-center gap-2.5">
          <AlertCircle className="w-4 h-4 flex-shrink-0 text-amber-600" />
          <span>{connectionWarning}</span>
        </div>
      )}

      {/* 1. Clean Setup Form */}
      <StrategyForm
        onSubmit={handleGenerate}
        isLoading={isLoading}
        initialValues={{
          platform: strategy?.platform || "instagram",
          business_niche: strategy?.business_niche || "ecommerce",
          campaign_goal: strategy?.campaign_goal || "engagement_saves",
          follower_count: strategy?.follower_count_used || 12500,
          audience_timezone: strategy?.audience_timezone || "Africa/Cairo",
        }}
      />

      {/* Empty State */}
      {!isLoading && !strategy && (
        <Card className="p-10 sm:p-12 text-center space-y-5">
          <div className="w-14 h-14 rounded-2xl bg-gradient-to-br from-blue-50 via-indigo-50 to-purple-50 border border-indigo-100 flex items-center justify-center mx-auto text-indigo-600">
            <Clock className="w-7 h-7" />
          </div>

          <div className="max-w-md mx-auto space-y-2">
            <h2 className="font-heading font-extrabold text-xl text-slate-900">
              {t.strategy.emptyTitle}
            </h2>
            <p className="text-sm text-slate-500 leading-relaxed">{t.strategy.emptySubtitle}</p>
          </div>

          <div className="pt-1">
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<Sparkles className="w-4 h-4 text-indigo-600" />}
              onClick={handleLoadSample}
            >
              {t.strategy.trySamplePlan}
            </Button>
          </div>
        </Card>
      )}

      {/* Calm Loading Skeleton */}
      {isLoading && (
        <div className="space-y-6 animate-pulse">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="h-80 rounded-2xl bg-white border border-slate-200/80" />
            <div className="h-80 rounded-2xl bg-white border border-slate-200/80" />
          </div>
          <div className="h-64 rounded-2xl bg-white border border-slate-200/80" />
        </div>
      )}

      {/* Human-Friendly Results Dashboard */}
      {!isLoading && strategy && (
        <div className="space-y-8">
          {/* Row 1: Top 5 Best Times + Recommended Format Mix */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <TopWindowsList
              topWindows={strategy.top_windows}
              selectedSlot={selectedSlot}
              onSelectSlot={setSelectedSlot}
            />
            <FormatSplitDonut formatSplit={strategy.format_split} />
          </div>

          {/* Row 2: Weekly Activity Heatmap */}
          <TimingHeatmap
            grid={grid}
            selectedSlot={selectedSlot}
            onSelectSlot={setSelectedSlot}
          />

          {/* Row 3: What Matters Most */}
          <ImportanceBars importanceFamilies={strategy.feature_importance_families} />

          {/* Inviting Primary CTA Card into Step 2: Content Ideas */}
          {onGenerateContentPlan && (
            <Card className="p-6 sm:p-8 bg-gradient-to-r from-indigo-50/60 via-white to-purple-50/50 border border-indigo-200/80">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-5">
                <div className="space-y-1.5 max-w-xl">
                  <div className="inline-flex items-center gap-2 text-indigo-700 font-heading font-bold text-base sm:text-lg">
                    <Calendar className="w-5 h-5" />
                    <span>{t.strategy.nextStepTitle}</span>
                  </div>
                  <p className="text-sm text-slate-600 leading-relaxed">
                    {t.strategy.nextStepSubtitle}
                  </p>
                </div>

                <Button
                  variant="primary"
                  size="lg"
                  onClick={() => onGenerateContentPlan(strategy)}
                  leftIcon={<Sparkles className="w-4 h-4" />}
                  rightIcon={<ArrowRight className={cn("w-4 h-4", dir === "rtl" && "rotate-180")} />}
                  className="w-full sm:w-auto flex-shrink-0"
                >
                  {t.strategy.writePostsCta}
                </Button>
              </div>
            </Card>
          )}
        </div>
      )}
    </div>
  );
};

export default StrategyPage;
