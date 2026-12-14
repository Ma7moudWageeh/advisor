# Datasets & Data Provenance (`docs/DATA_SOURCES.md`)

AdVisor enforces **Principle P2 (Real Data Only)** and **Principle P5 (Explicit Data Provenance & Differential Weighting)**. Randomly generated synthetic datasets are strictly prohibited and rejected at ingestion time by [`ml_engine/ingestion/schema_validator.py`](../ml_engine/ingestion/schema_validator.py).

---

## 1. Multi-Source Real Data Fusion (3-Tier Architecture)

To solve the industry-wide problem that Instagram does not publicly expose private post `saves` or `reach` counts (while TikTok publicly exposes `collect_count` for saves and `play_count` as a views/reach proxy), AdVisor fuses three distinct real-data tiers into a single canonical schema defined in [`data/schemas/unified_schema.yaml`](../data/schemas/unified_schema.yaml):

| Tier | Dataset / Corpus | Platform | Source Attribution & Location | Provenance Tag | Sample Weight | Active Rows (Bundle) | Key Native Columns | Role in Pipeline |
|:---:|:---|:---:|:---|:---:|:---:|:---:|:---|:---|
| **Tier A** | **Instagram Insights Anchor** | Instagram | Aman Kharwal 119-post Instagram Insights export (`amankharwal_insights`), bundled at [`data/raw/tier_a_instagram_insights/`](../data/raw/tier_a_instagram_insights/) (`instagram_insights_119.csv`, `instagram_data_dates.csv`) | `instagram_insights` (`observed`) | `1.0` | **119** | `Impressions`, `From Home`, `From Hashtags`, `From Explore`, `From Other`, `Saves`, `Comments`, `Shares`, `Likes`, `Profile Visits`, `Follows`, `Caption`, `Hashtags`, `Date` | Calibration anchor for fitting the `HurdleSavesModel` and `RidgeReachModel` on true private Insights metrics. |
| **Tier B** | **Open TikTok Corpus** | TikTok | Loader ([`tier_b_loader.py`](../ml_engine/ingestion/tier_b_loader.py)) ingests public TikTok corpora (Shofo 50K, TikTok-200K, TikTok-10M subset) placed in `data/raw/tier_b_tiktok/`, with an offline 12-post EN/AR multi-niche seed corpus when no external dump is present. | `tiktok_public` (`observed`) | `1.0` | **12** | `aweme_id`, `author_id`, `follower_count`, `create_time`, `desc`, `hashtags`, `digg_count`, `comment_count`, `share_count`, `collect_count` (`-> saves`), `play_count` (`-> reach`) | Observed short-video (`reel`) timing, engagement, saves (`collect_count`), and reach (`play_count`) across all 4 niches. |
| **Tier C** | **Public Instagram Metadata** | Instagram | Loader ([`tier_c_loader.py`](../ml_engine/ingestion/tier_c_loader.py)) ingests public Instagram metadata dumps (Spanish Influencers ~4.8K posts, Apify public archive ~14.2K posts) placed in `data/raw/tier_c_instagram_public/`, with an offline 36-post multi-format seed corpus across 4 niches & 3 formats when no external dump is present. | `instagram_public` (`calibrated`) | `0.5` | **36** | `post_id`, `account_id`, `follower_count`, `timestamp`, `format_type`/`type` (`reel`, `carousel`, `static`), `caption`, `hashtags`, `likes`, `comments`, `shares`, `views` | Provides Instagram format contrast (`reel`, `carousel`, `static`), timing, and captions. Unobserved `saves` and `reach` are imputed via Tier A calibration. |

> **Attribution & URL Note:** The repository references external Tier B/C research corpora by canonical corpus name (Aman Kharwal Instagram Insights export, Shofo 50K / TikTok-200K / TikTok-10M, Spanish Influencers Instagram dataset, and Apify public Instagram metadata) rather than hardcoding fragile third-party scraping URLs. The compact Tier A Insights CSVs (`< 200 KB` total) are bundled directly in `data/raw/tier_a_instagram_insights/` so the full calibration and training pipeline is reproducible out of the box.

### Raw Files Bundled in `data/raw/tier_a_instagram_insights/`

