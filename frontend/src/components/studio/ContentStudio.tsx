import React, { useEffect, useState } from "react";
import { useLocale } from "@/i18n/useLocale";
import { apiClient } from "@/api/client";
import type {
  ContentLanguage,
  ContentPlanPost,
  ContentPlanResponse,
  FormatType,
  PostPlatform,
  StrategyRecommendResponse,
} from "@/api/types";
import { FALLBACK_STRATEGY } from "@/pages/StrategyPage";
import {
  formatDayName,
  formatMediaLabel,
  formatPlatformLabel,
  formatTimeSlot12,
} from "@/lib/formatters";
import { Card } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import Badge from "@/components/ui/Badge";
import HookBadge from "@/components/brand/HookBadge";
import { cn } from "@/lib/utils";
import {
  Sparkles,
  CheckCircle2,
  Edit3,
  RefreshCw,
  Save,
  X,
  ArrowRight,
  Clock,
  Copy,
  Check,
  AlertCircle,
  CalendarPlus,
} from "lucide-react";

export interface ContentStudioProps {
  activeStrategy: StrategyRecommendResponse | null;
  plan: ContentPlanResponse | null;
  onPlanChange: (plan: ContentPlanResponse | null) => void;
  onScheduledToCalendar: () => void;
  autoGenerateTrigger?: number;
}

interface EditDraft {
  platform: PostPlatform;
  format: FormatType;
  objective: string;
  hook_3s: string;
  visual_body: string;
  cta: string;
  caption: string;
  hashtagsText: string;
}

