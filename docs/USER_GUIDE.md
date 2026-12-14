# AdVisor: End-User Guide (`docs/USER_GUIDE.md`)

Welcome to **AdVisor**, your bilingual (English & Arabic RTL) AI social media strategy and content planning workspace for **Instagram** and **TikTok**.

AdVisor guides you through a focused 3-step workflow:
1. **Best Times & Format Mix:** Run the deterministic LightGBM engine to discover your peak weekly posting slots, ideal content format split, and key performance drivers.
2. **Content Ideas (AI Content Studio):** Fuse your ML timing/format strategy with your brand brief to generate 5 to 7 tailored weekly posts, edit inline, regenerate individual posts, and mark posts as ready.
3. **Calendar:** Organize approved posts in a 7-day visual grid or chronological list, reschedule days/times or cross-post to both platforms, and export your finalized weekly schedule.

---

## Language & RTL Switching (English / Arabic)

At any point in the application, click the **العربية / English** button in the top-right corner of the navigation bar:
- Switches all interface copy, day names, 12-hour timestamps, and labels between English and Arabic.
- Automatically flips page direction (`dir="ltr"` / `dir="rtl"`), logical spacing, and directional icons.
- Saves your language preference in browser `localStorage` so your next session opens in the same language.
- Note: In Step 2 (Content Studio), you can also choose the **Content Language** (`English` or `العربية`) independently of the UI language if you manage bilingual client accounts.

---

## Step 1: Best Times & Format Mix

Open the **Best Times** tab (default landing view) to configure your account profile and generate a data-backed publishing strategy.

### 1.1 Account & Campaign Setup
Fill in the five setup controls:
1. **Platform:** Toggle between **Instagram** or **TikTok**.
2. **Niche / Industry:** Choose the vertical closest to your account:
   - `E-Commerce & Online Shop` (`ecommerce`)
   - `B2B & Software` (`b2b_saas`)
   - `Fitness & Wellness` (`fitness`)
   - `Creators & Personal Brand` (`creators`)
3. **Followers:** Enter your current follower count (minimum `1`, up to `100,000,000`; defaults to `12,500` in the form and `10,000` on the backend cold-start prior if omitted).
4. **Audience Timezone:** Select your primary audience city/timezone:
   - `Cairo (Egypt)` (`Africa/Cairo`)
   - `Riyadh (Saudi Arabia)` (`Asia/Riyadh`)
   - `Dubai (UAE)` (`Asia/Dubai`)
   - `London (UK)` (`Europe/London`)
   - `New York (US East)` (`America/New_York`)
5. **Weekly Goal (Campaign Target):** Choose one of the three independent ML optimization objectives:
   - **Grow Reach & Views (`reach_discovery`):** Optimizes for `S_reach` (broad discovery and views).
   - **Get More Saves (`engagement_saves`):** Optimizes for `S_save` (bookmark-worthy educational or reference content).
   - **Boost Comments & Shares (`audience_loyalty`):** Optimizes for `S_loyalty` (conversations, replies, and community shares).

Click **Find My Best Times** to query the backend LightGBM engine (`POST /api/v1/strategy/recommend` + `GET /api/v1/strategy/{strategy_id}/grid`). If you want to explore the layout before connecting to the backend, click **Try a Sample Plan** in the empty state card.

### 1.2 Reading Your Strategy Dashboard
Once computed, Step 1 displays four interactive panels:

1. **Top 5 Peak Windows (`TopWindowsList`):**
   - Ranks the 5 highest-scoring `(day, hour, format)` combinations out of all **504 weekly candidates** (`7 days x 24 hours x 3 formats`).
   - **Rank #1 (Best Peak Slot)** is highlighted with the Neon Coral (`#FF3366`) peak marker; ranks 2 to 3 are labeled strong/great windows and ranks 4 to 5 as reliable secondary windows.
   - Underneath each slot, the model computes calibrated **P10-P90 quantile prediction intervals**, a **confidence score** (`0.0` to `1.0`, blending `K=10` ensemble agreement and P10-P90 interval sharpness), and expected lift vs. the weekly grid mean.
   - Click any of the 5 cards to highlight that exact slot on the 7x24 heatmap below.

2. **Recommended Format Mix (`FormatSplitDonut`):**
   - Displays the optimal share of **Reels**, **Carousels**, and **Static Posts** (`sum = 100%`).
   - Enforces a **10% minimum diversity floor** per format (`min_format_share >= 0.10`) so no channel format is starved to zero.

