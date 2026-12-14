import React from "react";
import { cn } from "@/lib/utils";
import { useLocale } from "@/i18n/useLocale";
import { Card } from "@/components/ui/Card";
import Badge from "@/components/ui/Badge";
import type { FormatType } from "@/api/types";
import { formatMediaLabel } from "@/lib/formatters";
import { PieChart, Lightbulb } from "lucide-react";

export interface FormatSplitDonutProps {
  formatSplit: Record<FormatType, number>;
  className?: string;
}

export const FormatSplitDonut: React.FC<FormatSplitDonutProps> = ({
  formatSplit,
  className,
}) => {
  const { locale, t } = useLocale();

  const reelShare = Math.round((formatSplit.reel || 0) * 100);
  const carouselShare = Math.round((formatSplit.carousel || 0) * 100);
  const staticShare = Math.max(0, 100 - reelShare - carouselShare);

  const segments = [
    {
      name: formatMediaLabel("reel", locale),
      share: reelShare,
      color: "#2563EB",
      variant: "reel" as const,
    },
    {
      name: formatMediaLabel("carousel", locale),
      share: carouselShare,
      color: "#6366F1",
      variant: "carousel" as const,
    },
    {
      name: formatMediaLabel("static", locale),
      share: staticShare,
      color: "#9333EA",
      variant: "static" as const,
    },
  ];

  const radius = 58;
  const circumference = 2 * Math.PI * radius;
  let accumulatedOffset = 0;

  return (
    <Card className={cn("p-6 sm:p-7 flex flex-col justify-between gap-6", className)}>
      <div>
        <h2 className="text-lg font-heading font-bold text-slate-900 flex items-center gap-2">
          <PieChart className="w-5 h-5 text-indigo-600" />
          <span>{t.strategy.formatMixTitle}</span>
        </h2>
        <p className="text-xs text-slate-500 mt-1">{t.strategy.formatMixSubtitle}</p>
      </div>

      <div className="flex flex-col sm:flex-row items-center justify-around gap-6">
        {/* Clean SVG Donut */}
        <div className="relative w-40 h-40 flex items-center justify-center flex-shrink-0">
          <svg className="w-full h-full -rotate-90 transform" viewBox="0 0 156 156">
            <circle
              cx="78"
              cy="78"
              r={radius}
              className="stroke-slate-100"
              strokeWidth="18"
              fill="transparent"
            />
            {segments.map((seg, idx) => {
              const strokeDasharray = `${(seg.share / 100) * circumference} ${circumference}`;
              const strokeDashoffset = -accumulatedOffset;
              accumulatedOffset += (seg.share / 100) * circumference;

              return (
                <circle
                  key={idx}
                  cx="78"
                  cy="78"
                  r={radius}
                  stroke={seg.color}
                  strokeWidth="18"
                  strokeDasharray={strokeDasharray}
                  strokeDashoffset={strokeDashoffset}
                  fill="transparent"
                  className="transition-all duration-700"
                />
              );
            })}
          </svg>
          <div className="absolute flex flex-col items-center justify-center text-center">
            <span className="font-heading font-extrabold text-2xl text-slate-900">100%</span>
          </div>
        </div>

        {/* Clean Format List */}
        <div className="space-y-2.5 w-full sm:w-auto flex-1 max-w-xs">
          {segments.map((seg, idx) => (
            <div
              key={idx}
              className="flex items-center justify-between gap-4 px-3.5 py-2.5 rounded-xl bg-slate-50/80 border border-slate-200/80"
            >
              <div className="flex items-center gap-2.5">
                <span
                  className="w-3 h-3 rounded-full flex-shrink-0"
                  style={{ backgroundColor: seg.color }}
                />
                <span className="text-sm font-semibold text-slate-800">{seg.name}</span>
              </div>
              <Badge variant={seg.variant}>{seg.share}%</Badge>
            </div>
          ))}
        </div>
      </div>

      {/* Friendly 1-Sentence Tip */}
      <div className="p-3.5 rounded-xl bg-indigo-50/50 border border-indigo-100 flex items-start gap-2.5 text-xs text-slate-600 leading-relaxed">
        <Lightbulb className="w-4 h-4 text-indigo-600 flex-shrink-0 mt-0.5" />
        <span>{t.strategy.formatMixTip}</span>
      </div>
    </Card>
  );
};

export default FormatSplitDonut;
