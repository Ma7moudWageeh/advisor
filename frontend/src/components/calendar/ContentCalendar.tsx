import React, { useEffect, useState } from "react";
import { useLocale } from "@/i18n/useLocale";
import { apiClient } from "@/api/client";
import type { ContentPlanPost, PostPlatform } from "@/api/types";
import {
  DAYS_INFO,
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
  Calendar,
  List,
  LayoutGrid,
  Download,
  Clock,
  CheckCircle2,
  X,
  Copy,
  Check,
  Sparkles,
  Share2,
  FileText,
  AlertCircle,
} from "lucide-react";

export interface ContentCalendarProps {
  refreshTrigger?: number;
  onGoToStudio: () => void;
}

const HOURS = Array.from({ length: 24 }, (_, h) => `${String(h).padStart(2, "0")}:00`);

export const ContentCalendar: React.FC<ContentCalendarProps> = ({
  refreshTrigger = 0,
  onGoToStudio,
}) => {
  const { locale, t } = useLocale();
  const [posts, setPosts] = useState<ContentPlanPost[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [viewMode, setViewMode] = useState<"grid" | "list">("grid");
  const [platformFilter, setPlatformFilter] = useState<"all" | "instagram" | "tiktok">("all");
  const [selectedPostId, setSelectedPostId] = useState<string | null>(null);

  const [exportMenuOpen, setExportMenuOpen] = useState(false);
  const [copiedState, setCopiedState] = useState<"summary" | "caption" | null>(null);

  const loadCalendar = async () => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const calRes = await apiClient.getCalendarPosts();
      setPosts(calRes.posts);
    } catch {
      setErrorMsg(t.common.connectionError);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    void loadCalendar();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [refreshTrigger]);

  const selectedPost = posts.find((p) => p.id === selectedPostId) || null;

  const handleUpdateScheduledPost = async (
    postId: string,
    patch: {
      day_of_week?: number;
      time_slot?: string;
      platform?: PostPlatform;
      status?: "scheduled" | "published_queued";
    }
  ) => {
    setUpdatingId(postId);
    setErrorMsg(null);
    try {
      const updated = await apiClient.updateContentPlanPost(postId, patch);
      setPosts((prev) =>
        prev
          .map((p) => (p.id === updated.id ? updated : p))
          .sort((a, b) => a.day_of_week - b.day_of_week || a.time_slot.localeCompare(b.time_slot))
      );
    } catch {
      setErrorMsg(t.common.connectionError);
    } finally {
      setUpdatingId(null);
    }
  };

  const handleDownloadScheduleFile = async () => {
    setExportMenuOpen(false);
    try {
      const queueData = await apiClient.getAutomationQueue();
      const blob = new Blob([JSON.stringify(queueData, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "advisor-weekly-schedule.json";
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      setErrorMsg(t.common.connectionError);
    }
  };

  const handleCopyTextSummary = async () => {
    setExportMenuOpen(false);
    const lines = posts.map((p) => {
      const day = formatDayName(p.day_of_week, locale);
      const time = formatTimeSlot12(p.time_slot, locale);
      const plat = formatPlatformLabel(p.platform, locale);
      const fmt = formatMediaLabel(p.format, locale);
      return `${day}, ${time} — ${plat} (${fmt})\n${p.hook_3s}\n${p.caption}\n${p.hashtags.join(" ")}`;
    });
    await navigator.clipboard.writeText(lines.join("\n\n---\n\n"));
    setCopiedState("summary");
    setTimeout(() => setCopiedState(null), 2000);
  };

  const handleCopyPostCaption = async (post: ContentPlanPost) => {
    const text = `${post.caption}\n\n${post.hashtags.join(" ")}`.trim();
    await navigator.clipboard.writeText(text);
    setCopiedState("caption");
    setTimeout(() => setCopiedState(null), 1800);
  };

  const filteredPosts = posts.filter((p) => {
    if (platformFilter === "all") return true;
    return p.platform === platformFilter || p.platform === "both";
  });

  const renderCalendarTile = (post: ContentPlanPost) => {
    const isReadyToPublish = post.status === "published_queued";

    return (
      <button
        key={post.id}
        type="button"
        onClick={() => setSelectedPostId(post.id)}
        className={cn(
          "w-full text-start rounded-xl border bg-white p-3 shadow-2xs transition-all cursor-pointer space-y-2 hover:shadow-md min-w-0",
          isReadyToPublish
            ? "border-emerald-300/90 hover:border-emerald-400"
            : "border-slate-200/90 hover:border-indigo-300"
        )}
      >
        {/* Row 1: Time + Status (Wraps cleanly even in narrow 7-col desktop layout) */}
        <div className="flex items-center justify-between gap-1.5 flex-wrap">
          <span className="inline-flex items-center gap-1 text-xs font-heading font-bold text-slate-800 whitespace-nowrap">
            <Clock className="w-3 h-3 text-indigo-500 flex-shrink-0" />
            <span>{formatTimeSlot12(post.time_slot, locale)}</span>
          </span>
          <span
            className={cn(
              "px-2 py-0.5 rounded-full text-[10px] font-semibold leading-snug whitespace-nowrap",
              isReadyToPublish
                ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                : "bg-indigo-50 text-indigo-700 border border-indigo-200/70"
            )}
          >
            {isReadyToPublish ? t.calendar.readyToPublish : t.calendar.scheduledStatus}
          </span>
        </div>

        {/* Row 2: Format + Platform */}
        <div className="flex items-center gap-1.5 flex-wrap">
          <Badge variant={post.format} size="sm">
            {formatMediaLabel(post.format, locale)}
          </Badge>
          <span className="text-[11px] font-medium text-slate-500 leading-snug">
            {formatPlatformLabel(post.platform, locale)}
          </span>
        </div>

        {/* Row 3: Hook Headline (Clean 2-line clamp with auto BiDi direction) */}
        <p dir="auto" className="text-xs font-medium text-slate-800 leading-relaxed line-clamp-2">
          {post.hook_3s}
        </p>
      </button>
    );
  };

  return (
    <>
    <div className="space-y-6">
      {/* Header & Controls Card */}
      <Card className="p-6 sm:p-8 space-y-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="min-w-0">
            <h1 className="text-xl sm:text-2xl font-heading font-extrabold text-slate-900">
              {t.calendar.title}
            </h1>
            <p className="text-sm text-slate-500 mt-1.5 leading-relaxed">{t.calendar.subtitle}</p>
          </div>

          {/* Subtle Export Schedule Menu (Zero Visible Code/JSON) */}
          {posts.length > 0 && (
            <div className="relative self-start sm:self-auto flex-shrink-0">
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setExportMenuOpen((prev) => !prev)}
                leftIcon={
                  copiedState === "summary" ? (
                    <Check className="w-4 h-4 text-emerald-600" />
                  ) : (
                    <Download className="w-4 h-4 text-indigo-600" />
                  )
                }
              >
                {copiedState === "summary" ? t.calendar.copied : t.calendar.exportSchedule}
              </Button>

              {exportMenuOpen && (
                <div className="absolute start-0 sm:start-auto sm:end-0 mt-2 w-60 rounded-xl bg-white border border-slate-200 shadow-lg py-1.5 z-30">
                  <button
                    type="button"
                    onClick={handleCopyTextSummary}
                    className="w-full px-3.5 py-2.5 text-start text-xs font-medium text-slate-700 hover:bg-slate-50 flex items-center gap-2.5 cursor-pointer"
                  >
                    <FileText className="w-4 h-4 text-indigo-600 flex-shrink-0" />
                    <span>{t.calendar.copySummary}</span>
                  </button>
                  <button
                    type="button"
                    onClick={handleDownloadScheduleFile}
                    className="w-full px-3.5 py-2.5 text-start text-xs font-medium text-slate-700 hover:bg-slate-50 flex items-center gap-2.5 cursor-pointer"
                  >
                    <Download className="w-4 h-4 text-indigo-600 flex-shrink-0" />
                    <span>{t.calendar.downloadScheduleFile}</span>
                  </button>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Calm View Toggle & Platform Filters */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-4 border-t border-slate-100">
          <div className="inline-flex items-center p-1 rounded-xl bg-slate-100 border border-slate-200/70 self-start">
            <button
              type="button"
              onClick={() => setViewMode("grid")}
              className={cn(
                "flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer whitespace-nowrap",
                viewMode === "grid"
                  ? "bg-white text-indigo-700 shadow-2xs"
                  : "text-slate-600 hover:text-slate-900"
              )}
            >
              <LayoutGrid className="w-3.5 h-3.5 flex-shrink-0" />
              <span>{t.calendar.gridView}</span>
            </button>
            <button
              type="button"
              onClick={() => setViewMode("list")}
              className={cn(
                "flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all cursor-pointer whitespace-nowrap",
                viewMode === "list"
                  ? "bg-white text-indigo-700 shadow-2xs"
                  : "text-slate-600 hover:text-slate-900"
              )}
            >
              <List className="w-3.5 h-3.5 flex-shrink-0" />
              <span>{t.calendar.listView}</span>
            </button>
          </div>

          <div className="flex items-center gap-1.5 flex-wrap">
            {(["all", "instagram", "tiktok"] as const).map((plat) => (
              <button
                key={plat}
                type="button"
                onClick={() => setPlatformFilter(plat)}
                className={cn(
                  "px-3.5 py-1.5 rounded-lg text-xs font-semibold border transition-all cursor-pointer whitespace-nowrap",
                  platformFilter === plat
                    ? "bg-white border-indigo-600 text-indigo-950 ring-2 ring-indigo-500/10 shadow-2xs"
                    : "bg-slate-50 border-slate-200 text-slate-600 hover:bg-slate-100"
                )}
              >
                {plat === "all"
                  ? t.calendar.allPlatforms
                  : plat === "instagram"
                  ? t.platforms.instagram
                  : t.platforms.tiktok}
              </button>
            ))}
          </div>
        </div>

        {errorMsg && (
          <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-800 text-sm flex items-center gap-2">
            <AlertCircle className="w-4 h-4 flex-shrink-0 text-amber-600" />
            <span>{errorMsg}</span>
          </div>
        )}
      </Card>

      {/* Empty State */}
      {!isLoading && posts.length === 0 && (
        <Card className="p-12 text-center space-y-5">
          <div className="w-14 h-14 rounded-2xl bg-indigo-50 border border-indigo-100 flex items-center justify-center mx-auto text-indigo-600">
            <Calendar className="w-7 h-7" />
          </div>
          <div className="max-w-md mx-auto space-y-2">
            <h2 className="font-heading font-extrabold text-xl text-slate-900">
              {t.calendar.emptyTitle}
            </h2>
            <p className="text-sm text-slate-500 leading-relaxed">{t.calendar.emptySubtitle}</p>
          </div>
          <Button
            variant="wave"
            size="md"
            onClick={onGoToStudio}
            leftIcon={<Sparkles className="w-4 h-4" />}
          >
            {t.calendar.goToStudio}
          </Button>
        </Card>
      )}

      {/* 7-Day Visual Calendar Grid */}
      {!isLoading && filteredPosts.length > 0 && viewMode === "grid" && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7 gap-3">
          {DAYS_INFO.map((day) => {
            const dayPosts = filteredPosts.filter((p) => p.day_of_week === day.dow);
            return (
              <div
                key={day.dow}
                className="rounded-2xl bg-slate-100/75 border border-slate-200/80 p-2.5 flex flex-col gap-2.5 min-h-[220px] min-w-0"
              >
                <div className="flex items-center justify-between gap-2 px-1 pb-2 border-b border-slate-200/80">
                  <span className="font-heading font-bold text-xs text-slate-800 truncate">
                    {formatDayName(day.dow, locale, true)}
                  </span>
                  {dayPosts.length > 0 && (
                    <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-white border border-slate-200 text-indigo-600 flex-shrink-0">
                      {dayPosts.length}
                    </span>
                  )}
                </div>

                {dayPosts.length === 0 ? (
                  <div className="flex-1 flex items-center justify-center text-xs text-slate-400">
                    {t.calendar.noPostsToday}
                  </div>
                ) : (
                  <div className="space-y-2.5">{dayPosts.map(renderCalendarTile)}</div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Clean List View */}
      {!isLoading && filteredPosts.length > 0 && viewMode === "list" && (
        <div className="space-y-3">
          {filteredPosts.map((post) => {
            const isReadyToPublish = post.status === "published_queued";
            return (
              <button
                key={post.id}
                type="button"
                onClick={() => setSelectedPostId(post.id)}
                className="w-full text-start p-5 rounded-2xl bg-white border border-slate-200/80 shadow-2xs hover:border-indigo-300 hover:shadow-md transition-all cursor-pointer flex flex-col sm:flex-row sm:items-center justify-between gap-4"
              >
                <div className="flex items-start sm:items-center gap-4 min-w-0 flex-1">
                  <div className="min-w-[125px] flex-shrink-0">
                    <div className="font-heading font-bold text-sm text-slate-900">
                      {formatDayName(post.day_of_week, locale)}
                    </div>
                    <div className="text-xs font-semibold text-indigo-600 mt-0.5">
                      {formatTimeSlot12(post.time_slot, locale)}
                    </div>
                  </div>

                  <div className="min-w-0 flex-1 space-y-1.5">
                    <div className="flex items-center gap-2 flex-wrap">
                      <Badge variant={post.format} size="sm">
                        {formatMediaLabel(post.format, locale)}
                      </Badge>
                      <Badge variant="default" size="sm">
                        {formatPlatformLabel(post.platform, locale)}
                      </Badge>
                    </div>
                    <p dir="auto" className="text-sm font-semibold text-slate-800 line-clamp-2 leading-snug">
                      {post.hook_3s}
                    </p>
                  </div>
                </div>

                <span
                  className={cn(
                    "px-3 py-1 rounded-full text-xs font-semibold flex-shrink-0 self-start sm:self-auto whitespace-nowrap",
                    isReadyToPublish
                      ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                      : "bg-indigo-50 text-indigo-700 border border-indigo-200/70"
                  )}
                >
                  {isReadyToPublish ? t.calendar.readyToPublish : t.calendar.scheduledStatus}
                </span>
              </button>
            );
          })}
        </div>
      )}
    </div>

      {/* Slide-Over Post Details & Reschedule Drawer (Outside space-y-6 so fixed top-0 is flush) */}
      {selectedPost && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-slate-900/30 backdrop-blur-[2px]"
          onClick={() => setSelectedPostId(null)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label={t.calendar.drawerTitle}
            className="w-full max-w-lg bg-white h-full shadow-2xl border-s border-slate-200 flex flex-col overflow-hidden"
            onClick={(e) => e.stopPropagation()}
          >
            {/* Drawer Header */}
            <div className="px-6 py-5 border-b border-slate-100 flex items-center justify-between gap-3">
              <div className="flex items-center gap-2.5 flex-wrap min-w-0">
                <h3 className="font-heading font-bold text-base text-slate-900">
                  {t.calendar.drawerTitle}
                </h3>
                <Badge variant={selectedPost.format} size="sm">
                  {formatMediaLabel(selectedPost.format, locale)}
                </Badge>
              </div>
              <button
                type="button"
                aria-label={t.common.close}
                onClick={() => setSelectedPostId(null)}
                className="p-2 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100 cursor-pointer flex-shrink-0"
              >
                <X className="w-5 h-5" />
              </button>
            </div>

            {/* Drawer Scrollable Content */}
            <div className="flex-1 overflow-y-auto p-6 space-y-6">
              {/* Quick Reschedule & Platform Controls (All RTL/LTR Safe Selects) */}
              <div className="p-4 rounded-2xl bg-slate-50 border border-slate-200/80 space-y-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
                  <div className="min-w-0">
                    <label className="text-xs font-semibold text-slate-600 block mb-1.5">
                      {t.calendar.dayLabel}
                    </label>
                    <Select
                      aria-label={t.calendar.dayLabel}
                      disabled={updatingId === selectedPost.id}
                      value={selectedPost.day_of_week}
                      onChange={(e) =>
                        handleUpdateScheduledPost(selectedPost.id, {
                          day_of_week: Number(e.target.value),
                        })
                      }
                    >
                      {DAYS_INFO.map((d) => (
                        <option key={d.dow} value={d.dow}>
                          {formatDayName(d.dow, locale)}
                        </option>
                      ))}
                    </Select>
                  </div>

                  <div className="min-w-0">
                    <label className="text-xs font-semibold text-slate-600 block mb-1.5">
                      {t.calendar.timeLabel}
                    </label>
                    <Select
                      aria-label={t.calendar.timeLabel}
                      disabled={updatingId === selectedPost.id}
                      value={selectedPost.time_slot}
                      onChange={(e) =>
                        handleUpdateScheduledPost(selectedPost.id, {
                          time_slot: e.target.value,
                        })
                      }
                    >
                      {HOURS.map((h) => (
                        <option key={h} value={h}>
                          {formatTimeSlot12(h, locale)}
                        </option>
                      ))}
                    </Select>
                  </div>
                </div>

                <div className="min-w-0">
                  <label className="text-xs font-semibold text-slate-600 block mb-1.5">
                    {t.calendar.platformLabel}
                  </label>
                  <Select
                    aria-label={t.calendar.platformLabel}
                    disabled={updatingId === selectedPost.id}
                    value={selectedPost.platform}
                    onChange={(e) =>
                      handleUpdateScheduledPost(selectedPost.id, {
                        platform: e.target.value as PostPlatform,
                      })
                    }
                  >
                    <option value="instagram">{t.platforms.instagram}</option>
                    <option value="tiktok">{t.platforms.tiktok}</option>
                    <option value="both">{t.calendar.crossPostBoth}</option>
                  </Select>
                </div>

                {selectedPost.platform === "both" && (
                  <div className="flex items-center gap-1.5 text-xs text-indigo-700">
                    <Share2 className="w-3.5 h-3.5 flex-shrink-0" />
                    <span>{t.calendar.crossPostBoth}</span>
                  </div>
                )}
              </div>

              {/* Opening Hook */}
              <div className="p-4 rounded-xl bg-rose-50/40 border border-rose-200/70 space-y-2">
                <HookBadge label={t.studio.hook3s} size="sm" />
                <p dir="auto" className="text-base font-heading font-bold text-slate-900 leading-relaxed">
                  {selectedPost.hook_3s}
                </p>
              </div>

              {/* Script / Slides */}
              <div className="space-y-2">
                <div className="text-xs font-semibold text-slate-500">
                  {selectedPost.format === "static" ? t.studio.visualIdea : t.studio.scriptSlides}
                </div>
                <div dir="auto" className="p-4 rounded-xl bg-slate-50 border border-slate-200/80 text-sm text-slate-700 whitespace-pre-line leading-relaxed">
                  {selectedPost.visual_body}
                </div>
              </div>

              {/* Caption & Hashtags with 1-Click Copy */}
              <div className="space-y-2">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <span className="text-xs font-semibold text-slate-500">
                    {t.studio.captionAndHashtags}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleCopyPostCaption(selectedPost)}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-indigo-600 hover:text-indigo-800 cursor-pointer whitespace-nowrap"
                  >
                    {copiedState === "caption" ? (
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

                <div className="p-4 rounded-xl bg-white border border-slate-200 space-y-3">
                  <p dir="auto" className="text-sm text-slate-700 whitespace-pre-line leading-relaxed">
                    {selectedPost.caption}
                  </p>
                  {selectedPost.hashtags.length > 0 && (
                    <div className="flex items-center gap-1.5 flex-wrap">
                      {selectedPost.hashtags.map((tag, idx) => (
                        <span
                          key={`${selectedPost.id}-drawer-tag-${idx}`}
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

              {/* Call to Action */}
              <div className="p-4 rounded-xl bg-indigo-50/50 border border-indigo-100">
                <div className="text-xs font-semibold text-indigo-700 mb-1">
                  {t.studio.cta}
                </div>
                <p dir="auto" className="text-sm font-medium text-slate-900 leading-relaxed">
                  {selectedPost.cta}
                </p>
              </div>
            </div>

            {/* Drawer Footer */}
            <div className="px-6 py-4 border-t border-slate-100 bg-slate-50/70 flex items-center justify-between gap-3 flex-wrap">
              <Button variant="secondary" size="sm" onClick={() => setSelectedPostId(null)}>
                {t.common.close}
              </Button>
              <Button
                variant={selectedPost.status === "published_queued" ? "wave" : "primary"}
                size="md"
                isLoading={updatingId === selectedPost.id}
                onClick={() =>
                  handleUpdateScheduledPost(selectedPost.id, {
                    status:
                      selectedPost.status === "published_queued"
                        ? "scheduled"
                        : "published_queued",
                  })
                }
                leftIcon={<CheckCircle2 className="w-4 h-4" />}
              >
                {selectedPost.status === "published_queued"
                  ? t.calendar.readyToPublish
                  : t.calendar.markReadyToPublish}
              </Button>
            </div>
          </div>
        </div>
      )}
    </>
  );
};

export default ContentCalendar;
