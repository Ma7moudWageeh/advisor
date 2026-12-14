"""AdVisor ML Engine — Phase 0 Feature Leakage & Allow-List Tests.

Exit Gate Verification for Phase 0:
1. FEATURE_COLUMNS contains exactly 18 entries.
2. Zero Data Leakage: None of the post-publication signals exist in FEATURE_COLUMNS.
3. All mandatory pre-publication indicators and temporal coordinates are present.
4. Schema YAML specification loads and matches architectural contracts.
"""

from pathlib import Path
import yaml
import pytest

from ml_engine.constants import (
    FEATURE_COLUMNS,
    PROHIBITED_POST_PUB_COLUMNS,
    FEATURE_FAMILIES,
    Platform,
    BusinessNiche,
    CampaignGoal,
    FormatType,
    WEIGHT_OBSERVED,
    WEIGHT_CALIBRATED,
)


def test_feature_columns_exact_count():
    """Assert that the frozen predictor matrix X has exactly 18 features (P3)."""
    assert len(FEATURE_COLUMNS) == 18, (
        f"FEATURE_COLUMNS must contain exactly 18 entries, found {len(FEATURE_COLUMNS)}: "
        f"{FEATURE_COLUMNS}"
    )


def test_feature_columns_uniqueness():
    """Assert that there are no duplicate features in FEATURE_COLUMNS."""
    assert len(set(FEATURE_COLUMNS)) == len(FEATURE_COLUMNS), (
        "Duplicate feature names detected in FEATURE_COLUMNS."
    )


def test_zero_data_leakage_prohibited_signals():
    """Assert that NO post-publication signal is present in FEATURE_COLUMNS (P3)."""
    feature_set = set(FEATURE_COLUMNS)
    for prohibited in PROHIBITED_POST_PUB_COLUMNS:
        assert prohibited not in feature_set, (
            f"CRITICAL LEAKAGE: Prohibited post-publication signal '{prohibited}' "
            f"found in FEATURE_COLUMNS allow-list!"
        )


def test_mandatory_pre_publication_indicators():
    """Assert that key pre-publication indicators and cyclical coordinates are present."""
    required_indicators = [
        "is_tiktok",
        "is_weekend",
        "is_reel",
        "is_carousel",
        "is_static_image",
        "sin_hour",
        "cos_hour",
        "sin_dow",
        "cos_dow",
        "niche_te",
    ]
    feature_set = set(FEATURE_COLUMNS)
    for req in required_indicators:
        assert req in feature_set, f"Required pre-publication feature '{req}' missing from X."


def test_hook_linguistic_features_present():
    """Assert that all 8 linguistic hook and caption features are present."""
    hook_features = [
        "hook_length_chars",
        "hook_word_count",
        "hook_has_number",
        "hook_has_question",
        "hook_has_exclamation",
        "total_caption_words",
        "hashtag_count",
        "hashtag_density",
    ]
    feature_set = set(FEATURE_COLUMNS)
    for hook_feat in hook_features:
        assert hook_feat in feature_set, (
            f"Required hook feature '{hook_feat}' missing from FEATURE_COLUMNS."
        )


def test_feature_families_partition():
    """Assert that all 18 features map into one of the 5 TreeSHAP feature families."""
    all_family_features = []
    for fam, feats in FEATURE_FAMILIES.items():
        all_family_features.extend(feats)

    assert set(all_family_features) == set(FEATURE_COLUMNS), (
        f"Mismatch between FEATURE_FAMILIES elements and FEATURE_COLUMNS:\n"
        f"In families but not in X: {set(all_family_features) - set(FEATURE_COLUMNS)}\n"
        f"In X but not in families: {set(FEATURE_COLUMNS) - set(all_family_features)}"
    )


def test_sample_weights_contract():
    """Assert that observed data weight is 1.0 and calibrated is 0.5 (P5)."""
    assert WEIGHT_OBSERVED == 1.0, f"WEIGHT_OBSERVED must be 1.0, got {WEIGHT_OBSERVED}"
    assert WEIGHT_CALIBRATED == 0.5, f"WEIGHT_CALIBRATED must be 0.5, got {WEIGHT_CALIBRATED}"


def test_canonical_enums():
    """Assert that platforms, niches, goals, and formats adhere to specifications."""
    assert set(Platform) == {"instagram", "tiktok"}
    assert set(BusinessNiche) == {"ecommerce", "b2b_saas", "fitness", "creators"}
    assert set(CampaignGoal) == {"reach_discovery", "engagement_saves", "audience_loyalty"}
    assert set(FormatType) == {"reel", "carousel", "static"}


def test_unified_schema_yaml_loads():
    """Assert that data/schemas/unified_schema.yaml exists and loads cleanly."""
    schema_path = Path(__file__).resolve().parent.parent.parent / "data" / "schemas" / "unified_schema.yaml"
    assert schema_path.exists(), f"unified_schema.yaml not found at {schema_path}"

    with open(schema_path, "r", encoding="utf-8") as f:
        schema = yaml.safe_load(f)

    assert "columns" in schema
    assert "enums" in schema
    assert "platform" in schema["columns"]
    assert "post_timestamp" in schema["columns"]
    assert "sample_weight" in schema["columns"]
    assert "saves_source" in schema["columns"]