3. **Weekly Activity Heatmap (`TimingHeatmap`):**
   - Interactive **7 days x 24 hours** grid color-coded from quiet (light slate/blue) to high activity (indigo/purple), with the single **Rank #1 Peak Slot** marked in Neon Coral (`#FF3366`) with a lightning icon.
   - Use the top-right **Format Filter Pills** (`All Formats`, `Reel`, `Carousel`, `Post`) to inspect timing heatmaps for a specific content format.
   - Hover or click any cell to inspect its day, local 12-hour time, activity tier, and recommended format in the bottom live preview pill.

4. **What Matters Most (TreeSHAP Explanation, `ImportanceBars`):**
   - Breaks down which pre-publication feature families drive predicted performance for your chosen goal using normalized LightGBM **TreeSHAP** attributions (`sum = 100%`):
     - **Timing:** Day of week and local audience hour.
     - **Format:** Reel vs. Carousel vs. Static Post selection.
     - **Opening Hook:** Length, numbers, questions, and punctuation in the opening line.
     - **Niche:** Industry-specific audience behavior.
     - **Hashtags:** Hashtag count and caption density.

When ready, click **Write This Week's Posts** at the bottom of the dashboard to carry your strategy directly into Step 2.

---

## Step 2: Content Ideas (AI Content Studio)

The **Content Ideas** tab pairs your ML-selected time slots and format quotas with your creative brief to draft a complete weekly slate of posts.

### 2.1 Brief & Generation Controls
At the top of the studio:
- **Brand Brief / Strategic Note (Optional):** Describe your brand, product launch, offer, tone, or weekly focus (up to `1,500` characters). Leave blank if you want general niche-aligned posts.
- **Content Language:** Select `English` or `العربية` for the generated scripts, hooks, captions, and hashtags.
- **Number of Posts:** Choose `5`, `6` (default), or `7` posts for the week.
- Click **Write This Week's Posts** (or **Regenerate Plan** if a plan already exists).
  - When a Groq / OpenAI-compatible API key is configured (`LLM_ENABLED=true`), AdVisor generates tailored 4-part blueprints and automatically validates format fidelity (e.g., no carousel slide markers inside static posts) and cross-post uniqueness.
  - When running offline (`LLM_ENABLED=false`) or if the upstream gateway times out, AdVisor automatically generates a clean 7-angle deterministic fallback plan so your workflow is never blocked.

### 2.2 Reviewing Your 6 Generated Posts
Each post card displays:
- **Scheduled Day, 12-Hour Time, Platform Badge, Format Badge, and Status Pill** (`Needs Review`, `Ready`, or `Scheduled`).
- **4-Part Content Blueprint:**
  1. **Goal (`objective`):** Why this post exists in the weekly arc.
  2. **Opening Hook (First 3s, `hook_3s`):** Highlighted with the Neon Coral hook badge for immediate scroll-stopping clarity.
  3. **Script / Slides (`visual_body`):** Scene-by-scene Reel beats, slide-by-slide Carousel outline, or single-frame visual direction for Static Posts.
  4. **Call to Action (`cta`):** Goal-aligned closing prompt (save, share, comment, or follow).
- **Caption & Hashtags:** Full copy plus `#`-formatted hashtags with a one-click **Copy Caption** button (`Copied!` confirmation).

### 2.3 Editing, Regenerating & Marking Ready
Every post card gives you full editorial control:
- **Manual Inline Edit (`Edit`):** Modify `Platform` (`Instagram`, `TikTok`, or `Cross-post on Both`), `Format` (`Reel`, `Carousel`, `Post`), `Opening Hook`, `Script / Slides`, `Call to Action`, `Caption`, and `Hashtags` (space- or comma-separated; missing `#` prefixes are normalized automatically). Click **Save** (`PATCH /api/v1/content-plan/posts/{post_id}`) or **Cancel**.
- **Regenerate Single Post (`Rewrite`):** Click **Rewrite** to open an inline feedback box (optional instruction up to `600` characters, e.g., *"Make the opening hook shorter and highlight our weekend discount"*). Submitting calls `POST /api/v1/content-plan/posts/{post_id}/regenerate` to rewrite *only* that post while passing sibling hooks to avoid duplication.
- **Mark as Ready (`Mark as Ready`):** Toggles the post status between `Needs Review` (`draft`) and `Ready` (`approved`). The sticky progress bar at the top tracks how many posts are ready (e.g., `4 / 6 posts ready`).
- **Send to Calendar:**
  - Click **Schedule Ready Only (`N`)** to push only approved posts to Step 3.
  - Click **Add to My Calendar** to approve and schedule the entire weekly slate at once and move directly to Step 3.

---

## Step 3: Content Calendar

