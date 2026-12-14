# AdVisor — Brand Identity & Color System Specification

> **Version:** 1.0  
> **Brand Name:** AdVisor (Smart Social Media Strategy Assistant)  
> **Core Aesthetic:** Modern AI SaaS, High-Energy Social Pulse, Clean Metric Precision.

---

## 1. Official Color Palette & Hex Codes

### Primary Brand Colors (The Logo Spectrum)

| Color Name | Role & Application | Hex Code | RGB | Tailwind CSS Token |
| :--- | :--- | :--- | :--- | :--- |
| **Royal Blue** | Wave Start (Left leg of 'A') — Data & Trust foundation | `#2563EB` | `rgb(37, 99, 235)` | `blue-600` |
| **Electric Indigo** | Wave Transition / Midpoint — AI Core & Intelligence | `#6366F1` | `rgb(99, 102, 241)` | `indigo-500` |
| **Vibrant Violet** | Wave End (Right leg of 'V') — Creative Vision & Momentum | `#9333EA` | `rgb(147, 51, 234)` | `purple-600` |
| **Neon Coral** | Inner Chevron Arrow (`^`) — High-Intent Action & Growth Peak | `#FF3366` | `rgb(255, 51, 102)` | `rose-500` (custom) |

---

### UI & Surface Palette (Dark & Light Modes)

#### Dark Mode Surfaces (Primary Theme for AI / SaaS Dashboards)
* **Background Deep:** `#0B0F19` (rgb: `11, 15, 25`) — Main app canvas
* **Card / Container Surface:** `#111827` (rgb: `17, 24, 39`) — Floating modules & cards
* **Subtle Border / Stroke:** `#1F2937` (rgb: `31, 41, 55`) — Clean division lines
* **Text High-Contrast:** `#F9FAFB` (rgb: `249, 250, 251`) — Headings & primary data
* **Text Muted:** `#9CA3AF` (rgb: `156, 163, 175`) — Labels, subtext & metadata

#### Light Mode Surfaces (Proposals, Pitch Decks & Marketing Sites)
* **Background Pure:** `#FFFFFF` (rgb: `255, 255, 255`) — Clean paper canvas
* **Surface Neutral Off-White:** `#F8FAFC` (rgb: `248, 250, 252`) — Section fills & cards
* **Card Border:** `#E2E8F0` (rgb: `226, 232, 240`) — Clean structural framing
* **Text Primary Slate:** `#0F172A` (rgb: `15, 23, 42`) — Primary text & headings
* **Text Secondary:** `#64748B` (rgb: `100, 116, 139`) — Explanatory paragraphs

---

## 2. Gradient Definitions (CSS & SVG)

### CSS Linear Gradient
Used across hero sections, progress indicators, and UI borders:
```css
/* Linear Gradient (Angle: 135deg - Diagonal Left to Right) */
background: linear-gradient(135deg, #2563EB 0%, #6366F1 50%, #9333EA 100%);
```

### SVG Linear Gradient Markup
Used inside vector definitions (`<defs>`) for rendering the logo ribbon:
```xml
<linearGradient id="advisorWaveGradient" x1="0%" y1="0%" x2="100%" y2="100%">
  <stop offset="0%" stop-color="#2563EB" />
  <stop offset="50%" stop-color="#6366F1" />
  <stop offset="100%" stop-color="#9333EA" />
</linearGradient>
```

---

## 3. UI Application Rules (The 60 - 30 - 10 Ratio)

1. **60% Dominant (Canvas / Surfaces):**
   * Dark background (`#0B0F19`) or Clean White (`#FFFFFF`).
   * Never saturate large background containers with raw color gradients.

2. **30% Structural & Informational (The Wave Spectrum):**
   * Section headers, active navigation tabs, interactive card outlines, progress timelines, and data charts use the **Royal Blue ➔ Violet** spectrum.

3. **10% High-Impact Accent (Neon Coral `#FF3366`):**
   * **Strictly reserved for key actions and growth highlights:**
     * The primary conversion CTA (`Auto-Schedule`, `Generate Strategy`).
     * The 3-second Hook indicators in the content blueprint.
     * Peak viral data points in analytics charts.
     * Notification badges and live status alerts.

---

## 4. Typography Pairing Recommendations

* **Headings & Key Metrics:** `Plus Jakarta Sans` or `Inter` (Font-weight: `700`, `800`) — Clean, geometric tech feel.
* **Body Text (English):** `Inter` (Font-weight: `400`, `500`) — Optimal clarity at standard UI sizes.
* **Body Text & Headings (Arabic):** `Cairo` or `Tajawal` (Font-weight: `600`, `700`) — Matches the soft, rounded geometry of the logo mark.
* **Data, Formulas & Timestamps:** `JetBrains Mono` or `Fira Code` — High legibility for metrics and technical logs.