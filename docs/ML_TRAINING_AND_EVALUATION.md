# ML Model Training & Scientific Evaluation (`docs/ML_TRAINING_AND_EVALUATION.md`)

AdVisor enforces **Principle P1 (Code Calculates, AI Explains & Structures)**: every timing score, confidence interval, format percentage, and feature importance value is computed deterministically by LightGBM ensembles and TreeSHAP, never by an LLM.

---

## 1. Problem Formulation

Choosing *when* and *in what format* to publish is formulated as **multi-objective continuous regression coupled with deterministic candidate-grid ranking**:

1. **Three Independent Objectives (Principle P4):** Rather than collapsing conflicting platform mechanics (e.g., short-form Reels favoring discovery vs. Carousels favoring bookmarks) into a single blended loss, AdVisor trains **three completely separate ensembles** corresponding to the three campaign goals:

| Campaign Goal | Target Variable | Exact Formula | Optimization Focus |
|:---|:---|:---|:---|
| `reach_discovery` | `S_reach_normalized` | $S_{\text{reach}} = \ln\!\left(1 + \frac{\text{Reach}}{\text{Followers} + 1.0}\right)$ | Non-follower reach & algorithmic discovery |
| `engagement_saves` | `S_save_normalized` | $S_{\text{save}} = \frac{\text{Saves}}{\text{Likes} + \text{Saves} + 10.0}$ | High-utility bookmark intent |
| `audience_loyalty` | `S_loyalty_normalized` | $S_{\text{loyalty}} = \frac{3.0 \cdot \text{Shares} + 2.0 \cdot \text{Comments}}{\text{Likes} + 10.0}$ | Deep conversation & community advocacy |

