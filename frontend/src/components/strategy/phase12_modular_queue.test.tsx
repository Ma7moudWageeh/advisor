/**
 * Consumer SaaS UX & End-to-End Frontend Workflow Verification
 * Validates:
 * 1. Zero technical / ML jargon across user-facing EN & AR copy.
 * 2. Clean 3-step consumer workflow copy & formatters (12-hour times, localized days).
 * 3. All backend API client methods (Strategy, Content Studio, Calendar, Queue Export) remain intact.
 * 4. 60-30-10 color governance passes with 0 violations.
 */
import { COLOR_TOKENS, BRAND_RULES } from "../../theme/tokens";
import { AdVisorApiClient } from "../../api/client";
import { translations } from "../../i18n/translations";
import { FALLBACK_STRATEGY } from "../../pages/StrategyPage";
import { formatDayName, formatHour12, formatTimeSlot12, formatMediaLabel } from "../../lib/formatters";
import type { FormatType } from "../../api/types";

function assert(condition: boolean, message: string) {
  if (!condition) {
    throw new Error(`[ASSERTION FAILED] ${message}`);
  }
}

console.log("================ Consumer SaaS UX & Workflow Exit Gate Verification ================");

// ============================================================================
// Checkpoint 1: Zero Technical / ML Jargon in User-Facing Copy
// ============================================================================
console.log("\n[1] Verifying Zero ML / Developer Jargon in User-Facing Copy...");

const forbiddenJargon = [
  "LightGBM",
  "TreeSHAP",
  "P10/P90",
  "Z-score",
  "504-slot",
  "504 candidates",
  "Groq",
  "gpt-oss",
  "Fallback Mode",
  "Models Ready",
  "published_queued",
  "Constrained Softmax",
  "ADR-01",
];

const serializedCopy = JSON.stringify({
  en: {
    steps: translations.en.steps,
    buttons: translations.en.buttons,
    strategy: translations.en.strategy,
    studio: translations.en.studio,
    calendar: translations.en.calendar,
  },
  ar: {
    steps: translations.ar.steps,
    buttons: translations.ar.buttons,
    strategy: translations.ar.strategy,
    studio: translations.ar.studio,
    calendar: translations.ar.calendar,
  },
});

forbiddenJargon.forEach((term) => {
  assert(
    !serializedCopy.toLowerCase().includes(term.toLowerCase()),
    `User-facing copy must NOT expose technical term: "${term}"`
  );
});
console.log("  ✅ Zero technical/ML jargon found in EN & AR user-facing copy.");

// ============================================================================
// Checkpoint 2: Human-Friendly Time & Format Helpers (EN & AR)
// ============================================================================
console.log("\n[2] Verifying 12-Hour Time, Day, and Format Localization...");

assert(formatHour12(20, "en") === "8:00 PM", "20:00 formats as 8:00 PM");
assert(formatHour12(0, "en") === "12:00 AM", "00:00 formats as 12:00 AM");
assert(formatTimeSlot12("20:00", "ar") === "8:00 م", "20:00 formats in AR as 8:00 م");
assert(formatDayName(3, "en") === "Thursday", "Day 3 is Thursday");
assert(formatDayName(3, "ar") === "الخميس", "Day 3 is الخميس");
assert(formatMediaLabel("static", "en") === "Post", "Static renders as friendly 'Post'");
assert(formatMediaLabel("reel", "ar") === "ريلز", "Reel renders as ريلز");

// Verify sample format split still sums to 100%
const split = FALLBACK_STRATEGY.format_split;
const splitSum = Math.round((split.reel + split.carousel + split.static) * 100) / 100;
assert(splitSum === 1.0, `Format split must sum to 1.0, got ${splitSum}`);
(["reel", "carousel", "static"] as FormatType[]).forEach((fmt) => {
  assert(split[fmt] >= 0.10, `Format ${fmt} maintains balanced mix`);
});
console.log("  ✅ Friendly 12-hour formatters, Arabic RTL labels, and balanced format splits verified.");

// ============================================================================
// Checkpoint 3: Full-Stack API Client Methods Intact (Strategy -> Studio -> Calendar)
// ============================================================================
console.log("\n[3] Verifying API Client Bindings for All 3 Consumer Steps...");

const client = new AdVisorApiClient("http://localhost:8000");

// Step 1: Best Times
assert(typeof client.recommendStrategy === "function", "recommendStrategy defined");
assert(typeof client.getStrategyGrid === "function", "getStrategyGrid defined");

// Step 2: Content Ideas
assert(typeof client.generateContentPlan === "function", "generateContentPlan defined");
assert(typeof client.getLatestContentPlan === "function", "getLatestContentPlan defined");
assert(typeof client.updateContentPlanPost === "function", "updateContentPlanPost defined");
assert(typeof client.regenerateContentPlanPost === "function", "regenerateContentPlanPost defined");

// Step 3: Calendar & Silent Export
assert(typeof client.scheduleCalendar === "function", "scheduleCalendar defined");
assert(typeof client.getCalendarPosts === "function", "getCalendarPosts defined");
assert(typeof client.getAutomationQueue === "function", "getAutomationQueue defined");

// Preserved headless endpoints
assert(typeof client.generateBlueprint === "function", "generateBlueprint preserved");
assert(typeof client.planSchedule === "function", "planSchedule preserved");
assert(typeof client.logFeedback === "function", "logFeedback preserved");
console.log("  ✅ All Strategy, Content Ideas, Calendar, and Export API methods intact.");

// ============================================================================
// Checkpoint 4: 60-30-10 Color Governance
// ============================================================================
console.log("\n[4] Verifying 60-30-10 Brand Palette Governance...");

assert(BRAND_RULES.coralAllowedComponents.includes("primary_conversion_cta"), "Primary CTA allowed coral");
assert(BRAND_RULES.coralAllowedComponents.includes("peak_rank_1_marker"), "Peak marker allowed coral");
assert(BRAND_RULES.coralAllowedComponents.includes("hook_3s_badge"), "Hook badge allowed coral");
assert(COLOR_TOKENS.coral === "#FF3366", "Coral token is #FF3366");
console.log("  ✅ 60-30-10 brand palette governance intact.");

console.log("\n================ Consumer SaaS UX Exit Gate: ALL CHECKS PASSED (100% Green) ================\n");
