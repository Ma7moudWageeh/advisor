# AdVisor: Market Readiness

## 1. Value Proposition

Content planning on social media is currently fragmented, slow, and based on guesswork. Solo creators, freelance social media managers, and agency content teams waste hours every week guessing when to post, what format to prioritize, and what topics to write, often switching between multiple disconnected tools.

**AdVisor** solves this by unifying data-driven strategy and content creation inside a single bilingual (Arabic and English) workflow:
* **Target Audience:**
  * **Freelancers and Social Media Managers:** Professionals managing weekly content calendars who need to deliver faster, data-backed plans.
  * **Content Creators:** Individuals looking to grow consistently without spending hours on trial-and-error scheduling and writer's block.
  * **Marketing and Content Agencies:** Teams producing high-volume weekly content across multiple client accounts who need an accelerator to streamline strategy and drafting.
* **Core Value Delivered:** Instead of relying on guesswork, AdVisor uses a classical Machine Learning engine (three parallel LightGBM ensembles evaluating 504 weekly time and format slots with P10-P90 confidence bands and TreeSHAP explanations) to determine *when* and *what format* to publish, then pairs those insights with an LLM Content Studio to generate executable weekly posts (hooks, scripts or slide outlines, captions, and hashtags) ready to schedule in one place.

---

## 2. Competitor Comparison

No single direct competitor currently unifies multi-platform ML timing/format prediction with explainable confidence bands and full localized Arabic/English content generation in one pipeline. Today, target users rely on fragmented partial alternatives:

* **Native Platform Tools (e.g., Meta Business Suite):** Free and convenient for manual scheduling, but strictly locked to Meta platforms (Instagram and Facebook), offering neither predictive ML posting times nor actual content generation.
* **General-Purpose AI Chatbots (e.g., ChatGPT):** Useful for generic brainstorming, but blind to engagement timing data, format mix distributions, and structured weekly calendar workflows.
* **Global Scheduling Platforms (e.g., Buffer, Hootsuite, Metricool):** Primarily built for scheduling and historical reporting; they are expensive for individual creators and freelancers in emerging markets, lack transparent TreeSHAP/quantile-band timing predictions, and do not connect mathematical timing decisions directly to tailored bilingual creative blueprints.

| Capability | AdVisor | Meta Business Suite | General LLMs (e.g., ChatGPT) | Global Schedulers (Buffer / Metricool) |
| :--- | :--- | :--- | :--- | :--- |
| **Multi-Platform Support** | Instagram & TikTok (X planned next) | Meta platforms only (IG/FB) | Platform-agnostic (text only) | Multi-platform |
| **ML-Based Posting Time & Format Prediction** | Yes (504-slot LightGBM grid) | No (manual guesswork) | No | Limited historical heuristics |
| **Explainable Predictions (TreeSHAP + P10-P90)** | Yes | No | No | No |
| **Generates Executable Weekly Content** | Yes (Hooks, scripts/slides, captions, hashtags) | No | Generic text only (unlinked to timing) | Limited caption helpers |
| **Bilingual Arabic & English RTL Experience** | Native | Partial | Prompt-dependent | Mostly English-centric |

**Key Differentiators:**
1. **Cross-Platform Beyond Meta:** Supports both Instagram and TikTok today, with expansion planned for X and additional social channels.
2. **End-to-End Content Generation, Not Just Hints:** Produces ready-to-execute posts tailored to the user's brief and predicted formats, rather than stopping at basic scheduling or generic tips.
3. **Data-Backed Timing Transparency:** Shows *why* specific times and formats are recommended via TreeSHAP attribution and calibrated P10-P90 ranges.

---

## 3. Business and Sustainability Model

AdVisor is designed around a **Freemium Tiered Subscription** model (serving both **B2C** and **B2B** segments) paired with a **Decoupled AI Cost Architecture** to protect long-term unit economics. For the full visual overview, see the official English Business Model Canvas: [`docs/AdVisor_BMC.pdf`](AdVisor_BMC.pdf) ([PNG Preview](AdVisor_BMC.png)).

### Subscription Structure & B2C vs. B2B Data Policy
*(Final pricing tiers will be calibrated after open-beta usage validation.)*
1. **Free Starter Tier (B2C Acquisition Funnel):** Fast self-service onboarding allowing new freelancers and solo creators to test the workflow, explore timing insights, and experience the speed boost firsthand with zero friction before upgrading.
2. **Flexible B2C Plans (Solo Creators & Freelancers):** Standalone subscriptions on short cycles (monthly or every 2 months) unlocking full weekly content planning and multi-platform workflow support. **B2C freelancers and solo creators use the platform normally as a standard SaaS tool, with no mandatory requirement to share historical page Access Tokens for model training.**
3. **B2B Agency Contracts (Marketing Agencies & Companies):** Dedicated team plans with a minimum 3-month (quarterly) or annual commitment, dedicated onboarding, and multi-brand account management. **Historical Access Token data collection for ML retraining applies to B2B marketing agencies:** connecting historical social media Access Tokens (anonymized and aggregated with consent) is part of B2B agency onboarding to enable deeper tailored agency analytics and continuous LightGBM model improvement.

### Cost Sustainability & Unit Economics
* **Near-Zero Marginal ML Inference Cost:** The LightGBM prediction engine runs locally on standard CPU infrastructure in milliseconds per request, making core timing and format recommendations highly scalable and inexpensive to serve.
* **Separated LLM API Costs:** External LLM API/token usage is billed separately from the base platform subscription (via Usage Credits or Bring-Your-Own-Key options). Decoupling variable token consumption from fixed subscription fees ensures predictable gross margins and prevents heavy content-generation workloads from eroding platform sustainability.

---

## 4. Clearly Stated Limitations

To maintain engineering transparency, the current version of AdVisor has the following known limitations:

1. **Training Dataset Scale:** Although the ML pipeline is trained strictly on real observed Instagram and TikTok records with zero synthetic rows, expanding the dataset volume across more niches, account sizes, and longer time windows is required to further improve prediction accuracy and generalization.
2. **Meta Business Verification for Live Auto-Publishing:** The automated publishing flow and scheduling architecture are prepared on the application side, but activating live direct auto-publishing requires official Meta Business Verification (a registered commercial business entity and Meta App Review approval), along with equivalent platform approvals for TikTok. Until verified, users manage and export their finalized weekly schedule directly from the calendar.
3. **Platform Coverage Expansion:** Current models and workflows cover Instagram and TikTok; support for X and additional platforms is scheduled for the next release phase.
4. **Probabilistic Forecasting Nature:** P10-P90 intervals represent calibrated statistical performance ranges based on historical engagement signals rather than guaranteed viral outcomes.
