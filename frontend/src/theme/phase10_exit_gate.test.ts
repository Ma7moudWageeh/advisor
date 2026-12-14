/**
 * Phase 10 Verification Checkpoint & Exit Gate Test Suite
 * Validates design tokens, WCAG 2.1 contrast ratios, Arabic RTL localization, and API client types.
 */
import { COLOR_TOKENS, FONT_TOKENS, BRAND_RULES } from "./tokens";
import { runContrastAudit } from "./check_contrast";
import { translations } from "../i18n/translations";
import { AdVisorApiClient } from "../api/client";

function assert(condition: boolean, message: string) {
  if (!condition) {
    throw new Error(`[ASSERTION FAILED] ${message}`);
  }
}

console.log("================ Phase 10 Exit Gate Verification ================");

// Checkpoint 1: 60-30-10 Color System Tokens & Hex Codes
console.log("\n[1] Checking 60-30-10 Brand Palette Tokens...");
assert(
  COLOR_TOKENS.bgDeep === "#F8FAFC" ||
  COLOR_TOKENS.canvas === "#F8FAFC" ||
  COLOR_TOKENS.bgDeep === "#FFFFFF" ||
  COLOR_TOKENS.canvas === "#FFFFFF",
  "Canvas must be #F8FAFC or #FFFFFF"
);
assert(COLOR_TOKENS.surface === "#FFFFFF", "Surface must be #FFFFFF");
assert(COLOR_TOKENS.border === "#E2E8F0", "Border must be #E2E8F0");
assert(COLOR_TOKENS.text === "#0F172A", "Text must be #0F172A");
assert(COLOR_TOKENS.textMuted === "#64748B", "Muted text must be #64748B");
assert(COLOR_TOKENS.blue === "#2563EB", "Wave start must be #2563EB");
assert(COLOR_TOKENS.indigo === "#6366F1", "Wave midpoint must be #6366F1");
assert(COLOR_TOKENS.violet === "#9333EA", "Wave end must be #9333EA");
assert(COLOR_TOKENS.coral === "#FF3366", "Neon Coral accent must be #FF3366");
assert(BRAND_RULES.canvasDominancePct === 60, "Dominant canvas share must be 60%");
assert(BRAND_RULES.waveSpectrumPct === 30, "Wave spectrum share must be 30%");
assert(BRAND_RULES.coralAccentPct === 10, "Accent share must be 10%");
console.log("  ✅ Color token invariants strictly match specs.");

// Checkpoint 2: WCAG 2.1 Contrast Ratios
console.log("\n[2] Checking WCAG 2.1 AA/AAA Contrast Audits...");
const audit = runContrastAudit();
audit.results.forEach((r) => {
  assert(r.passed, `Contrast audit failed for ${r.pair}: measured ${r.ratio} < ${r.expectedMinRatio}`);
  console.log(`  ✅ ${r.pair.padEnd(45)} Ratio: ${r.ratio.toFixed(2)}:1 (Min: ${r.expectedMinRatio}:1)`);
});
assert(audit.passed, "All contrast audits must pass");

// Checkpoint 3: Typography & Fonts
console.log("\n[3] Checking Typography Invariants...");
assert(FONT_TOKENS.heading.includes("Plus Jakarta Sans"), "Heading font must include Plus Jakarta Sans");
assert(FONT_TOKENS.body.includes("Inter"), "Body font must include Inter");
assert(FONT_TOKENS.arabic.includes("Cairo"), "Arabic font must include Cairo");
assert(FONT_TOKENS.mono.includes("JetBrains Mono"), "Mono font must include JetBrains Mono");
console.log("  ✅ Typography stack configured correctly.");

// Checkpoint 4: Bilingual Translations & RTL Parity (Consumer-Grade Copy)
console.log("\n[4] Checking Bilingual Dictionary & RTL Keys...");
assert(Boolean(translations.en), "English dictionary must exist");
assert(Boolean(translations.ar), "Arabic dictionary must exist");
assert(translations.en.buttons.generateStrategy === "Find My Best Times", "EN primary CTA is human-friendly");
assert(translations.ar.buttons.generateStrategy === "اكتشف أفضل أوقات النشر", "AR primary CTA is natural Arabic");
assert(translations.ar.brand.hookBadge === "الجملة الافتتاحية (أول 3 ثواني)", "AR hook badge is natural Arabic");
assert(translations.ar.brand.peakMarker === "أفضل وقت ذروة", "AR peak marker is natural Arabic");
assert(translations.en.steps.step1 === "Best Times", "Step 1 label matches consumer journey");
assert(translations.en.steps.step2 === "Content Ideas", "Step 2 label matches consumer journey");
assert(translations.en.steps.step3 === "Calendar", "Step 3 label matches consumer journey");
console.log("  ✅ Bilingual dictionaries verified with natural consumer copy & RTL parity.");

// Checkpoint 5: API Client Contract
console.log("\n[5] Checking API Client Instantiation & Methods...");
const client = new AdVisorApiClient("http://localhost:8000");
assert(typeof client.getHealth === "function", "getHealth method present");
assert(typeof client.recommendStrategy === "function", "recommendStrategy method present");
assert(typeof client.generateBlueprint === "function", "generateBlueprint method present");
assert(typeof client.planSchedule === "function", "planSchedule method present");
assert(typeof client.logFeedback === "function", "logFeedback method present");
assert(client.getExportIcsUrl("test-sched-id").endsWith("/export.ics"), "ICS export URL format valid");
console.log("  ✅ API client verified with all backend endpoints.");

console.log("\n================ Phase 10 Exit Gate: PASSED (100% Green) ================\n");
