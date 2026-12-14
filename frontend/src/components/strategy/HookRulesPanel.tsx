import React from "react";
import { cn } from "@/lib/utils";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/Card";
import HookBadge from "@/components/brand/HookBadge";
import type { HookRuleItem } from "@/api/types";
import { CheckCircle2, TrendingUp, Info } from "lucide-react";

export interface HookRulesPanelProps {
  hookRules: HookRuleItem[];
  className?: string;
}

export const HookRulesPanel: React.FC<HookRulesPanelProps> = ({
  hookRules,
  className,
}) => {
  return (
    <Card className={cn("bg-white rounded-2xl border border-slate-200/80 shadow-[0_4px_20px_-4px_rgba(15,23,42,0.06)] p-6 md:p-8 transition-all", className)}>
      <CardHeader>
        <div>
          <CardTitle className="flex items-center gap-2 text-slate-900">
            <HookBadge size="sm" />
            <span>Data-Backed Hook Architecture</span>
          </CardTitle>
          <CardDescription className="text-slate-500">
            Linguistic rules derived via LightGBM partial effects and gated by 95% bootstrap confidence intervals.
          </CardDescription>
        </div>
      </CardHeader>

      <CardContent className="space-y-3">
        {hookRules.length === 0 ? (
          <div className="p-4 rounded-xl bg-slate-50 border border-slate-200 text-center text-xs text-slate-500">
            No hook rules exceeded statistical gating threshold (n ≥ 30, CI excluding zero).
          </div>
        ) : (
          hookRules.map((rule) => {
            const liftPct = (rule.delta_mean * 100).toFixed(1);
            const isPositive = rule.delta_mean >= 0;

            return (
              <div
                key={rule.rule_id}
                className="p-4 rounded-xl bg-slate-50/70 border border-slate-200 hover:border-indigo-300 transition-all space-y-2 shadow-sm"
              >
                <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <CheckCircle2 className="w-4 h-4 text-emerald-600 flex-shrink-0" />
                    <span className="font-heading font-bold text-sm text-slate-900">
                      {rule.recommendation_text}
                    </span>
                  </div>

                  <div className="flex items-center gap-2 font-mono text-xs">
                    <span
                      className={cn(
                        "font-bold px-2 py-0.5 rounded",
                        isPositive
                          ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                          : "bg-amber-50 text-amber-700 border border-amber-200"
                      )}
                    >
                      <TrendingUp className="w-3 h-3 inline me-1" />
                      {isPositive ? `+${liftPct}%` : `${liftPct}%`} lift
                    </span>
                  </div>
                </div>

                <div className="flex items-center justify-between text-[11px] font-mono text-slate-500 border-t border-slate-200/80 pt-2">
                  <span>
                    Rule Feature: <code className="text-indigo-600 font-semibold">{rule.feature_name}</code>
                  </span>
                  <span>
                    95% Bootstrap CI: [{rule.ci_lower_95.toFixed(3)}, {rule.ci_upper_95.toFixed(3)}]
                  </span>
                </div>
              </div>
            );
          })
        )}

        <div className="p-2.5 rounded-lg bg-indigo-50/40 border border-indigo-100 flex items-center gap-2 text-[11px] font-mono text-slate-600">
          <Info className="w-3.5 h-3.5 text-indigo-600 flex-shrink-0" />
          <span>
            Hook rules feed directly into Step 2 Blueprint generation with automated numeric & conformance guards.
          </span>
        </div>
      </CardContent>
    </Card>
  );
};

export default HookRulesPanel;
