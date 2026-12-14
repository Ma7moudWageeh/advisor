# AdVisor Data Architecture & Provenance Directory (`data/`)

This directory houses raw datasets, canonical schema definitions, lexicons, and processed Parquet files powering the AdVisor deterministic machine learning pipeline.

---

## 1. Directory Structure

```text
data/
├── raw/                                    # Immutable source datasets (gitignored)
│   ├── tier_a_instagram_insights/          # Real Instagram Insights export (119-post anchor)
│   ├── tier_b_tiktok/                      # Open TikTok corpus (Shofo / 200k / 10M subset)
│   └── tier_c_instagram_public/            # Spanish influencers, Apify archive, public metadata
├── processed/                              # Pipeline outputs (versioned, gitignored)
│   ├── unified_posts.parquet               # Unified multi-source schema (Phase 1)
│   ├── calibrated_posts.parquet            # Tier C imputed saves & reach (Phase 3)
│   ├── features_{reach,saves,loyalty}.parquet
│   └── manifest.json                       # Ingestion telemetry, hashes, row counts
├── schemas/
│   └── unified_schema.yaml                 # Canonical YAML contract
└── seeds/
    ├── niche_keywords.yaml                 # Keyword lexicon for automated niche labeling
    ├── cold_start_defaults.yaml            # Fallback priors (10k followers, Cairo timezone)
    ├── demo_requests.json                  # Canned requests for smoke tests & demo
    └── golden_expected.json                # Regression test outputs
```

---

## 2. Real Data Tiers & Licenses

| Tier | Dataset | Source / Reference | Invariant Weight | Role in Model |
|:---:|:---|:---|:---:|:---|
| **Tier A** | Instagram Insights Anchor | Aman Kharwal Insights Export (`instagram_insights_119.csv`) | `w = 1.0` | Calibration Anchor ONLY (Hurdle saves model & Ridge OLS reach model). Never used directly for timing/format effects. |
| **Tier B** | Open TikTok Corpus | Public research corpus (Shofo 50k / TikTok-200K) | `w = 1.0` | Short-video timing, engagement, and reach training. `collect_count` -> saves, `play_count` -> reach proxy. |
| **Tier C** | Public Instagram Metadata | Spanish Influencers dataset & Apify public metadata | `w = 0.5` | Format comparison (`Reel`, `Carousel`, `Static`), timing, and captions. Saves and reach are imputed with `saves_source = "calibrated"`. |

---

## 3. Synthetic Data Prohibition (P2)

In accordance with Principle P2, randomly generated synthetic CSV files (such as Kaggle synthetic 30k generators) are strictly prohibited from ingestion. Ingestion rejects rows without registered, verified `data_source` tags.
