/**
 * Friendly human-readable date, time, day, and format formatters (EN & AR).
 */
import type { Locale } from "@/i18n/translations";
import type { FormatType, PostPlatform } from "@/api/types";

export const DAYS_INFO = [
  { dow: 0, en: "Monday", shortEn: "Mon", ar: "الإثنين", shortAr: "إثنين" },
  { dow: 1, en: "Tuesday", shortEn: "Tue", ar: "الثلاثاء", shortAr: "ثلاثاء" },
  { dow: 2, en: "Wednesday", shortEn: "Wed", ar: "الأربعاء", shortAr: "أربعاء" },
  { dow: 3, en: "Thursday", shortEn: "Thu", ar: "الخميس", shortAr: "خميس" },
  { dow: 4, en: "Friday", shortEn: "Fri", ar: "الجمعة", shortAr: "جمعة" },
  { dow: 5, en: "Saturday", shortEn: "Sat", ar: "السبت", shortAr: "سبت" },
  { dow: 6, en: "Sunday", shortEn: "Sun", ar: "الأحد", shortAr: "أحد" },
] as const;

export function formatDayName(dow: number, locale: Locale, short = false): string {
  const safe = ((dow % 7) + 7) % 7;
  const entry = DAYS_INFO[safe];
  if (locale === "ar") {
    return short ? entry.shortAr : entry.ar;
  }
  return short ? entry.shortEn : entry.en;
}

export function formatHour12(hour24: number, locale: Locale): string {
  const h = ((hour24 % 24) + 24) % 24;
  const periodEn = h >= 12 ? "PM" : "AM";
  const periodAr = h >= 12 ? "م" : "ص";
  const hour12 = h % 12 === 0 ? 12 : h % 12;
  return locale === "ar" ? `${hour12}:00 ${periodAr}` : `${hour12}:00 ${periodEn}`;
}

export function formatTimeSlot12(timeSlot: string, locale: Locale): string {
  const [hStr, mStr] = (timeSlot || "18:00").split(":");
  const h = parseInt(hStr, 10);
  const m = parseInt(mStr || "0", 10);
  if (Number.isNaN(h)) return timeSlot;
  const safeH = ((h % 24) + 24) % 24;
  const safeM = Number.isNaN(m) ? 0 : Math.max(0, Math.min(59, m));
  const hour12 = safeH % 12 === 0 ? 12 : safeH % 12;
  const mins = String(safeM).padStart(2, "0");
  if (locale === "ar") {
    return `${hour12}:${mins} ${safeH >= 12 ? "م" : "ص"}`;
  }
  return `${hour12}:${mins} ${safeH >= 12 ? "PM" : "AM"}`;
}

export function formatShortHourAxis(hour24: number, locale: Locale): string {
  const h = ((hour24 % 24) + 24) % 24;
  if (h === 0) return locale === "ar" ? "12ص" : "12a";
  if (h === 12) return locale === "ar" ? "12م" : "12p";
  if (h < 12) return `${h}`;
  return `${h - 12}`;
}

export function formatMediaLabel(format: FormatType, locale: Locale): string {
  if (locale === "ar") {
    if (format === "reel") return "ريلز";
    if (format === "carousel") return "كاروسيل";
    return "بوست ثابت";
  }
  if (format === "reel") return "Reel";
  if (format === "carousel") return "Carousel";
  return "Post";
}

export function formatPlatformLabel(platform: PostPlatform, locale: Locale): string {
  if (platform === "both") {
    return locale === "ar" ? "إنستغرام + تيك توك" : "Instagram + TikTok";
  }
  if (platform === "tiktok") {
    return locale === "ar" ? "تيك توك" : "TikTok";
  }
  return locale === "ar" ? "إنستغرام" : "Instagram";
}
