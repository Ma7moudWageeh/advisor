import React from "react";
import { cn } from "@/lib/utils";
import { useLocale } from "@/i18n/useLocale";
import LogoMark from "@/components/brand/LogoMark";
import { Globe, Calendar, Sparkles, Clock } from "lucide-react";

export interface AppShellProps {
  currentStep?: 1 | 2 | 3;
  onStepChange?: (step: 1 | 2 | 3) => void;
  children: React.ReactNode;
}

export const AppShell: React.FC<AppShellProps> = ({
  currentStep = 1,
  onStepChange,
  children,
}) => {
  const { locale, t, toggleLocale } = useLocale();

  const steps = [
    { id: 1, label: t.steps.step1, icon: Clock },
    { id: 2, label: t.steps.step2, icon: Sparkles },
    { id: 3, label: t.steps.step3, icon: Calendar },
  ] as const;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900 flex flex-col font-body selection:bg-indigo-500 selection:text-white">
      {/* Ultra-Clean Consumer SaaS Header */}
      <header className="sticky top-0 z-40 bg-white/95 backdrop-blur-md border-b border-slate-200/80">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 min-h-[64px] py-2.5 flex items-center justify-between gap-3">
          {/* Brand Logo */}
          <button
            type="button"
            onClick={() => onStepChange?.(1)}
            className="flex items-center gap-2 focus:outline-none cursor-pointer flex-shrink-0"
          >
            <LogoMark className="h-10 sm:h-11 w-auto" />
          </button>

          {/* Calm 3-Step User Journey Tabs */}
          <nav
            className="flex items-center gap-1 p-1 rounded-xl bg-slate-100/90 border border-slate-200/70 min-w-0"
            aria-label="Main Navigation"
          >
            {steps.map((s) => {
              const Icon = s.icon;
              const isActive = currentStep === s.id;

              return (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => onStepChange?.(s.id as 1 | 2 | 3)}
                  aria-label={s.label}
                  className={cn(
                    "flex items-center justify-center gap-1.5 min-h-[36px] px-2.5 sm:px-4 py-1.5 rounded-lg text-xs sm:text-sm font-heading font-semibold leading-snug transition-all select-none cursor-pointer whitespace-nowrap",
                    isActive
                      ? "bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 text-white shadow-sm"
                      : "text-slate-600 hover:text-slate-900 hover:bg-white/80"
                  )}
                >
                  <Icon className={cn("w-4 h-4 flex-shrink-0", isActive ? "text-white" : "text-slate-500")} />
                  <span className="hidden md:inline">{s.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Clean Language Toggle */}
          <button
            type="button"
            onClick={toggleLocale}
            className="flex items-center gap-1.5 min-h-[36px] px-3 py-1.5 rounded-lg border border-slate-200 bg-white hover:border-indigo-300 hover:bg-slate-50 text-xs font-semibold text-slate-700 transition-colors cursor-pointer shadow-2xs whitespace-nowrap flex-shrink-0"
            title={locale === "en" ? "التبديل إلى العربية" : "Switch to English"}
          >
            <Globe className="w-3.5 h-3.5 text-indigo-600 flex-shrink-0" />
            <span>{locale === "en" ? "العربية" : "English"}</span>
          </button>
        </div>
      </header>

      {/* Main Content Viewport */}
      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-10">
        {children}
      </main>

      {/* Minimal Calm Footer */}
      <footer className="bg-white border-t border-slate-200/70 py-5">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-2 text-xs text-slate-400">
          <span className="font-heading font-semibold text-slate-600">
            {t.appName} — {t.appSubtitle}
          </span>
          <span className="text-center sm:text-end">{t.tagline}</span>
        </div>
      </footer>
    </div>
  );
};

export default AppShell;
