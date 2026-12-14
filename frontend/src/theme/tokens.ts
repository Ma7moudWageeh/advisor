/**
 * AdVisor — Design Tokens & Brand System
 * Source of truth: docs/02_brand_guidelines.md & docs/04_system_architecture_and_specs.md §4.1
 */

export const COLOR_TOKENS = {
  // Layered SaaS Theme (60% Dominant Canvas & Surfaces)
  canvas: "#F8FAFC",      // Soft Slate Canvas
  bgDeep: "#F8FAFC",      // Canvas alias
  surface: "#FFFFFF",     // Crisp White Cards & Panels
  border: "#E2E8F0",      // Slate border / dividers
  text: "#0F172A",        // Dark Slate text
  textMuted: "#64748B",   // Slate muted text

  // The Wave Spectrum (30% Structural & Informational)
  blue: "#2563EB",        // Royal Blue — Wave Start
  indigo: "#6366F1",      // Electric Indigo — Wave Transition / Midpoint
  violet: "#9333EA",      // Vibrant Violet — Wave End
  waveGradient: "linear-gradient(135deg, #2563EB 0%, #6366F1 50%, #9333EA 100%)",

  // High-Impact Accent (10% Strictly Reserved)
  // Permitted strictly for:
  // 1. Primary conversion CTAs ("Generate Strategy", "Auto-Schedule")
  // 2. "3-Second Hook" badge and hook underline accent
  // 3. Rank-1 peak data point (single peak heatmap cell, peak dots)
  // 4. Live failure/alert badges
  coral: "#FF3366",       // Neon Coral

  // Light Mode Surfaces (Marketing, Proposals & PDF export)
  light: {
    bg: "#F8FAFC",
    surface: "#FFFFFF",
    border: "#E2E8F0",
    text: "#0F172A",
    textMuted: "#64748B",
  },
} as const;

export const FONT_TOKENS = {
  heading: ["Plus Jakarta Sans", "Inter", "sans-serif"],
  body: ["Inter", "sans-serif"],
  arabic: ["Cairo", "Tajawal", "sans-serif"],
  mono: ["JetBrains Mono", "Fira Code", "monospace"],
} as const;

export const BRAND_RULES = {
  canvasDominancePct: 60,
  waveSpectrumPct: 30,
  coralAccentPct: 10,
  coralAllowedComponents: [
    "primary_conversion_cta",
    "hook_3s_badge",
    "hook_underline_accent",
    "peak_rank_1_marker",
    "live_alert_badge",
  ] as const,
  coralDisallowedUses: [
    "general_background_fill",
    "secondary_button",
    "regular_badge",
    "decorative_gradient",
  ] as const,
};

/**
 * Computes WCAG 2.1 relative luminance for a given hex color.
 */
export function getRelativeLuminance(hex: string): number {
  const cleanHex = hex.replace("#", "");
  const r = parseInt(cleanHex.substring(0, 2), 16) / 255;
  const g = parseInt(cleanHex.substring(2, 4), 16) / 255;
  const b = parseInt(cleanHex.substring(4, 6), 16) / 255;

  const toLinear = (c: number) =>
    c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);

  const R = toLinear(r);
  const G = toLinear(g);
  const B = toLinear(b);

  return 0.2126 * R + 0.7152 * G + 0.0722 * B;
}

/**
 * Computes WCAG 2.1 contrast ratio between two hex colors (X : 1).
 */
export function getContrastRatio(hex1: string, hex2: string): number {
  const lum1 = getRelativeLuminance(hex1);
  const lum2 = getRelativeLuminance(hex2);
  const brightest = Math.max(lum1, lum2);
  const darkest = Math.min(lum1, lum2);
  return (brightest + 0.05) / (darkest + 0.05);
}

/**
 * Evaluates WCAG compliance against AA and AAA standards.
 */
export function evaluateWcagCompliance(foreground: string, background: string) {
  const ratio = getContrastRatio(foreground, background);
  return {
    ratio: Math.round(ratio * 100) / 100,
    normalTextAA: ratio >= 4.5,
    largeTextAA: ratio >= 3.0,
    normalTextAAA: ratio >= 7.0,
    largeTextAAA: ratio >= 4.5,
  };
}