The **Calendar** tab lets you visualize, fine-tune, and export your scheduled weekly posts.

### 3.1 Views & Platform Filters
- **Grid View vs. List View:** Switch between a **7-day visual week board** (Monday through Sunday columns) and a **chronological List View** showing full day names, 12-hour times, format/platform badges, and opening hooks.
- **Platform Filter Pills:** Filter posts by **All Platforms**, **Instagram**, or **TikTok**. Posts marked **Cross-post on Both** (`both`) appear under both Instagram and TikTok filters.

### 3.2 Inspecting & Rescheduling Posts
Click any post tile (in Grid View) or row (in List View) to open the **Post Details & Reschedule** slide-over drawer:
- **Change Day (`day_of_week`):** Move the post to any day of the week (Monday through Sunday).
- **Change Time (`time_slot`):** Select any hour of the day (`00:00` to `23:00`, displayed in localized 12-hour format).
- **Change Platform:** Switch between `Instagram`, `TikTok`, or `Cross-post on Both`.
- **Inspect Full Blueprint & Copy Caption:** Review the 3-second hook, script/slides, caption, hashtags (with one-click copy), and CTA.
- **Mark Ready to Publish:** Toggle the post between `Scheduled` (`scheduled`) and `Ready to Publish` (`published_queued`) to track final publishing readiness. All changes save immediately via `PATCH /api/v1/content-plan/posts/{post_id}`.

### 3.3 Exporting Your Schedule
Click **Export Schedule** in the Calendar header to choose between two export actions:
1. **Copy Text Summary:** Copies a clean, human-readable weekly digest (day, time, platform, format, hook, caption, and hashtags) straight to your clipboard for sharing in WhatsApp, Slack, Notion, or Google Docs.
2. **Download Schedule File (`advisor-weekly-schedule.json`):** Downloads the structured multi-platform publishing queue (`schema_version: "2.0-publishing-queue"`) from `GET /api/v1/automation/queue`. Posts configured as `Cross-post on Both` automatically expand into separate `instagram` and `tiktok` jobs with `cross_posted: true`.

---

## Input Validation & Error Handling

AdVisor validates inputs on both the client and FastAPI/Pydantic backend so malformed data never breaks your workflow:

| Area | Input / Constraint | How AdVisor Handles It |
| :--- | :--- | :--- |
| **Followers (`follower_count`)** | Must be a non-negative integer (`>= 1` in UI, `>= 0` in API). | Non-numeric or `< 1` input in the UI clamps cleanly (`Math.max(1, ...)`). Omitting `follower_count` in the API falls back to the `10,000` cold-start prior. |
| **Audience Timezone** | Valid IANA timezone string (e.g., `Africa/Cairo`). | UI restricts selection to verified IANA timezones; API rejects unknown timezones with HTTP `422 VALIDATION_ERROR`. |
| **Format Diversity Floor** | `min_format_share` must be within `[0.10, 0.30]`. | Enforced automatically at `0.10` in the UI; API requests below `0.10` return HTTP `422` to preserve content diversity. |
| **Brand Brief (`brand_brief`)** | Optional; max `1,500` characters. | Empty or whitespace-only briefs are normalized to `null` (generates niche-based ideas). Inputs exceeding `1,500` characters are rejected by API validation (`422`). |
| **Weekly Post Count (`num_posts`)** | Integer between `5` and `7`. | UI dropdown restricts choices to `5`, `6`, or `7` posts; API enforces `ge=5, le=7`. |
| **Inline Post Edits** | `hook_3s` (`3..300` chars), `objective` (`3..1000`), `visual_body` (`3..4000`), `cta` (`2..500`), `caption` (`3..3000`), `time_slot` (`HH:MM`). | Hashtags are automatically split on spaces/commas and prefixed with `#`. Violating field lengths or time format returns HTTP `422` and displays an inline warning banner without discarding your draft. |
| **Single-Post Rewrite Instruction** | Optional; max `600` characters. | Empty instructions trigger a fresh variation without custom notes; instructions over `600` chars are rejected (`422`). |
| **Backend Unreachable / Network Error** | API offline, timeout, or `5xx` error. | Displays a calm amber notice banner (*"Couldn't connect right now. Please try again in a moment."*). On Step 1, AdVisor automatically loads a realistic sample strategy so you can keep inspecting the UI. |
| **LLM Gateway Unavailable / Rate-Limited** | `LLM_ENABLED=false`, invalid key, or Groq timeout. | The backend seamlessly switches to its deterministic bilingual 7-angle template bank (`generation_source: "fallback"`) instead of failing the request. |
