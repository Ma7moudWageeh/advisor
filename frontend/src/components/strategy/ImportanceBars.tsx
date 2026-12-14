import React from "react";
import { cn } from "@/lib/utils";
import { useLocale } from "@/i18n/useLocale";
import { Card } from "@/components/ui/Card";
import { BarChart3, Clock, Film, Sparkles, Hash, Building2 } from "lucide-react";

export interface ImportanceBarsProps {
  importanceFamilies: Record<string, number>;
  className?: string;
}

export const ImportanceBars: React.FC<ImportanceBarsProps> = ({
  importanceFamilies,
  className,
}) => {
  const { t } = useLocale();

  const familyMeta: Record<
    string,
    { label: string; description: string; icon: React.ReactNode }
  > = {
    timing: {
      label: t.strategy.mattersTiming,
      description: t.strategy.mattersTimingDesc,
      icon: <Clock className="w-4 h-4 text-blue-600 flex-shrink-0" />,
    },
    format: {
      label: t.strategy.mattersFormat,
      description: t.strategy.mattersFormatDesc,
      icon: <Film className="w-4 h-4 text-indigo-600 flex-shrink-0" />,
    },
    hook: {
      label: t.strategy.mattersHook,
      description: t.strategy.mattersHookDesc,
      icon: <Sparkles className="w-4 h-4 text-purple-600 flex-shrink-0" />,
    },
    hashtags: {
      label: t.strategy.mattersHashtags,
      description: t.strategy.mattersHashtagsDesc,
      icon: <Hash className="w-4 h-4 text-cyan-600 flex-shrink-0" />,
    },
    niche: {
      label: t.strategy.mattersNiche,
      description: t.strategy.mattersNicheDesc,
      icon: <Building2 className="w-4 h-4 text-amber-600 flex-shrink-0" />,
    },
  };

  const sortedFamilies = Object.entries(importanceFamilies).sort(
    ([, a], [, b]) => b - a
  );

  return (
    <Card className={cn("p-6 sm:p-8 space-y-5", className)}>
      <div>
        <h2 className="text-lg font-heading font-bold text-slate-900 flex items-center gap-2">
          <BarChart3 className="w-5 h-5 text-indigo-600 flex-shrink-0" />
          <span>{t.strategy.mattersTitle}</span>
        </h2>
        <p className="text-xs text-slate-500 mt-1 leading-relaxed">{t.strategy.mattersSubtitle}</p>
      </div>

      <div className="space-y-4">
        {sortedFamilies.map(([familyKey, score]) => {
          const pct = Math.round(score * 100);
          const meta = familyMeta[familyKey] || {
            label: familyKey,
            description: "",
            icon: <Sparkles className="w-4 h-4 text-indigo-600 flex-shrink-0" />,
          };

          return (
            <div key={familyKey} className="space-y-2">
              <div className="flex items-start sm:items-center justify-between gap-3 text-xs">
                <div className="flex items-center gap-2 flex-wrap min-w-0">
                  {meta.icon}
                  <span className="font-heading font-bold text-slate-800">{meta.label}</span>
                  {meta.description && (
                    <span className="hidden sm:inline text-slate-500">
                      · {meta.description}
                    </span>
                  )}
                </div>
                <span className="font-heading font-bold text-indigo-600 flex-shrink-0">
                  {pct}%
                </span>
              </div>

              <div className="w-full h-2.5 rounded-full bg-slate-100 overflow-hidden">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 transition-all duration-700"
                  style={{ width: `${Math.max(5, pct)}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </Card>
  );
};

export default ImportanceBars;
