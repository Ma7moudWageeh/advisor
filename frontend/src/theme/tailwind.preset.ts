/**
 * AdVisor — Tailwind CSS Preset
 * Enforces the 60-30-10 color system, Wave gradient, and typography tokens.
 */
import type { Config } from "tailwindcss";
import { COLOR_TOKENS, FONT_TOKENS } from "./tokens";

export const advisorPreset: Partial<Config> = {
  theme: {
    extend: {
      colors: {
        // Dark Mode (60% Canvas & Containers)
        "av-bg-deep": COLOR_TOKENS.bgDeep,
        "av-surface": COLOR_TOKENS.surface,
        "av-border": COLOR_TOKENS.border,
        "av-text": COLOR_TOKENS.text,
        "av-text-muted": COLOR_TOKENS.textMuted,

        // The Wave Spectrum (30% Structural & Informational)
        "av-blue": COLOR_TOKENS.blue,
        "av-indigo": COLOR_TOKENS.indigo,
        "av-violet": COLOR_TOKENS.violet,

        // High-Impact Accent (10% Strictly Reserved)
        "av-coral": COLOR_TOKENS.coral,

        // Light Mode Surfaces
        "av-l-bg": COLOR_TOKENS.light.bg,
        "av-l-surface": COLOR_TOKENS.light.surface,
        "av-l-border": COLOR_TOKENS.light.border,
        "av-l-text": COLOR_TOKENS.light.text,
        "av-l-text-muted": COLOR_TOKENS.light.textMuted,
      },
      backgroundImage: {
        "av-wave": COLOR_TOKENS.waveGradient,
      },
      fontFamily: {
        heading: [...FONT_TOKENS.heading],
        body: [...FONT_TOKENS.body],
        arabic: [...FONT_TOKENS.arabic],
        mono: [...FONT_TOKENS.mono],
      },
      boxShadow: {
        "av-glow": "0 0 20px -5px rgba(99, 102, 241, 0.25)",
        "av-coral-glow": "0 0 20px -3px rgba(255, 51, 102, 0.4)",
        "2xs": "0 1px 2px 0 rgba(15, 23, 42, 0.04)",
        "xs": "0 1px 3px 0 rgba(15, 23, 42, 0.06)",
        "card": "0 4px 20px -4px rgba(15, 23, 42, 0.06)",
      },
    },
  },
};

export default advisorPreset;