| File | Shape (Rows × Cols) | Usage |
|:---|:---:|:---|
| `instagram_insights_119.csv` | `119 × 13` | Primary Tier A Insights table (`Impressions`, `Saves`, `Comments`, `Shares`, `Likes`, `Caption`, `Hashtags`, traffic breakdown). |
| `instagram_data_dates.csv` | `176 × 15` | Supplies aligned UTC publication `Date` values for Tier A records (plus `Conversion Rate`). |
| `instagram_reach.csv` | `100 × 8` | Reference reach table (`USERNAME`, `Caption`, `Followers`, `Hashtags`, `Time since posted`, `Likes`). |

---

## 2. Active Unified Dataset Telemetry

Verified directly from [`data/processed/manifest.json`](../data/processed/manifest.json) and `python -m ml_engine.inspect_metrics`:

- **Schema Version:** `1.0.0`
- **Total Unified Training Rows:** `167` (`0` duplicate rows dropped on `post_id`)
- **Niche Coverage Rate:** `100%` (`1.0`, rows below lexicon confidence threshold `0.35` are dropped during ingestion)
- **Prohibited Synthetic Rows:** `0` (verified by `SchemaValidator.PROHIBITED_SOURCES` blocking `kaggle_synthetic`, `synthetic_30k`, `random_generator`, `mock_synthetic`, and any substring matching `synthetic`)
- **SHA-256 (`unified_posts.parquet`):** `ca663f13812a2f96f17aa4eb6d9323d5ed170dc5302d164aa146bd60f85068f3`

### Distribution Breakdown (`n = 167`)

| Dimension | Breakdown |
|:---|:---|
| **Provenance** | Observed (`w = 1.0`): **131** (`78.4%`) · Calibrated (`w = 0.5`): **36** (`21.6%`) |
| **Platform** | Instagram: **155** (`92.8%`) · TikTok: **12** (`7.2%`) |
| **Business Niche** | Creators: **131** (`78.4%`) · E-Commerce: **12** (`7.2%`) · B2B SaaS: **12** (`7.2%`) · Fitness: **12** (`7.2%`) |
| **Media Format** | Static: **131** (`78.4%`) · Reel: **24** (`14.4%`) · Carousel: **12** (`7.2%`) |

---

## 3. Data Cleaning, Normalization, Calibration & Target Pipeline

The end-to-end data pipeline runs deterministically in four stages:

### Stage 1: Ingestion, Lexicon Niche Labeling & Schema Validation
- **Source:** [`ml_engine/ingestion/schema_validator.py`](../ml_engine/ingestion/schema_validator.py), [`niche_assigner.py`](../ml_engine/ingestion/niche_assigner.py)
- Loads Tier A, Tier B, and Tier C into the 21-column canonical contract in `data/schemas/unified_schema.yaml`.
- **Niche Labeling:** Unlabeled Tier B/C posts are scored against the bilingual EN/AR keyword and hashtag lexicon in [`data/seeds/niche_keywords.yaml`](../data/seeds/niche_keywords.yaml) (hashtags receive `2.0x` weight). Posts below `confidence_threshold = 0.35` are dropped rather than guessed.
- **Deduplication & UTC Enforcement:** Deduplicates strictly on `post_id` (keeping first occurrence), enforces timezone-aware UTC `post_timestamp`, validates all canonical enums (`platform`, `business_niche`, `format_type`, `data_source`, `saves_source`, `reach_source`), and enforces P5 sample-weight invariants (`1.0` observed, `0.5` calibrated).
- **Outputs:** `data/processed/unified_posts.parquet` and `data/processed/manifest.json`.

### Stage 2: Pre-Publication Feature Extraction
- **Source:** [`ml_engine/preprocessing/timezone_utils.py`](../ml_engine/preprocessing/timezone_utils.py), [`hook_extractor.py`](../ml_engine/preprocessing/hook_extractor.py), [`feature_builder.py`](../ml_engine/preprocessing/feature_builder.py)
- Shifts UTC timestamps to local audience timezone (default `Africa/Cairo`) and computes cyclical sin/cos coordinates for 24-hour clock and 7-day week.
- Extracts the bilingual (English + Arabic RTL) 3-second hook (first line/sentence, capped at `125` characters) and 8 caption/hashtag metrics.
- Enforces **Principle P3 (Zero Data Leakage)**: post-publication signals (`likes`, `comments`, `shares`, `saves`, `reach`, `impressions`, `views`) are strictly blocked from predictor matrix $\mathbf{X}$.

