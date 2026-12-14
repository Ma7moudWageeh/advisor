import React, { useState } from "react";
import { cn } from "@/lib/utils";
import { useLocale } from "@/i18n/useLocale";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import type { StrategyRecommendRequest, PlatformType, BusinessNiche, CampaignGoal } from "@/api/types";
import {
  Instagram,
  Bookmark,
  Share2,
  Video,
  ArrowRight,
  TrendingUp,
  Users,
} from "lucide-react";

export interface StrategyFormProps {
  onSubmit: (payload: StrategyRecommendRequest) => void;
  isLoading?: boolean;
  initialValues?: Partial<StrategyRecommendRequest>;
  className?: string;
}

export const StrategyForm: React.FC<StrategyFormProps> = ({
  onSubmit,
  isLoading = false,
  initialValues,
  className,
}) => {
  const { locale, dir, t } = useLocale();

  const [platform, setPlatform] = useState<PlatformType>(initialValues?.platform || "instagram");
  const [niche, setNiche] = useState<BusinessNiche>(initialValues?.business_niche || "ecommerce");
  const [goal, setGoal] = useState<CampaignGoal>(initialValues?.campaign_goal || "engagement_saves");
  const [followerCount, setFollowerCount] = useState<number>(initialValues?.follower_count || 10000);
  const [timezone, setTimezone] = useState<string>(initialValues?.audience_timezone || "Africa/Cairo");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onSubmit({
      platform,
      business_niche: niche,
      campaign_goal: goal,
      follower_count: followerCount,
      audience_timezone: timezone,
    });
  };

  const platforms: Array<{ id: PlatformType; name: string; icon: React.ReactNode }> = [
    {
      id: "instagram",
      name: t.platforms.instagram,
      icon: <Instagram className="w-4 h-4 text-pink-500 flex-shrink-0" />,
    },
    {
      id: "tiktok",
      name: t.platforms.tiktok,
      icon: <Video className="w-4 h-4 text-slate-800 flex-shrink-0" />,
    },
  ];

  const niches: Array<{ id: BusinessNiche; label: string }> = [
    { id: "ecommerce", label: t.niches.ecommerce },
    { id: "b2b_saas", label: t.niches.b2b_saas },
    { id: "fitness", label: t.niches.fitness },
    { id: "creators", label: t.niches.creators },
  ];

  const goals: Array<{
    id: CampaignGoal;
    title: string;
    description: string;
    icon: React.ReactNode;
  }> = [
    {
      id: "reach_discovery",
      title: t.goals.reach_discovery,
      description: t.goalDescriptions.reach_discovery,
      icon: <TrendingUp className="w-4 h-4 text-blue-600 flex-shrink-0" />,
    },
    {
      id: "engagement_saves",
      title: t.goals.engagement_saves,
      description: t.goalDescriptions.engagement_saves,
      icon: <Bookmark className="w-4 h-4 text-indigo-600 flex-shrink-0" />,
    },
    {
      id: "audience_loyalty",
      title: t.goals.audience_loyalty,
      description: t.goalDescriptions.audience_loyalty,
      icon: <Share2 className="w-4 h-4 text-purple-600 flex-shrink-0" />,
    },
  ];

  const timezones =
    locale === "ar"
      ? [
          { value: "Africa/Cairo", label: "القاهرة (مصر)" },
          { value: "Asia/Riyadh", label: "الرياض (السعودية)" },
          { value: "Asia/Dubai", label: "دبي (الإمارات)" },
          { value: "Europe/London", label: "لندن (المملكة المتحدة)" },
          { value: "America/New_York", label: "نيويورك (شرق أمريكا)" },
        ]
      : [
          { value: "Africa/Cairo", label: "Cairo (Egypt)" },
          { value: "Asia/Riyadh", label: "Riyadh (Saudi Arabia)" },
          { value: "Asia/Dubai", label: "Dubai (UAE)" },
          { value: "Europe/London", label: "London (UK)" },
          { value: "America/New_York", label: "New York (US East)" },
        ];

  return (
    <Card className={cn("p-6 sm:p-8 space-y-6", className)}>
      <div>
        <h1 className="text-xl sm:text-2xl font-heading font-extrabold text-slate-900">
          {t.strategy.setupTitle}
        </h1>
        <p className="text-sm text-slate-500 mt-1.5 leading-relaxed">{t.strategy.setupSubtitle}</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Spacious 2x2 Setup Grid (Never squeezes on tablet/laptop/RTL) */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
          {/* Platform Toggle */}
          <div className="min-w-0">
            <label className="text-xs font-semibold text-slate-600 mb-2 block">
              {t.strategy.platformLabel}
            </label>
            <div className="grid grid-cols-2 gap-3">
              {platforms.map((p) => {
                const isSelected = platform === p.id;
                return (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => setPlatform(p.id)}
                    className={cn(
                      "flex items-center justify-center gap-2 min-h-[42px] py-2 px-3 rounded-xl border text-sm transition-all cursor-pointer",
                      isSelected
                        ? "bg-white border-2 border-indigo-600 text-indigo-950 font-semibold shadow-sm ring-4 ring-indigo-500/10"
                        : "bg-slate-50 hover:bg-slate-100 border-slate-200 text-slate-700"
                    )}
                  >
                    {p.icon}
                    <span className="truncate">{p.name}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Niche / Industry Clean Dropdown */}
          <div className="min-w-0">
            <label className="text-xs font-semibold text-slate-600 mb-2 block">
              {t.strategy.nicheLabel}
            </label>
            <Select
              aria-label={t.strategy.nicheLabel}
              value={niche}
              onChange={(e) => setNiche(e.target.value as BusinessNiche)}
            >
              {niches.map((n) => (
                <option key={n.id} value={n.id}>
                  {n.label}
                </option>
              ))}
            </Select>
          </div>

          {/* Followers */}
          <div className="min-w-0">
            <label className="text-xs font-semibold text-slate-600 mb-2 block">
              {t.strategy.followersLabel}
            </label>
            <div className="relative">
              <Users
                aria-hidden="true"
                className="w-4 h-4 text-slate-400 pointer-events-none absolute start-3.5 top-1/2 -translate-y-1/2"
              />
              <input
                type="number"
                min="1"
                max="100000000"
                value={followerCount}
                onChange={(e) => setFollowerCount(Math.max(1, parseInt(e.target.value, 10) || 1000))}
                className="w-full min-h-[42px] bg-white border border-slate-300 text-slate-900 rounded-xl ps-10 pe-3.5 py-2 text-sm shadow-2xs focus:border-indigo-600 focus:ring-4 focus:ring-indigo-500/10 focus:outline-none"
                placeholder="10000"
              />
            </div>
          </div>

          {/* Audience Timezone */}
          <div className="min-w-0">
            <label className="text-xs font-semibold text-slate-600 mb-2 block">
              {t.strategy.timezoneLabel}
            </label>
            <Select
              aria-label={t.strategy.timezoneLabel}
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
            >
              {timezones.map((tz) => (
                <option key={tz.value} value={tz.value}>
                  {tz.label}
                </option>
              ))}
            </Select>
          </div>
        </div>

        {/* Row 2: Weekly Goal Cards */}
        <div>
          <label className="text-xs font-semibold text-slate-600 mb-2.5 block">
            {t.strategy.goalLabel}
          </label>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {goals.map((g) => {
              const isSelected = goal === g.id;
              return (
                <button
                  key={g.id}
                  type="button"
                  onClick={() => setGoal(g.id)}
                  className={cn(
                    "flex flex-col text-start p-4 rounded-xl border transition-all cursor-pointer gap-2",
                    isSelected
                      ? "bg-white border-2 border-indigo-600 shadow-sm ring-4 ring-indigo-500/10"
                      : "bg-slate-50/70 hover:bg-slate-100/70 border-slate-200"
                  )}
                >
                  <div className="flex items-center gap-2.5">
                    <div
                      className={cn(
                        "p-2 rounded-lg flex-shrink-0",
                        isSelected ? "bg-indigo-50" : "bg-white border border-slate-200/80"
                      )}
                    >
                      {g.icon}
                    </div>
                    <span className="text-sm font-heading font-bold text-slate-900 leading-snug">
                      {g.title}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 leading-relaxed">{g.description}</p>
                </button>
              );
            })}
          </div>
        </div>

        {/* Submit Row */}
        <div className="pt-2 flex justify-end">
          <Button
            type="submit"
            variant="primary"
            size="lg"
            isLoading={isLoading}
            rightIcon={<ArrowRight className={cn("w-4 h-4", dir === "rtl" && "rotate-180")} />}
            className="w-full sm:w-auto"
          >
            {t.buttons.generateStrategy}
          </Button>
        </div>
      </form>
    </Card>
  );
};

export default StrategyForm;
