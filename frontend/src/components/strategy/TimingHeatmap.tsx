import React, { useState } from "react";
import { cn } from "@/lib/utils";
import { useLocale } from "@/i18n/useLocale";
import { Card } from "@/components/ui/Card";
import PeakMarker from "@/components/brand/PeakMarker";
import Badge from "@/components/ui/Badge";
import type { PredictionRow, FormatType } from "@/api/types";
import {
  DAYS_INFO,
  formatDayName,
  formatHour12,
  formatMediaLabel,
  formatShortHourAxis,
} from "@/lib/formatters";
import { Calendar, Zap } from "lucide-react";

export interface TimingHeatmapProps {
  grid: PredictionRow[];
  selectedSlot?: PredictionRow | null;
  onSelectSlot?: (slot: PredictionRow) => void;
  className?: string;
}

export const TimingHeatmap: React.FC<TimingHeatmapProps> = ({
  grid,
  selectedSlot,
  onSelectSlot,
  className,
}) => {
  const { locale, t } = useLocale();
  const [activeFormatFilter, setActiveFormatFilter] = useState<FormatType | "best">("best");
  const [hoveredSlot, setHoveredSlot] = useState<PredictionRow | null>(null);

  const cellMap = new Map<string, PredictionRow>();
  let minScore = Infinity;
  let maxScore = -Infinity;
  let rank1Slot: PredictionRow | null = null;

  grid.forEach((row) => {
    if (row.rank === 1) {
      rank1Slot = row;
    }
    minScore = Math.min(minScore, row.predicted_score);
    maxScore = Math.max(maxScore, row.predicted_score);

    const key = `${row.day_of_week}_${row.hour_local}`;
    const existing = cellMap.get(key);

    if (activeFormatFilter === "best") {
      if (
        !existing ||
        row.rank === 1 ||
        (existing.rank !== 1 && row.predicted_score > existing.predicted_score)
      ) {
        cellMap.set(key, row);
      }
    } else if (row.format === activeFormatFilter) {
      cellMap.set(key, row);
    }
  });

  if (minScore === Infinity) minScore = 0;
  if (maxScore === -Infinity) maxScore = 1;

  const getNormalized = (row?: PredictionRow) => {
    if (!row) return 0;
    const range = maxScore - minScore || 1;
    return Math.max(0, Math.min(1, (row.predicted_score - minScore) / range));
  };

  const getActivityLabel = (row: PredictionRow) => {
    if (row.rank === 1) return t.strategy.heatmapLevelPeak;
    const norm = getNormalized(row);
    if (norm > 0.72) return t.strategy.heatmapLevelHigh;
    if (norm > 0.42) return t.strategy.heatmapLevelGood;
    return t.strategy.heatmapLevelQuiet;
  };

  const getCellColor = (row?: PredictionRow, isRank1: boolean = false) => {
    if (!row) return "bg-slate-50 border-slate-100";
    if (isRank1) {
      return "bg-[#FF3366] text-white ring-2 ring-[#FF3366]/60 shadow-sm shadow-rose-500/30";
    }
    const normalized = getNormalized(row);
    if (normalized > 0.85) return "bg-purple-600 border-purple-500/40 hover:brightness-110";
    if (normalized > 0.65) return "bg-indigo-500 border-indigo-400/40 hover:brightness-110";
    if (normalized > 0.45) return "bg-blue-400 border-blue-300/40 hover:brightness-110";
    if (normalized > 0.25) return "bg-blue-100 border-blue-200/70 hover:bg-blue-200/80";
    return "bg-slate-100/80 border-slate-200/60 hover:bg-slate-200/70";
  };

  const activePreview = hoveredSlot || selectedSlot || rank1Slot;

  return (
    <Card className={cn("p-6 sm:p-8 space-y-5", className)}>
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="min-w-0">
          <h2 className="text-lg font-heading font-bold text-slate-900 flex items-center gap-2">
            <Calendar className="w-5 h-5 text-indigo-600 flex-shrink-0" />
            <span>{t.strategy.heatmapTitle}</span>
          </h2>
          <p className="text-xs text-slate-500 mt-1 leading-relaxed">{t.strategy.heatmapSubtitle}</p>
        </div>

        {/* Clean Format Filter Pills */}
        <div className="inline-flex items-center flex-wrap gap-1 p-1 bg-slate-100 rounded-xl border border-slate-200/80 text-xs font-medium self-start">
          {(["best", "reel", "carousel", "static"] as const).map((fmt) => {
            const label =
              fmt === "best" ? t.strategy.heatmapFilterAll : formatMediaLabel(fmt, locale);
            const active = activeFormatFilter === fmt;
            return (
              <button
                key={fmt}
                type="button"
                onClick={() => setActiveFormatFilter(fmt)}
                className={cn(
                  "px-3 py-1.5 rounded-lg transition-all cursor-pointer whitespace-nowrap",
                  active
                    ? "bg-white text-indigo-700 font-semibold shadow-2xs"
                    : "text-slate-600 hover:text-slate-900"
                )}
              >
                {label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Airy 7x24 Smooth Intensity Grid (Spacious Day Column + Non-Clipping Hour Axis) */}
      <div className="overflow-x-auto custom-scrollbar pb-2">
        <div className="min-w-[760px]">
          {/* Hour Axis (Every 3 Hours for Zero Collision in EN & AR) */}
          <div className="grid grid-cols-[76px_repeat(24,_minmax(22px,1fr))] gap-1.5 text-[10px] text-slate-500 mb-2.5 text-center font-medium">
            <span />
            {Array.from({ length: 24 }).map((_, hour) => (
              <span key={hour} className="whitespace-nowrap overflow-visible leading-none">
                {hour % 3 === 0 ? formatShortHourAxis(hour, locale) : ""}
              </span>
            ))}
          </div>

          {/* 7 Days Rows */}
          <div className="space-y-1.5">
            {DAYS_INFO.map((day) => (
              <div
                key={day.dow}
                className="grid grid-cols-[76px_repeat(24,_minmax(22px,1fr))] gap-1.5 items-center"
              >
                <span className="text-xs font-semibold text-slate-700 text-start whitespace-nowrap pe-2">
                  {formatDayName(day.dow, locale, true)}
                </span>

                {Array.from({ length: 24 }).map((_, hour) => {
                  const row = cellMap.get(`${day.dow}_${hour}`);
                  const isRank1 = row?.rank === 1;
                  const isSelected =
                    selectedSlot?.day_of_week === day.dow && selectedSlot?.hour_local === hour;

                  const tooltipText = row
                    ? `${formatDayName(day.dow, locale)} ${formatHour12(hour, locale)}: ${getActivityLabel(row)}`
                    : `${formatDayName(day.dow, locale)} ${formatHour12(hour, locale)}`;

                  return (
                    <button
                      key={hour}
                      type="button"
                      title={tooltipText}
                      aria-label={tooltipText}
                      onClick={() => row && onSelectSlot?.(row)}
                      onMouseEnter={() => row && setHoveredSlot(row)}
                      onMouseLeave={() => setHoveredSlot(null)}
                      className={cn(
                        "h-7 rounded-md flex items-center justify-center border transition-all cursor-pointer",
                        getCellColor(row, isRank1),
                        isSelected && "ring-2 ring-slate-900 scale-105 z-10"
                      )}
                    >
                      {isRank1 && <Zap className="w-3.5 h-3.5 fill-current" />}
                    </button>
                  );
                })}
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Bottom Legend & Plain-Language Hover Inspector */}
      <div className="pt-4 border-t border-slate-100 flex flex-col lg:flex-row lg:items-center justify-between gap-4 text-xs">
        <div className="flex items-center gap-2.5 flex-wrap text-slate-500">
          <span>{t.strategy.heatmapLow}</span>
          <div className="flex items-center gap-1">
            <span className="w-4 h-4 rounded bg-slate-100 border border-slate-200 inline-block" />
            <span className="w-4 h-4 rounded bg-blue-100 inline-block" />
            <span className="w-4 h-4 rounded bg-blue-400 inline-block" />
            <span className="w-4 h-4 rounded bg-indigo-500 inline-block" />
            <span className="w-4 h-4 rounded bg-purple-600 inline-block" />
          </div>
          <span className="me-2">{t.strategy.heatmapHigh}</span>
          <PeakMarker size="sm" label={t.strategy.heatmapPeak} />
        </div>

        {activePreview && (
          <div className="inline-flex items-center gap-x-2.5 gap-y-1 px-3.5 py-2 rounded-xl bg-slate-50 border border-slate-200/80 text-xs text-slate-700 flex-wrap">
            <span className="font-heading font-bold text-slate-900">
              {formatDayName(activePreview.day_of_week, locale)},{" "}
              {formatHour12(activePreview.hour_local, locale)}
            </span>
            <span className="hidden sm:inline text-slate-300" aria-hidden="true">•</span>
            <span>{getActivityLabel(activePreview)}</span>
            <Badge variant={activePreview.format} size="sm">
              {formatMediaLabel(activePreview.format, locale)}
            </Badge>
          </div>
        )}
      </div>
    </Card>
  );
};

export default TimingHeatmap;