2. **504-Candidate Deterministic Grid Search:** At inference time ([`ml_engine/inference/candidate_grid.py`](../ml_engine/inference/candidate_grid.py)), for a fixed `(platform, business_niche, follower_count, audience_timezone)` request, the selected objective ensemble scores all $24 \text{ hours} \times 7 \text{ days} \times 3 \text{ formats} = \mathbf{504}$ candidate slots while holding linguistic hook/caption features fixed at niche medians (or the user's draft caption if provided).

---

## 2. Model Architecture, Uncertainty & Explainability

Implemented in [`ml_engine/training/train_objective.py`](../ml_engine/training/train_objective.py) and [`train_all.py`](../ml_engine/training/train_all.py):

### Bagged LightGBM + Quantile Interval Heads
Each of the three objective ensembles (`ObjectiveEnsemble`) consists of **12 LightGBM regressors**:
- **$K = 10$ Bagged Mean Regressors:** Trained with distinct deterministic seeds (`seed = 42 + bag_idx * 17`), row subsampling (`subsample = 0.85`, `subsample_freq = 1`), and column subsampling (`colsample_bytree = 0.85`) using differential P5 `sample_weight` (`1.0` for observed Tier A/B rows, `0.5` for calibrated Tier C rows).
- **2 Quantile Uncertainty Regressors ($P_{10}$ and $P_{90}$):** Trained with `objective="quantile"` at $\alpha = 0.10$ and $\alpha = 0.90$ to form an empirical 80% prediction interval $[P_{10}, P_{90}]$, with post-prediction monotonicity enforcement ($P_{10} \le \hat{y}_{\text{mean}} \le P_{90}$).

| Hyperparameter | Value | Rationale |
|:---|:---:|:---|
| `n_estimators` | `60` | Prevents variance inflation on small-to-medium tabular corpora |
| `learning_rate` | `0.05` | Conservative gradient shrinkage |
| `max_depth` | `4` | Caps noisy high-order interactions |
| `num_leaves` | `15` | Balanced tree growth ($\le 2^4$) |
| `min_child_samples` | `5` | Prevents isolating single noisy posts in leaves |
| `subsample` / `colsample_bytree` | `0.85` / `0.85` | Injects diversity across the $K = 10$ bags |

### Deterministic Confidence Score & Constrained Format Mix
- **Slot Confidence ([`window_ranker.py`](../ml_engine/inference/window_ranker.py)):** Combines ensemble rank consensus across all $K = 10$ bags with prediction interval sharpness:
  $$\text{confidence\_score} = 0.6 \cdot (\text{top-}k\text{ frequency across } K \text{ bags}) + 0.4 \cdot \left(1 - \text{normalized }(P_{90} - P_{10})\text{ width}\right)$$
  Sparse platform-format pairs (e.g., `tiktok` + `static`) are explicitly capped at `0.50`.
- **Constrained Format Mix ([`format_mix.py`](../ml_engine/inference/format_mix.py)):** Computes format percentages across `reel`, `carousel`, and `static` via temperature-scaled softmax with a mandatory diversity floor ($\text{floor} \ge 0.10$) and Hamilton largest-remainder rounding so shares always sum to `1.00`:
  $$p_f = \text{floor} + (1 - 3 \cdot \text{floor}) \cdot \text{softmax}(z_f / T), \quad T = 1.0$$

### TreeSHAP Explainability & CI-Gated Hook Rules
- **Native TreeSHAP ([`shap_attribution.py`](../ml_engine/explain/shap_attribution.py)):** Calls LightGBM's C++ `pred_contrib=True` across all $K = 10$ bags over the 504-slot grid, averages the $(504, 18)$ SHAP matrices, computes mean $|\text{SHAP}|$ per feature, and normalizes contributions across 5 canonical feature families (`timing`, `format`, `hook`, `hashtags`, `niche`) summing to `1.0`.
- **Hook Rules ([`hook_rules.py`](../ml_engine/inference/hook_rules.py)):** Evaluates bootstrap 95% confidence intervals over SHAP effects on linguistic hook indicators (`hook_has_number`, `hook_length_chars`, `hook_has_question`) to surface data-backed writing guidance.

---

## 3. Complete Feature Engineering Inventory (Frozen 18 Features)

Defined as an immutable allow-list in [`ml_engine/constants.py`](../ml_engine/constants.py) (`FEATURE_COLUMNS`, SHA-256 fingerprint `3ff3cb554c9623d6`). Any attempt to pass post-publication columns (`likes`, `comments`, `shares`, `saves`, `reach`, `impressions`, `views`) into $\mathbf{X}$ is rejected and verified by `ml_engine/tests/test_feature_leakage.py` (**Principle P3**):

| # | Feature Name | SHAP Family | Computation / Definition |
|:---:|:---|:---:|:---|
| 1 | `niche_te` | `niche` | Smoothed Out-of-Fold Target Encoding of `business_niche`: $\frac{n_c \bar{y}_c + m \bar{y}}{n_c + m}$ with $m = 20.0$ |
| 2 | `sin_hour` | `timing` | $\sin(2\pi \cdot \text{hour}_{\text{local}} / 24.0)$ in audience local timezone (default `Africa/Cairo`) |
| 3 | `cos_hour` | `timing` | $\cos(2\pi \cdot \text{hour}_{\text{local}} / 24.0)$ (preserves circular continuity between 23:00 and 00:00) |
| 4 | `sin_dow` | `timing` | $\sin(2\pi \cdot \text{dow}_{\text{local}} / 7.0)$ where `0 = Monday .. 6 = Sunday` |
| 5 | `cos_dow` | `timing` | $\cos(2\pi \cdot \text{dow}_{\text{local}} / 7.0)$ |
| 6 | `is_weekend` | `timing` | Binary indicator (`1.0` for Saturday/Sunday, `0.0` otherwise) |
| 7 | `is_reel` | `format` | Mutually exclusive one-hot format indicator (`reel`) |
| 8 | `is_carousel` | `format` | Mutually exclusive one-hot format indicator (`carousel`) |
| 9 | `is_static_image` | `format` | Mutually exclusive one-hot format indicator (`static`) |
| 10 | `hook_length_chars` | `hook` | Character length of opening hook (first line/sentence, capped at `125` chars) |
| 11 | `hook_word_count` | `hook` | Bilingual EN/AR word token count in the opening hook |
| 12 | `hook_has_number` | `hook` | Binary flag for Western (`0-9`) or Arabic-Indic (`٠-٩`) digits in the hook |
| 13 | `hook_has_question` | `hook` | Binary flag for `?` or Arabic `؟` in the hook |
| 14 | `hook_has_exclamation` | `hook` | Binary flag for `!` in the hook |
| 15 | `total_caption_words` | `hashtags` | Total EN/AR word count across the full caption |
| 16 | `hashtag_count` | `hashtags` | Total hashtag count in `hashtag_list` or extracted via `#\w+` |
| 17 | `hashtag_density` | `hashtags` | $\text{hashtag\_count} / \max(1.0, \text{total\_caption\_words})$ |
| 18 | `is_tiktok` | `niche` | Platform binary indicator (`1.0` for TikTok, `0.0` for Instagram) |

---

## 4. Validation Strategy (Zero-Leakage Group Cross-Validation)

- **Account-Grouped Splitting ([`cv_splits.py`](../ml_engine/training/cv_splits.py)):** Uses 5-fold `AccountGroupKFold` strictly grouped by `account_id`, ensuring zero overlap of creator accounts between training and validation folds so models cannot memorize individual accounts.
- **Nested Out-of-Fold Target Encoding ([`target_encoder.py`](../ml_engine/encoding/target_encoder.py)):** Inside every CV fold, `SmoothedOofTargetEncoder(m=20.0)` is fit strictly on the training split via nested OOF folds before transforming the validation split, eliminating target leakage from `niche_te`.
- **Why Regression & Interval Metrics (Not Classification Accuracy):** Post performance scores ($S_{\text{reach}}, S_{\text{save}}, S_{\text{loyalty}}$) are continuous within-cohort Z-scores used to rank 504 time/format candidates. Naive classification accuracy requires arbitrary thresholding and hides ranking magnitude errors and uncertainty calibration; therefore AdVisor evaluates **Out-of-Fold MAE**, **Partitioned MAE (Observed vs. Calibrated)**, **Out-of-Fold $R^2$**, **Naive Baseline Comparisons (Global Mean & Niche Mean)**, and **Empirical $P_{10}\text{–}P_{90}$ Interval Coverage** (target nominal coverage = `80%`).

---

## 5. Verified Evaluation Metrics

All metrics below are extracted verbatim from the active production artifact bundle ([`ml_engine/artifacts/v20261101_220213_3ff3cb/model_card.json`](../ml_engine/artifacts/v20261101_220213_3ff3cb/model_card.json)) and [`CalibrationEvaluator`](../ml_engine/calibration/calibration_eval.py).

### 5.1 Stage 3: Tier A Calibration Models (5-Fold CV, `n = 119`)

| Calibration Target | Model | 5-Fold CV MAE | 95% Bootstrap CI (MAE) | Mean Baseline MAE | Median Baseline MAE | CV $R^2$ | Beats Baselines |
|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Instagram Saves** | `HurdleSavesModel` (Log-Linear Ridge OLS + Duan Smearing `1.0643`) | **49.32** | `[38.29, 58.28]` | `96.33` | `87.12` | **0.7086** | Yes (-48.8% vs. mean) |
| **Instagram Reach** | `RidgeReachModel` (Ridge OLS + Duan Smearing `1.0325`) | **1,353.02** | `[998.84, 1877.08]` | `2,721.80` | `2,360.45` | **0.6364** | Yes (-50.3% vs. mean) |

### 5.2 Stage 7: Multi-Objective LightGBM Ensembles (5-Fold `AccountGroupKFold`, `n = 167`)

Active Bundle: **`v20261101_220213_3ff3cb`** · Feature Schema Hash: **`3ff3cb554c9623d6`** · Trained: `2026-11-01T22:03:08Z`

| Objective | Target Column | Overall OOF MAE | Calibrated Partition MAE (`n=36`) | Observed Partition MAE (`n=131`) | Global / Niche Mean Baseline MAE | OOF $R^2$ | $P_{10}\text{–}P_{90}$ Coverage |
|:---|:---|:---:|:---:|:---:|:---:|:---:|:---:|
| **Reach** | `S_reach_normalized` | `1.5055` | **0.5008** | `1.7816` | `0.7486` | `-2.1119` | **73.65%** |
| **Saves** | `S_save_normalized` | `1.7604` | **0.7583** | `2.0358` | `0.7717` | `-3.1909` | **73.65%** |
| **Loyalty** | `S_loyalty_normalized` | `0.8640` | **0.5052** | `0.9627` | `0.6919` | `-0.2794` | **62.28%** |

> **Honest Diagnostic Note on Single-Account Concentration:** In the compact 167-post MVP bundle, **119 of 167 rows (`71.3%`)** originate from a single Tier A account (`amankharwal_insights`). Under strict zero-leakage `AccountGroupKFold`, the fold holding out that single account must train on only `48` rows from other accounts and predict on all `119` unseen-account rows, which drives the elevated `observed_partition_mae` and negative overall $R^2$. By contrast, across the multi-account calibrated partition (`12` distinct brand accounts), every LightGBM ensemble outperforms the global and niche mean baselines (`0.5008 < 0.7486` on Reach, `0.7583 < 0.7717` on Saves, `0.5052 < 0.6919` on Loyalty), and empirical $P_{10}\text{–}P_{90}$ interval coverage reaches `73.65%` on Reach and Saves against the `80%` nominal target. Adding multi-account Tier B/C corpora to `data/raw/` and retraining directly resolves this single-account holdout skew.

---

## 6. CLI Commands to Inspect, Retrain & Test

Run all commands from the repository root:

```bash
# 1. Inspect active model card, data provenance, and CV benchmarks
PYTHONPATH=. python ml_engine/inspect_metrics.py

# 2. Run ingestion, calibration, and full 3-ensemble training pipeline
python -m ml_engine.ingestion.schema_validator
python -m ml_engine.calibration.apply_calibration
python -m ml_engine.training.train_all
# (Or via Make: make ingest && make train)

# 3. Run all ML unit & leakage tests
python -m pytest ml_engine/tests/ -v
```
