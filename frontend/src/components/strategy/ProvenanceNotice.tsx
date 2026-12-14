import React from "react";
import { cn } from "@/lib/utils";
import { Card, CardHeader, CardTitle, CardDescription, CardContent } from "@/components/ui/Card";
import Badge from "@/components/ui/Badge";
import type { ProvenanceResponse } from "@/api/types";
import { ShieldCheck, AlertTriangle, Database } from "lucide-react";

export interface ProvenanceNoticeProps {
  provenance: ProvenanceResponse;
  className?: string;
}

export const ProvenanceNotice: React.FC<ProvenanceNoticeProps> = ({
  provenance,
  className,
}) => {
  const observedPct = Math.round(provenance.observed_training_share * 100);
  const calibratedPct = Math.round(provenance.calibrated_training_share * 100);

  return (
    <Card className={cn("bg-white rounded-2xl border border-slate-200/80 shadow-[0_4px_20px_-4px_rgba(15,23,42,0.06)] p-6 md:p-8 transition-all", className)}>
      <CardHeader>
        <div>
          <CardTitle className="flex items-center gap-2 text-slate-900">
            <Database className="w-5 h-5 text-indigo-600" />
            <span>Multi-Source Data Provenance (P2 & P5 Directives)</span>
          </CardTitle>
          <CardDescription className="text-slate-500">
            Strict transparency: Observed vs calibrated training records and differential weights.
          </CardDescription>
        </div>
      </CardHeader>

      <CardContent className="space-y-4">
        {/* Observed vs Calibrated Share Bars */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5 shadow-sm">
            <div className="flex items-center justify-between text-xs font-mono">
              <span className="text-emerald-700 font-bold flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-emerald-600" />
                Observed Training Share
              </span>
              <Badge variant="observed">{observedPct}%</Badge>
            </div>
            <div className="text-[11px] text-slate-500">
              Tier A & B ground-truth Insights & TikTok corpus (Sample weight: 1.0)
            </div>
          </div>

          <div className="p-3.5 rounded-xl bg-slate-50 border border-slate-200 space-y-1.5 shadow-sm">
            <div className="flex items-center justify-between text-xs font-mono">
              <span className="text-amber-700 font-bold flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4 text-amber-600" />
                Calibrated Training Share
              </span>
              <Badge variant="calibrated">{calibratedPct}%</Badge>
            </div>
            <div className="text-[11px] text-slate-500">
              Tier C public metadata calibrated via hurdle & ridge models (Sample weight: 0.5)
            </div>
          </div>
        </div>

        {/* Warnings / Caveats */}
        {provenance.warnings && provenance.warnings.length > 0 && (
          <div className="space-y-2">
            {provenance.warnings.map((w, idx) => (
              <div
                key={idx}
                className="p-3 rounded-lg bg-amber-50 border border-amber-200 text-xs text-amber-900 flex items-start gap-2.5 shadow-sm"
              >
                <AlertTriangle className="w-4 h-4 text-amber-600 flex-shrink-0 mt-0.5" />
                <span className="leading-relaxed">{w}</span>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
};

export default ProvenanceNotice;