### Stage 3: Tier A Calibration & Tier C Imputation
- **Source:** [`ml_engine/calibration/apply_calibration.py`](../ml_engine/calibration/apply_calibration.py), [`hurdle_saves.py`](../ml_engine/calibration/hurdle_saves.py), [`ols_reach.py`](../ml_engine/calibration/ols_reach.py)
- Fits two calibration models **strictly on Tier A** (`n = 119` observed Instagram Insights posts) using 10 shared calibration features (`log_likes`, `log_comments`, `hashtag_count`, `log_caption_words`, `is_reel`, `is_carousel`, `is_static_image`, `sin_hour`, `cos_hour`, `log_followers`):
  1. **`HurdleSavesModel`** (two-part Logistic + Ridge OLS on $\ln(1 + y)$ with Duan smearing; falls back to log-linear Ridge OLS when zero-rate `< 2%`, which triggers on Tier A): `calibration_sigma_saves = 0.3612`, `smearing_factor_saves = 1.0643`.
  2. **`RidgeReachModel`** (Ridge-regularized OLS on $\ln(1 + \text{reach})$ with Duan smearing): `calibration_sigma_reach = 0.2444`, `smearing_factor_reach = 1.0325`.
- Imputes missing `saves` and `reach` on Tier C rows (`n = 36`), tagging them with `saves_source = "calibrated"`, `reach_source = "calibrated"`, and `sample_weight = 0.5`.
- **Outputs:** `data/processed/calibrated_posts.parquet` and `data/processed/calibration_manifest.json`.

### Stage 4: Multi-Objective Targets & Within-Cohort Z-Score Normalization
- **Source:** [`ml_engine/preprocessing/target_builder.py`](../ml_engine/preprocessing/target_builder.py), [`group_normalizer.py`](../ml_engine/preprocessing/group_normalizer.py)
- Computes three deterministic continuous objective scores with Bayesian smoothing constants (`+1.0` and `+10.0`) to stabilize low-engagement posts and compress viral outliers:
  - **Reach & Discovery:** $S_{\text{reach}} = \ln\!\left(1 + \frac{\text{Reach}}{\text{Followers} + 1.0}\right)$
  - **Engagement & Saves:** $S_{\text{save}} = \frac{\text{Saves}}{\text{Likes} + \text{Saves} + 10.0}$
  - **Audience Loyalty:** $S_{\text{loyalty}} = \frac{3.0 \cdot \text{Shares} + 2.0 \cdot \text{Comments}}{\text{Likes} + 10.0}$
- Standardizes each target into a within-cohort Z-score $z = (y - \mu_c) / \sigma_c$ across `(platform, business_niche, follower_bucket)` cohorts, where `follower_bucket` $\in \{\text{<10k}, \text{10k–100k}, \text{100k–1M}, \text{>1M}\}$. This removes cross-platform and account-scale bias so LightGBM learns relative performance excellence within comparable peer groups.

---

## 4. Expanding with Full-Scale External Corpora Locally

Large raw corpora (`> 50 MB`) are intentionally excluded from Git via `.gitignore` (`data/raw/tier_b_tiktok/*` and `data/raw/tier_c_instagram_public/*`). To scale training to tens of thousands of posts locally without changing any code:

1. **Tier B (TikTok):** Download a public TikTok metadata dataset (e.g., Shofo 50K or TikTok-200K from Hugging Face Hub or academic archives) containing `desc`, `hashtags`, `digg_count`, `comment_count`, `share_count`, `collect_count`, `play_count`, `create_time`, and `author_id`, and save it as `.parquet`, `.csv`, or `.jsonl` inside `data/raw/tier_b_tiktok/`.
2. **Tier C (Public Instagram):** Place a public Instagram metadata export (e.g., Spanish Influencers dataset or an Apify Instagram Scraper JSONL/CSV export containing `post_id`, `account_id`, `format_type`/`type`, `caption`, `hashtags`, `timestamp`, `likes`, `comments`, `shares`, `follower_count`) inside `data/raw/tier_c_instagram_public/`.
3. **Re-run the full pipeline:**
   ```bash
   python -m ml_engine.ingestion.schema_validator
   python -m ml_engine.calibration.apply_calibration
   python -m ml_engine.training.train_all
   ```

> **Cold-Start Priors:** When an account's follower count is unavailable, `data/seeds/cold_start_defaults.yaml` supplies the canonical cold-start prior (`10,000` followers, `Africa/Cairo` timezone).