export const ContentStudio: React.FC<ContentStudioProps> = ({
  activeStrategy,
  plan,
  onPlanChange,
  onScheduledToCalendar,
  autoGenerateTrigger = 0,
}) => {
  const { locale, dir, t } = useLocale();
  const strategyContext = activeStrategy || FALLBACK_STRATEGY;

  const [brandBrief, setBrandBrief] = useState<string>(plan?.brand_brief || "");
  const [contentLang, setContentLang] = useState<ContentLanguage>(
    plan?.language || (locale === "ar" ? "ar" : "en")
  );
  const [numPosts, setNumPosts] = useState<number>(6);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isScheduling, setIsScheduling] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [editingPostId, setEditingPostId] = useState<string | null>(null);
  const [editDraft, setEditDraft] = useState<EditDraft | null>(null);
  const [savingPostId, setSavingPostId] = useState<string | null>(null);

  const [rewritingPostId, setRewritingPostId] = useState<string | null>(null);
  const [rewriteOpenId, setRewriteOpenId] = useState<string | null>(null);
  const [rewriteNote, setRewriteNote] = useState<string>("");

  const [copiedPostId, setCopiedPostId] = useState<string | null>(null);

  useEffect(() => {
    if (!plan) {
      apiClient
        .getLatestContentPlan()
        .then((latest) => {
          if (latest && latest.posts.length > 0) {
            onPlanChange(latest);
            if (latest.brand_brief) setBrandBrief(latest.brand_brief);
            if (latest.language === "ar" || latest.language === "en") {
              setContentLang(latest.language);
            }
          }
        })
        .catch(() => null);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (autoGenerateTrigger > 0 && activeStrategy) {
      void handleGeneratePlan();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoGenerateTrigger]);

  const handleGeneratePlan = async () => {
    setIsGenerating(true);
    setErrorMsg(null);
    setEditingPostId(null);

    try {
      const generated = await apiClient.generateContentPlan({
        strategy_id: strategyContext.strategy_id,
        platform: strategyContext.platform,
        business_niche: strategyContext.business_niche,
        campaign_goal: strategyContext.campaign_goal,
        audience_timezone: strategyContext.audience_timezone,
        top_windows: strategyContext.top_windows,
        format_split: strategyContext.format_split,
        feature_importance_families: strategyContext.feature_importance_families,
        hook_rules: strategyContext.hook_rules,
        brand_brief: brandBrief.trim() || null,
        language: contentLang,
        num_posts: numPosts,
      });
      onPlanChange(generated);
    } catch {
      setErrorMsg(t.common.connectionError);
    } finally {
      setIsGenerating(false);
    }
  };

  const replacePostInPlan = (updated: ContentPlanPost) => {
    if (!plan) return;
    onPlanChange({
      ...plan,
      posts: plan.posts.map((p) => (p.id === updated.id ? updated : p)),
    });
  };

  const startEditing = (post: ContentPlanPost) => {
    setRewriteOpenId(null);
    setEditingPostId(post.id);
    setEditDraft({
      platform: post.platform,
      format: post.format,
      objective: post.objective,
      hook_3s: post.hook_3s,
      visual_body: post.visual_body,
      cta: post.cta,
      caption: post.caption,
      hashtagsText: post.hashtags.join(" "),
    });
  };

  const cancelEditing = () => {
    setEditingPostId(null);
    setEditDraft(null);
  };

  const handleSaveEdit = async (postId: string) => {
    if (!editDraft) return;
    setSavingPostId(postId);
    setErrorMsg(null);

    try {
      const hashtags = editDraft.hashtagsText
        .split(/[\s,]+/)
        .map((tag) => tag.trim())
        .filter(Boolean)
        .map((tag) => (tag.startsWith("#") ? tag : `#${tag}`));

      const updated = await apiClient.updateContentPlanPost(postId, {
        platform: editDraft.platform,
        format: editDraft.format,
        objective: editDraft.objective,
        hook_3s: editDraft.hook_3s,
        visual_body: editDraft.visual_body,
        cta: editDraft.cta,
        caption: editDraft.caption,
        hashtags,
      });
      replacePostInPlan(updated);
      setEditingPostId(null);
      setEditDraft(null);
    } catch {
      setErrorMsg(t.common.connectionError);
    } finally {
      setSavingPostId(null);
    }
  };

  const handleToggleReady = async (post: ContentPlanPost) => {
    setSavingPostId(post.id);
    setErrorMsg(null);
    try {
      const isCurrentlyReady = ["approved", "scheduled", "published_queued"].includes(post.status);
      const updated = await apiClient.updateContentPlanPost(post.id, {
        status: isCurrentlyReady ? "draft" : "approved",
      });
      replacePostInPlan(updated);
    } catch {
      setErrorMsg(t.common.connectionError);
    } finally {
      setSavingPostId(null);
    }
  };

  const handleRewritePost = async (postId: string) => {
    setRewritingPostId(postId);
    setErrorMsg(null);
    try {
      const updated = await apiClient.regenerateContentPlanPost(postId, {
        instruction: rewriteNote.trim() || undefined,
        language: contentLang,
      });
      replacePostInPlan(updated);
      setRewriteOpenId(null);
      setRewriteNote("");
    } catch {
      setErrorMsg(t.common.connectionError);
    } finally {
      setRewritingPostId(null);
    }
  };

  const handleCopyCaption = async (post: ContentPlanPost) => {
    const fullText = `${post.caption}\n\n${post.hashtags.join(" ")}`.trim();
    await navigator.clipboard.writeText(fullText);
    setCopiedPostId(post.id);
    setTimeout(() => setCopiedPostId(null), 1800);
  };

  const handleAddToCalendar = async (approveAll: boolean) => {
    if (!plan) return;
    setIsScheduling(true);
    setErrorMsg(null);
    try {
      const res = await apiClient.scheduleCalendar({
        plan_id: plan.plan_id,
        approve_all: approveAll,
        queue_status: "scheduled",
      });
      const scheduledById = new Map(res.posts.map((p) => [p.id, p]));
      onPlanChange({
        ...plan,
        posts: plan.posts.map((p) => scheduledById.get(p.id) || p),
      });
      onScheduledToCalendar();
    } catch {
      setErrorMsg(t.common.connectionError);
    } finally {
      setIsScheduling(false);
    }
  };

  const readyCount =
    plan?.posts.filter((p) =>
      ["approved", "scheduled", "published_queued"].includes(p.status)
    ).length || 0;

  const renderFriendlyStatus = (status: ContentPlanPost["status"]) => {
    if (status === "scheduled" || status === "published_queued") {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold leading-snug bg-indigo-50 text-indigo-700 border border-indigo-200/80 whitespace-nowrap flex-shrink-0">
          <CheckCircle2 className="w-3.5 h-3.5 flex-shrink-0" />
          <span>{t.studio.scheduled}</span>
        </span>
      );
    }
    if (status === "approved") {
      return (
        <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold leading-snug bg-emerald-50 text-emerald-700 border border-emerald-200/80 whitespace-nowrap flex-shrink-0">
          <CheckCircle2 className="w-3.5 h-3.5 flex-shrink-0" />
          <span>{t.studio.ready}</span>
        </span>
      );
    }
    return (
      <span className="inline-flex items-center px-2.5 py-1 rounded-full text-xs font-semibold leading-snug bg-amber-50 text-amber-700 border border-amber-200/70 whitespace-nowrap flex-shrink-0">
        {t.studio.needsReview}
      </span>
    );
  };

  const renderScriptLines = (visualBody: string) => {
    const lines = visualBody
      .split(/\r?\n/)
      .map((l) => l.trim())
      .filter(Boolean);

    if (lines.length <= 1) {
      return (
        <p dir="auto" className="text-sm text-slate-700 leading-relaxed">
          {visualBody}
        </p>
      );
    }

    return (
      <ul className="space-y-2.5">
        {lines.map((line, idx) => (
          <li
            key={idx}
            className="flex items-start gap-2.5 text-sm text-slate-700 leading-relaxed"
          >
            <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 mt-2.5 flex-shrink-0" />
            <span dir="auto" className="flex-1 min-w-0">
              {line}
            </span>
          </li>
        ))}
      </ul>
    );
  };

  return (
    <div className="space-y-6">
      {/* Spacious Top Brief Bar */}
      <Card className="p-6 sm:p-8 space-y-5">
        <div>
          <h1 className="text-xl sm:text-2xl font-heading font-extrabold text-slate-900">
            {t.studio.title}
          </h1>
          <p className="text-sm text-slate-500 mt-1.5 leading-relaxed">{t.studio.subtitle}</p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-12 gap-4 items-end">
          <div className="md:col-span-2 lg:col-span-5 min-w-0">
            <label className="text-xs font-semibold text-slate-600 mb-2 block">
              {t.studio.brandBriefLabel}
            </label>
            <input
              type="text"
              dir="auto"
              value={brandBrief}
              onChange={(e) => setBrandBrief(e.target.value)}
              placeholder={t.studio.brandBriefPlaceholder}
              className="w-full min-h-[42px] px-4 py-2 bg-white border border-slate-300 text-slate-900 rounded-xl text-sm shadow-2xs focus:outline-none focus:border-indigo-600 focus:ring-4 focus:ring-indigo-500/10"
            />
          </div>

          <div className="lg:col-span-2 min-w-0">
            <label className="text-xs font-semibold text-slate-600 mb-2 block">
              {t.studio.contentLanguageLabel}
            </label>
            <Select
              aria-label={t.studio.contentLanguageLabel}
              value={contentLang}
              onChange={(e) => setContentLang(e.target.value as ContentLanguage)}
            >
              <option value="en">English</option>
              <option value="ar">العربية</option>
            </Select>
          </div>

          <div className="lg:col-span-2 min-w-0">
            <label className="text-xs font-semibold text-slate-600 mb-2 block">
              {t.studio.postsCountLabel}
            </label>
            <Select
              aria-label={t.studio.postsCountLabel}
              value={numPosts}
              onChange={(e) => setNumPosts(Number(e.target.value))}
            >
              <option value={5}>5 {t.studio.postsUnit}</option>
              <option value={6}>6 {t.studio.postsUnit}</option>
              <option value={7}>7 {t.studio.postsUnit}</option>
            </Select>
          </div>

          <div className="md:col-span-2 lg:col-span-3 min-w-0">
            <Button
              variant="primary"
              size="md"
              className="w-full"
              isLoading={isGenerating}
              onClick={handleGeneratePlan}
              leftIcon={<Sparkles className="w-4 h-4" />}
            >
              {isGenerating
                ? t.studio.generating
                : plan
                ? t.studio.regeneratePlanCta
                : t.studio.generatePlanCta}
            </Button>
          </div>
        </div>

        {errorMsg && (
          <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm flex items-center gap-2">
            <AlertCircle className="w-4 h-4 flex-shrink-0 text-amber-600" />
            <span>{errorMsg}</span>
          </div>
        )}
      </Card>

      {/* Clean Sticky Next-Step Bar (Flush beneath 64px header on sm+, scrolls naturally on mobile) */}
      {plan && plan.posts.length > 0 && (
        <div className="sm:sticky sm:top-[64px] z-30 p-4 rounded-2xl bg-white/95 backdrop-blur-md border border-slate-200 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-10 h-10 rounded-xl bg-emerald-50 border border-emerald-200/80 text-emerald-600 flex items-center justify-center flex-shrink-0">
              <CheckCircle2 className="w-5 h-5" />
            </div>
            <div className="min-w-0">
              <div className="text-sm font-heading font-bold text-slate-900">
                {readyCount} / {plan.posts.length} {t.studio.postsReadyProgress}
              </div>
              <div className="w-36 h-1.5 rounded-full bg-slate-100 mt-1.5 overflow-hidden">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-blue-600 via-indigo-600 to-purple-600 transition-all duration-500"
                  style={{ width: `${Math.round((readyCount / plan.posts.length) * 100)}%` }}
                />
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5 flex-wrap">
            {readyCount > 0 && readyCount < plan.posts.length && (
              <Button
                variant="secondary"
                size="sm"
                isLoading={isScheduling}
                onClick={() => handleAddToCalendar(false)}
                leftIcon={<CalendarPlus className="w-4 h-4 text-indigo-600" />}
              >
                {t.studio.scheduleReadyOnly} ({readyCount})
              </Button>
            )}
            <Button
              variant="primary"
              size="md"
              isLoading={isScheduling}
              onClick={() => handleAddToCalendar(true)}
              rightIcon={<ArrowRight className={cn("w-4 h-4", dir === "rtl" && "rotate-180")} />}
            >
              {t.studio.addToCalendarCta}
            </Button>
          </div>
        </div>
      )}

      {/* Empty State */}
      {!isGenerating && (!plan || plan.posts.length === 0) && (
        <Card className="p-12 text-center space-y-4">
          <div className="w-14 h-14 rounded-2xl bg-indigo-50 border border-indigo-100 flex items-center justify-center mx-auto text-indigo-600">
            <Sparkles className="w-7 h-7" />
          </div>
          <div className="max-w-md mx-auto space-y-2">
            <h2 className="font-heading font-extrabold text-xl text-slate-900">
              {t.studio.emptyTitle}
            </h2>
            <p className="text-sm text-slate-500 leading-relaxed">{t.studio.emptySubtitle}</p>
          </div>
        </Card>
      )}

      {/* Loading Skeleton */}
      {isGenerating && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 animate-pulse">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="h-80 rounded-2xl bg-white border border-slate-200/80 p-6 space-y-4">
              <div className="h-6 w-1/2 bg-slate-100 rounded-lg" />
              <div className="h-14 bg-slate-100 rounded-xl" />
              <div className="h-28 bg-slate-100 rounded-xl" />
              <div className="h-10 bg-slate-100 rounded-xl" />
            </div>
          ))}
        </div>
      )}

      {/* Clean Editorial Social Post Cards */}
      {!isGenerating && plan && plan.posts.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {plan.posts.map((post) => {
            const isEditing = editingPostId === post.id && editDraft !== null;
            const isRewriting = rewritingPostId === post.id;
            const isSaving = savingPostId === post.id;
            const isReady = ["approved", "scheduled", "published_queued"].includes(post.status);

            return (
              <Card
                key={post.id}
                variant={isReady ? "active" : "default"}
                className="p-6 flex flex-col justify-between gap-5"
              >
                <div className="space-y-4">
                  {/* Card Header: Spacious Flex-Wrap Row (Never Collides in EN or AR) */}
                  <div className="flex items-start justify-between gap-3 flex-wrap pb-4 border-b border-slate-100">
                    <div className="flex items-center gap-2 flex-wrap min-w-0">
                      <span className="inline-flex items-center gap-1.5 text-sm font-heading font-bold text-slate-900 whitespace-nowrap">
                        <Clock className="w-4 h-4 text-indigo-500 flex-shrink-0" />
                        <span>
                          {formatDayName(post.day_of_week, locale, true)},{" "}
                          {formatTimeSlot12(post.time_slot, locale)}
                        </span>
                      </span>
                      <Badge variant="default" size="sm">
                        {formatPlatformLabel(post.platform, locale)}
                      </Badge>
                      <Badge variant={post.format} size="sm">
                        {formatMediaLabel(post.format, locale)}
                      </Badge>
                    </div>

                    {renderFriendlyStatus(post.status)}
                  </div>

                  {/* Inline Editor vs Editorial Read View */}
                  {isEditing ? (
                    <div className="space-y-4">
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                        <div className="min-w-0">
                          <label className="text-xs font-semibold text-slate-600 block mb-1.5">
                            {t.strategy.platformLabel}
                          </label>
                          <Select
                            aria-label={t.strategy.platformLabel}
                            value={editDraft.platform}
                            onChange={(e) =>
                              setEditDraft({ ...editDraft, platform: e.target.value as PostPlatform })
                            }
                          >
                            <option value="instagram">{t.platforms.instagram}</option>
                            <option value="tiktok">{t.platforms.tiktok}</option>
                            <option value="both">{t.calendar.crossPostBoth}</option>
                          </Select>
                        </div>
                        <div className="min-w-0">
                          <label className="text-xs font-semibold text-slate-600 block mb-1.5">
                            {t.strategy.mattersFormat}
                          </label>
                          <Select
                            aria-label={t.strategy.mattersFormat}
                            value={editDraft.format}
                            onChange={(e) =>
                              setEditDraft({ ...editDraft, format: e.target.value as FormatType })
                            }
                          >
                            <option value="reel">{formatMediaLabel("reel", locale)}</option>
                            <option value="carousel">{formatMediaLabel("carousel", locale)}</option>
                            <option value="static">{formatMediaLabel("static", locale)}</option>
                          </Select>
                        </div>
                      </div>

                      <div>
                        <label className="text-xs font-semibold text-slate-600 block mb-1.5">
                          {t.studio.hook3s}
                        </label>
                        <input
                          type="text"
                          dir="auto"
                          value={editDraft.hook_3s}
                          onChange={(e) => setEditDraft({ ...editDraft, hook_3s: e.target.value })}
                          className="w-full min-h-[42px] px-3.5 py-2 bg-white border border-slate-300 rounded-xl text-sm font-semibold text-slate-900 focus:border-indigo-500 focus:outline-none"
                        />
                      </div>

                      <div>
                        <label className="text-xs font-semibold text-slate-600 block mb-1.5">
                          {editDraft.format === "static" ? t.studio.visualIdea : t.studio.scriptSlides}
                        </label>
                        <textarea
                          rows={4}
                          dir="auto"
                          value={editDraft.visual_body}
                          onChange={(e) =>
                            setEditDraft({ ...editDraft, visual_body: e.target.value })
                          }
                          className="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-sm text-slate-900 leading-relaxed focus:border-indigo-500 focus:outline-none"
                        />
                      </div>

                      <div>
                        <label className="text-xs font-semibold text-slate-600 block mb-1.5">
                          {t.studio.captionAndHashtags}
                        </label>
                        <textarea
                          rows={3}
                          dir="auto"
                          value={editDraft.caption}
                          onChange={(e) => setEditDraft({ ...editDraft, caption: e.target.value })}
                          className="w-full px-3.5 py-2.5 bg-white border border-slate-300 rounded-xl text-sm text-slate-900 leading-relaxed focus:border-indigo-500 focus:outline-none"
                        />
                      </div>

                      <div>
                        <label className="text-xs font-semibold text-slate-600 block mb-1.5">
                          {t.studio.hashtags}
                        </label>
                        <input
                          type="text"
                          dir="auto"
                          value={editDraft.hashtagsText}
                          onChange={(e) =>
                            setEditDraft({ ...editDraft, hashtagsText: e.target.value })
                          }
                          className="w-full min-h-[42px] px-3.5 py-2 bg-white border border-slate-300 rounded-xl text-sm text-indigo-700 focus:border-indigo-500 focus:outline-none"
                        />
                      </div>

                      <div>
                        <label className="text-xs font-semibold text-slate-600 block mb-1.5">
                          {t.studio.cta}
                        </label>
                        <input
                          type="text"
                          dir="auto"
                          value={editDraft.cta}
                          onChange={(e) => setEditDraft({ ...editDraft, cta: e.target.value })}
                          className="w-full min-h-[42px] px-3.5 py-2 bg-white border border-slate-300 rounded-xl text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
                        />
                      </div>
                    </div>
                  ) : (
                    <div className="space-y-4">
                      {/* 1. Opening Hook (First 3s) */}
                      <div className="p-4 rounded-xl bg-rose-50/40 border border-rose-200/70 space-y-2">
                        <HookBadge label={t.studio.hook3s} size="sm" />
                        <p dir="auto" className="text-base font-heading font-bold text-slate-900 leading-relaxed">
                          {post.hook_3s}
                        </p>
                      </div>

                      {/* 2. Script / Slides / Visual Idea */}
                      <div className="space-y-2">
                        <div className="text-xs font-semibold text-slate-500">
                          {post.format === "static" ? t.studio.visualIdea : t.studio.scriptSlides}
                        </div>
                        <div className="p-3.5 rounded-xl bg-slate-50/80 border border-slate-200/70">
                          {renderScriptLines(post.visual_body)}
                        </div>
                      </div>

                      {/* 3. Caption & Hashtags */}
                      <div className="space-y-2">
                        <div className="flex items-center justify-between gap-2 flex-wrap">
                          <span className="text-xs font-semibold text-slate-500">
                            {t.studio.captionAndHashtags}
                          </span>
                          <button
                            type="button"
                            onClick={() => handleCopyCaption(post)}
                            className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:text-indigo-800 cursor-pointer whitespace-nowrap"
                          >
                            {copiedPostId === post.id ? (
                              <>
                                <Check className="w-3.5 h-3.5 text-emerald-600 flex-shrink-0" />
                                <span className="text-emerald-600">{t.common.captionCopied}</span>
                              </>
                            ) : (
                              <>
                                <Copy className="w-3.5 h-3.5 flex-shrink-0" />
                                <span>{t.common.copyCaption}</span>
                              </>
                            )}
                          </button>
                        </div>

                        <div className="p-3.5 rounded-xl bg-white border border-slate-200/80 space-y-2.5">
                          <p dir="auto" className="text-sm text-slate-700 whitespace-pre-line leading-relaxed">
                            {post.caption}
                          </p>
                          {post.hashtags.length > 0 && (
                            <div className="flex items-center gap-1.5 flex-wrap pt-1">
                              {post.hashtags.map((tag, idx) => (
                                <span
                                  key={`${post.id}-tag-${idx}`}
                                  dir="auto"
                                  style={{ unicodeBidi: "isolate" }}
                                  className="px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-700 text-xs font-medium"
                                >
                                  {tag}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      </div>

                      {/* 4. Call to Action */}
                      <div className="p-3.5 rounded-xl bg-indigo-50/50 border border-indigo-100">
                        <div className="text-xs font-semibold text-indigo-700 mb-1">
                          {t.studio.cta}
                        </div>
                        <p dir="auto" className="text-sm font-medium text-slate-900 leading-relaxed">
                          {post.cta}
                        </p>
                      </div>

                      {/* Subtle Goal Line */}
                      <p className="text-xs text-slate-400 leading-relaxed">
                        <span className="font-semibold text-slate-500">{t.studio.goalLabel}:</span>{" "}
                        <span dir="auto" style={{ unicodeBidi: "isolate" }}>
                          {post.objective}
                        </span>
                      </p>
                    </div>
                  )}

                  {/* Quick Optional Rewrite Note */}
                  {rewriteOpenId === post.id && !isEditing && (
                    <div className="p-3 rounded-xl bg-slate-50 border border-slate-200 flex flex-col sm:flex-row gap-2">
                      <input
                        type="text"
                        dir="auto"
                        value={rewriteNote}
                        onChange={(e) => setRewriteNote(e.target.value)}
                        placeholder={t.studio.rewritePlaceholder}
                        className="flex-1 min-h-[38px] px-3 py-1.5 bg-white border border-slate-300 rounded-lg text-xs text-slate-900 focus:outline-none focus:border-indigo-500"
                      />
                      <div className="flex items-center gap-1.5">
                        <Button
                          variant="wave"
                          size="sm"
                          isLoading={isRewriting}
                          onClick={() => handleRewritePost(post.id)}
                        >
                          {isRewriting ? t.studio.rewriting : t.studio.rewrite}
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => {
                            setRewriteOpenId(null);
                            setRewriteNote("");
                          }}
                        >
                          <X className="w-3.5 h-3.5" />
                        </Button>
                      </div>
                    </div>
                  )}
                </div>

                {/* Card Footer Actions */}
                <div className="pt-4 border-t border-slate-100 flex items-center justify-between gap-2.5 flex-wrap">
                  {isEditing ? (
                    <div className="flex items-center gap-2 w-full justify-end">
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={cancelEditing}
                        leftIcon={<X className="w-3.5 h-3.5" />}
                      >
                        {t.studio.cancel}
                      </Button>
                      <Button
                        variant="wave"
                        size="sm"
                        isLoading={isSaving}
                        onClick={() => handleSaveEdit(post.id)}
                        leftIcon={<Save className="w-3.5 h-3.5" />}
                      >
                        {t.studio.save}
                      </Button>
                    </div>
                  ) : (
                    <>
                      <div className="flex items-center gap-2 flex-wrap">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => startEditing(post)}
                          leftIcon={<Edit3 className="w-3.5 h-3.5 text-slate-500" />}
                        >
                          {t.studio.edit}
                        </Button>

                        <Button
                          variant="outline"
                          size="sm"
                          isLoading={isRewriting}
                          onClick={() =>
                            setRewriteOpenId((prev) => (prev === post.id ? null : post.id))
                          }
                          leftIcon={<RefreshCw className="w-3.5 h-3.5 text-indigo-600" />}
                        >
                          {t.studio.rewrite}
                        </Button>
                      </div>

                      <Button
                        variant={isReady ? "wave" : "secondary"}
                        size="sm"
                        isLoading={isSaving}
                        onClick={() => handleToggleReady(post)}
                        leftIcon={
                          <CheckCircle2
                            className={cn(
                              "w-4 h-4",
                              isReady ? "text-white" : "text-emerald-600"
                            )}
                          />
                        }
                      >
                        {isReady ? t.studio.ready : t.studio.markAsReady}
                      </Button>
                    </>
                  )}
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default ContentStudio;
