/**
 * Automated Contrast Check Script
 * Validates WCAG 2.1 AA/AAA compliance for all AdVisor color tokens per docs/04_system_architecture_and_specs.md §4.1
 */
import { COLOR_TOKENS, evaluateWcagCompliance } from "./tokens";

export interface ContrastAuditResult {
  pair: string;
  foreground: string;
  background: string;
  ratio: number;
  expectedMinRatio: number;
  passed: boolean;
  notes: string;
}

export function runContrastAudit(): { passed: boolean; results: ContrastAuditResult[] } {
  const results: ContrastAuditResult[] = [];

  // 1. Dark Mode Canvas: Primary text on Canvas
  const r1 = evaluateWcagCompliance(COLOR_TOKENS.text, COLOR_TOKENS.bgDeep);
  results.push({
    pair: "Dark Canvas: text on bgDeep",
    foreground: COLOR_TOKENS.text,
    background: COLOR_TOKENS.bgDeep,
    ratio: r1.ratio,
    expectedMinRatio: 7.0, // AAA target
    passed: r1.ratio >= 7.0,
    notes: "Primary text on app canvas meets WCAG AAA",
  });

  // 2. Dark Mode Card: Primary text on Surface
  const r2 = evaluateWcagCompliance(COLOR_TOKENS.text, COLOR_TOKENS.surface);
  results.push({
    pair: "Dark Surface: text on surface",
    foreground: COLOR_TOKENS.text,
    background: COLOR_TOKENS.surface,
    ratio: r2.ratio,
    expectedMinRatio: 7.0, // AAA target
    passed: r2.ratio >= 7.0,
    notes: "Primary text on cards meets WCAG AAA",
  });

  // 3. Dark Mode Muted: Muted text on Surface
  const r3 = evaluateWcagCompliance(COLOR_TOKENS.textMuted, COLOR_TOKENS.surface);
  results.push({
    pair: "Dark Surface: textMuted on surface",
    foreground: COLOR_TOKENS.textMuted,
    background: COLOR_TOKENS.surface,
    ratio: r3.ratio,
    expectedMinRatio: 4.5, // AA target for secondary text
    passed: r3.ratio >= 4.5,
    notes: "Muted text on cards meets WCAG AA",
  });

  // 4. Light Mode: Primary text on Light Canvas
  const r4 = evaluateWcagCompliance(COLOR_TOKENS.light.text, COLOR_TOKENS.light.bg);
  results.push({
    pair: "Light Canvas: text on light bg",
    foreground: COLOR_TOKENS.light.text,
    background: COLOR_TOKENS.light.bg,
    ratio: r4.ratio,
    expectedMinRatio: 7.0, // AAA target
    passed: r4.ratio >= 7.0,
    notes: "Light mode primary text meets WCAG AAA",
  });

  // 5. Light Mode Muted: Muted text on Light Surface
  const r5 = evaluateWcagCompliance(COLOR_TOKENS.light.textMuted, COLOR_TOKENS.light.surface);
  results.push({
    pair: "Light Surface: textMuted on light surface",
    foreground: COLOR_TOKENS.light.textMuted,
    background: COLOR_TOKENS.light.surface,
    ratio: r5.ratio,
    expectedMinRatio: 4.5, // AA target
    passed: r5.ratio >= 4.5,
    notes: "Light mode secondary text meets WCAG AA",
  });

  // 6. Neon Coral Accessibility: Dark text on Coral for small/normal badges
  const r6 = evaluateWcagCompliance(COLOR_TOKENS.text, COLOR_TOKENS.coral);
  results.push({
    pair: "Coral Badge: dark text on coral (small sizes)",
    foreground: COLOR_TOKENS.text,
    background: COLOR_TOKENS.coral,
    ratio: r6.ratio,
    expectedMinRatio: 4.5, // AA target for normal text (< 18px)
    passed: r6.ratio >= 4.5,
    notes: "Dark text on Neon Coral meets WCAG AA for small badges",
  });

  // 7. Neon Coral Accessibility: White text on Coral for large bold CTAs
  const r7 = evaluateWcagCompliance("#FFFFFF", COLOR_TOKENS.coral);
  results.push({
    pair: "Coral CTA: White text on coral (large bold CTAs >= 18px)",
    foreground: "#FFFFFF",
    background: COLOR_TOKENS.coral,
    ratio: r7.ratio,
    expectedMinRatio: 3.0, // AA target for large/bold text
    passed: r7.ratio >= 3.0,
    notes: "White text on Neon Coral meets WCAG AA for large/bold buttons (>=18px)",
  });

  const allPassed = results.every((r) => r.passed);
  return { passed: allPassed, results };
}

// Execute if run directly via Node
if (typeof process !== "undefined" && process.argv[1]?.includes("check_contrast")) {
  const audit = runContrastAudit();
  console.log("\n================ AdVisor WCAG Contrast Audit ================");
  audit.results.forEach((r) => {
    const symbol = r.passed ? "✅ [PASS]" : "❌ [FAIL]";
    console.log(`${symbol} ${r.pair.padEnd(45)} Ratio: ${r.ratio.toFixed(2)}:1 (Min: ${r.expectedMinRatio}:1)`);
  });
  console.log("=============================================================\n");
  if (!audit.passed) {
    process.exit(1);
  }
}
