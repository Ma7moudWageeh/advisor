import React from "react";
import { cn } from "@/lib/utils";
import { useLocale } from "@/i18n/useLocale";
import { Card } from "@/components/ui/Card";
import Badge from "@/components/ui/Badge";
import PeakMarker from "@/components/brand/PeakMarker";
import type { PredictionRow } from "@/api/types";
import { formatDayName, formatHour12, formatMediaLabel } from "@/lib/formatters";
import { Clock, Sparkles } from "lucide-react";

export interface TopWindowsListProps {
  topWindows: PredictionRow[];
  selectedSlot?: PredictionRow | null;
  onSelectSlot?: (slot: PredictionRow) => void;
  className?: string;
}

export const TopWindowsList: React.FC<TopWindowsListProps> = ({
  topWindows,
  selectedSlot,
  onSelectSlot,
  className,
}) => {
  const { locale, t } = useLocale();

  return (
    <Card className={cn("p-6 sm:p-7 space-y-5", className)}>
      <div>
        <h2 className="text-lg font-heading font-bold text-slate-900 flex items-center gap-2">
          <Clock className="w-5 h-5 text-indigo-600 flex-shrink-0" />
          <span>{t.strategy.topTimesTitle}</span>
        </h2>
        <p className="text-xs text-slate-500 mt-1 leading-relaxed">{t.strategy.topTimesSubtitle}</p>
      </div>

      <div className="space-y-3">
        {topWindows.slice(0, 5).map((slot) => {
          const isRank1 = slot.rank === 1;
          const isSelected =
            selectedSlot?.day_of_week === slot.day_of_week &&
            selectedSlot?.hour_local === slot.hour_local &&
            selectedSlot?.format === slot.format;

          const friendlyTag = isRank1
            ? t.strategy.bestPeakLabel
            : slot.rank <= 3
            ? t.strategy.greatWindowLabel
            : t.strategy.strongWindowLabel;

          return (
            <button
              key={`${slot.rank}_${slot.day_of_week}_${slot.hour_local}_${slot.format}`}
              type="button"
              onClick={() => onSelectSlot?.(slot)}
              className={cn(
                "w-full text-start p-4 rounded-xl border transition-all cursor-pointer flex items-center gap-3.5",
                isRank1
                  ? "bg-gradient-to-r from-indigo-50/50 via-white to-white border-indigo-200/90 shadow-2xs"
                  : "bg-white border-slate-200/80 hover:border-indigo-300 hover:bg-slate-50/60",
                isSelected && "ring-2 ring-indigo-500/40 border-indigo-400"
              )}
            >
              <div
                className={cn(
                  "w-9 h-9 rounded-xl flex items-center justify-center font-heading font-bold text-sm flex-shrink-0",
                  isRank1
                    ? "bg-[#FF3366] text-white shadow-sm shadow-rose-500/25"
                    : "bg-slate-100 text-slate-700"
                )}
              >
                {slot.rank}
              </div>

              <div className="min-w-0 flex-1 space-y-1.5">
                <div className="font-heading font-bold text-sm sm:text-base text-slate-900 leading-snug">
                  {formatDayName(slot.day_of_week, locale)}, {formatHour12(slot.hour_local, locale)}
                </div>
                <div className="flex items-center gap-2 flex-wrap">
                  <Badge variant={slot.format} size="sm">
                    {formatMediaLabel(slot.format, locale)}
                  </Badge>
                  {isRank1 ? (
                    <PeakMarker size="sm" label={friendlyTag} />
                  ) : (
                    <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-500">
                      <Sparkles className="w-3 h-3 text-indigo-400 flex-shrink-0" />
                      <span>{friendlyTag}</span>
                    </span>
                  )}
                </div>
              </div>
            </button>
          );
        })}
      </div>
    </Card>
  );
};

export default TopWindowsList;
