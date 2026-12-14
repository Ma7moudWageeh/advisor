import React, { useState } from "react";
import { cn } from "@/lib/utils";
import { useLocale } from "@/i18n/useLocale";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import Badge from "@/components/ui/Badge";
import type { StrategyRecommendResponse } from "@/api/types";
import {
  Code2,
  Copy,
  Check,
  Download,
  Terminal,
  Send,
  Cpu,
  Layers,
} from "lucide-react";

export interface AutomationQueuePanelProps {
  strategy: StrategyRecommendResponse;
  className?: string;
}

export const AutomationQueuePanel: React.FC<AutomationQueuePanelProps> = ({
  strategy,
  className,
}) => {
  const { t } = useLocale();
  const [copied, setCopied] = useState(false);
  const [activeTab, setActiveTab] = useState<"payload" | "curl_blueprint" | "curl_schedule">("payload");

  // Construct automation queue payload
  const queuePayload = {
    schema_version: "1.0-automation",
    strategy_id: strategy.strategy_id,
    generated_at: strategy.meta.generated_at,
    platform: strategy.platform,
    niche: strategy.business_niche,
    goal: strategy.campaign_goal,
    target_timezone: strategy.audience_timezone,
    format_quota_percentages: strategy.format_split,
    publishing_queue: strategy.top_windows.map((w) => ({
      slot_rank: w.rank,
      format: w.format,
      day_name: w.day_name,
      day_of_week: w.day_of_week,
      hour_local: w.hour_local,
      hour_utc: w.hour_utc,
      predicted_score: w.predicted_score,
      confidence_score: w.confidence_score,
      lift_vs_grid_mean_pct: w.lift_vs_grid_mean_pct,
      score_interval_p10_p90: [w.score_p10, w.score_p90],
    })),
    hook_conformance_rules: strategy.hook_rules.map((r) => ({
      rule_id: r.rule_id,
      feature_name: r.feature_name,
      directive: r.recommendation_text,
      delta_lift: r.delta_mean,
      ci_bounds: [r.ci_lower_95, r.ci_upper_95],
    })),
    api_endpoints: {
      generate_blueprint_url: "/api/v1/blueprint/generate",
      plan_schedule_url: "/api/v1/scheduler/plan",
      log_feedback_url: "/api/v1/feedback/log-actuals",
    },
  };

  const payloadString = JSON.stringify(queuePayload, null, 2);

  const topSlot = strategy.top_windows[0] || {
    day_of_week: 3,
    hour_local: 20,
    format: "carousel",
  };

  // Direct integration snippets
  const curlBlueprintSnippet = `curl -X POST "http://localhost:8000/api/v1/blueprint/generate" \\
  -H "Content-Type: application/json" \\
  -d '{
    "strategy_id": "${strategy.strategy_id}",
    "slot": {
      "day_of_week": ${topSlot.day_of_week},
      "hour_local": ${topSlot.hour_local},
      "format": "${topSlot.format}"
    },
    "topic": "5 actionable tactics for beginners",
    "language": "en",
    "tone": "educational"
  }'`;

  const curlSchedulerSnippet = `curl -X POST "http://localhost:8000/api/v1/scheduler/plan" \\
  -H "Content-Type: application/json" \\
  -d '{
    "strategy_id": "${strategy.strategy_id}",
    "horizon": "weekly",
    "start_date": "${new Date().toISOString().split("T")[0]}",
    "posts_per_week": 5,
    "constraints": {
      "min_gap_hours": 12,
      "max_posts_per_day": 1
    }
  }'`;

  const handleCopy = () => {
    let textToCopy = payloadString;
    if (activeTab === "curl_blueprint") textToCopy = curlBlueprintSnippet;
    if (activeTab === "curl_schedule") textToCopy = curlSchedulerSnippet;

    navigator.clipboard.writeText(textToCopy);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleDownload = () => {
    const blob = new Blob([payloadString], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `advisor-queue-${strategy.strategy_id.substring(0, 8)}.json`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  };

  return (
    <Card className={cn("bg-white rounded-2xl border border-slate-200/80 shadow-[0_4px_20px_-4px_rgba(15,23,42,0.06)] p-6 md:p-8 transition-all", className)}>
      <CardHeader className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 mb-1">
            <Code2 className="w-5 h-5 text-indigo-600" />
            <CardTitle className="text-slate-900">{t.automation.title}</CardTitle>
            <Badge variant="observed" size="sm">
              {t.automation.headlessActive}
            </Badge>
          </div>
          <CardDescription className="text-slate-500">{t.automation.subtitle}</CardDescription>
        </div>

        {/* Action Buttons: Secondary styles (no coral permitted here per 60-30-10) */}
        <div className="flex items-center gap-2 flex-wrap">
          <Button
            variant="secondary"
            size="sm"
            onClick={handleCopy}
            leftIcon={copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5 text-indigo-600" />}
          >
            {copied ? t.automation.copied : t.automation.copyJson}
          </Button>

          <Button
            variant="secondary"
            size="sm"
            onClick={handleDownload}
            leftIcon={<Download className="w-3.5 h-3.5 text-purple-600" />}
          >
            {t.automation.downloadJson}
          </Button>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        {/* Navigation Tabs */}
        <div className="flex items-center gap-2 border-b border-slate-100 pb-2 text-xs font-mono">
          <button
            type="button"
            onClick={() => setActiveTab("payload")}
            className={cn(
              "flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-colors cursor-pointer",
              activeTab === "payload"
                ? "bg-indigo-50 text-indigo-900 border border-indigo-200 font-semibold shadow-sm"
                : "text-slate-600 hover:text-slate-900 hover:bg-slate-50"
            )}
          >
            <Layers className="w-3.5 h-3.5 text-indigo-600" />
            <span>Queue Payload (.json)</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab("curl_blueprint")}
            className={cn(
              "flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-colors cursor-pointer",
              activeTab === "curl_blueprint"
                ? "bg-indigo-50 text-indigo-900 border border-indigo-200 font-semibold shadow-sm"
                : "text-slate-600 hover:text-slate-900 hover:bg-slate-50"
            )}
          >
            <Send className="w-3.5 h-3.5 text-blue-600" />
            <span>cURL: /blueprint/generate</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab("curl_schedule")}
            className={cn(
              "flex items-center gap-1.5 px-3 py-1.5 rounded-lg transition-colors cursor-pointer",
              activeTab === "curl_schedule"
                ? "bg-indigo-50 text-indigo-900 border border-indigo-200 font-semibold shadow-sm"
                : "text-slate-600 hover:text-slate-900 hover:bg-slate-50"
            )}
          >
            <Terminal className="w-3.5 h-3.5 text-purple-600" />
            <span>cURL: /scheduler/plan</span>
          </button>
        </div>

        {/* Code Viewport with JetBrains Mono */}
        <div className="relative rounded-xl bg-slate-900 border border-slate-800 p-4 font-mono text-xs overflow-x-auto custom-scrollbar max-h-[340px] shadow-inner">
          <pre className="text-slate-300 leading-relaxed whitespace-pre font-mono">
            {activeTab === "payload" && (
              <code className="text-indigo-300">{payloadString}</code>
            )}
            {activeTab === "curl_blueprint" && (
              <code className="text-blue-300">{curlBlueprintSnippet}</code>
            )}
            {activeTab === "curl_schedule" && (
              <code className="text-purple-300">{curlSchedulerSnippet}</code>
            )}
          </pre>
        </div>

        {/* Integration notice */}
        <div className="p-3.5 rounded-lg bg-indigo-50/40 border border-indigo-100 flex items-start gap-2.5 text-xs text-slate-600">
          <Cpu className="w-4 h-4 text-indigo-600 flex-shrink-0 mt-0.5" />
          <div className="leading-relaxed">
            <strong className="text-slate-900 font-semibold">ADR-01 Automation Pipeline:</strong> This payload feeds directly into
            Zapier, Make.com, Buffer, or custom CRON workers. Backend endpoints for content generation and calendar planning
            remain online and fully active in headless API mode.
          </div>
        </div>
      </CardContent>
    </Card>
  );
};

export default AutomationQueuePanel;
