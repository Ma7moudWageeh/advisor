"""AdVisor ML Engine — Phase 1 Ingestion & Unified Schema Tests.

Exit Gate Verification for Phase 1:
1. Schema validation passes on unified_posts.parquet.
2. Synthetic and unregistered data sources are strictly rejected (P2).
3. Row counts per tier match manifest.json.
4. Timestamps are verified UTC ISO-8601 strings.
5. Niche assigner assigns valid business niches and gates on confidence.
6. Deduplication on post_id works properly.
7. Provenance tags (saves_source, sample_weight) adhere to P5.
"""

from pathlib import Path
import json
import pandas as pd
import pytest

from ml_engine.constants import (
    BusinessNiche,
    FormatType,
    Platform,
    SOURCE_TIER_A,
    SOURCE_TIER_B,
    SOURCE_TIER_C,
    WEIGHT_OBSERVED,
    WEIGHT_CALIBRATED,
)
from ml_engine.ingestion.niche_assigner import NicheAssigner
from ml_engine.ingestion.schema_validator import SchemaValidationError, SchemaValidator
from ml_engine.ingestion.tier_a_loader import TierALoader
from ml_engine.ingestion.tier_b_loader import TierBLoader
from ml_engine.ingestion.tier_c_loader import TierCLoader


@pytest.fixture
def validator():
    return SchemaValidator()


@pytest.fixture
def niche_assigner():
    return NicheAssigner()


def test_niche_assigner_direct_labels(niche_assigner):
    """Existing canonical niches are preserved with 1.0 confidence."""
    niche, conf = niche_assigner.assign("Just a regular caption", existing_niche="fitness")
    assert niche == "fitness"
    assert conf == 1.0


def test_niche_assigner_keyword_matching(niche_assigner):
    """Keyword and hashtag lexicon assigns expected niches."""
    # E-commerce test
    niche_ecom, conf_ecom = niche_assigner.assign("Huge discount sale at our new store! Check our product catalog")
    assert niche_ecom == "ecommerce"
    assert conf_ecom >= 0.35

    # Fitness test
    niche_fit, conf_fit = niche_assigner.assign("Intense gym workout for muscle building and bodybuilding #workout")
    assert niche_fit == "fitness"
    assert conf_fit >= 0.35

    # Arabic Fitness test
    niche_ar, conf_ar = niche_assigner.assign("أقوى تمارين كارديو في الجيم لحرق الدهون وبناء العضلات #فتنس")
    assert niche_ar == "fitness"
    assert conf_ar >= 0.35


def test_niche_assigner_low_confidence_dropped(niche_assigner):
    """Ambiguous or empty text without niche keywords returns None (Risk R1)."""
    niche, conf = niche_assigner.assign("12345 abc xyz ...")
    assert niche is None
    assert conf == 0.0


def test_tier_a_loader_structure():
    """Tier A loader returns valid dataframe with observed provenance."""
    df_a = TierALoader().load()
    assert not df_a.empty
    assert (df_a["platform"] == Platform.INSTAGRAM.value).all()
    assert (df_a["data_source"] == SOURCE_TIER_A).all()
    assert (df_a["saves_source"] == "observed").all()
    assert (df_a["sample_weight"] == WEIGHT_OBSERVED).all()
    assert (df_a["saves"] >= 0).all()


def test_tier_b_loader_structure():
    """Tier B loader maps TikTok metrics and reel format."""
    df_b = TierBLoader().load()
    assert not df_b.empty
    assert (df_b["platform"] == Platform.TIKTOK.value).all()
    assert (df_b["format_type"] == FormatType.REEL.value).all()
    assert (df_b["data_source"] == SOURCE_TIER_B).all()
    assert (df_b["saves_source"] == "observed").all()
    assert (df_b["sample_weight"] == WEIGHT_OBSERVED).all()


def test_tier_c_loader_structure():
    """Tier C loader flags calibrated status and sample_weight=0.5 (P5)."""
    df_c = TierCLoader().load()
    assert not df_c.empty
    assert (df_c["platform"] == Platform.INSTAGRAM.value).all()
    assert (df_c["data_source"] == SOURCE_TIER_C).all()
    assert (df_c["saves_source"] == "calibrated").all()
    assert (df_c["sample_weight"] == WEIGHT_CALIBRATED).all()
    # Saves and reach are unobserved in Tier C prior to calibration
    assert df_c["saves"].isna().all()
    assert df_c["reach"].isna().all()


def test_synthetic_source_blocking(validator):
    """Principle P2: Synthetic sources are strictly rejected."""
    df_synthetic = pd.DataFrame([{
        "platform": "instagram",
        "post_id": "synth_001",
        "account_id": "acc_001",
        "business_niche": "fitness",
        "niche_confidence": 1.0,
        "follower_count": 10000,
        "post_timestamp": "2023-01-01T12:00:00+00:00",
        "format_type": "reel",
        "caption": "test",
        "hashtag_list": [],
        "likes": 100,
        "comments": 10,
        "shares": 5,
        "saves": 20.0,
        "reach": 500.0,
        "views": 500,
        "impressions": 500,
        "data_source": "kaggle_synthetic",  # BLOCKED SOURCE
        "saves_source": "observed",
        "reach_source": "observed",
        "sample_weight": 1.0,
    }])

    is_valid, violations = validator.validate_dataframe(df_synthetic)
    assert not is_valid
    assert any("Prohibited synthetic data source" in v for v in violations)


def test_deduplication(validator):
    """Post IDs are unique in output."""
    df_dupes = pd.DataFrame([
        {"post_id": "dup_01", "val": 1},
        {"post_id": "dup_01", "val": 2},
        {"post_id": "dup_02", "val": 3},
    ])
    deduped, dropped = validator.deduplicate(df_dupes)
    assert len(deduped) == 2
    assert dropped == 1


def test_full_pipeline_run_and_manifest(validator, tmp_path):
    """Runs ingestion pipeline, asserts unified_posts.parquet and manifest.json."""
    unified_df, manifest = validator.run_pipeline(output_dir=tmp_path)

    assert not unified_df.empty
    assert (tmp_path / "unified_posts.parquet").exists()
    assert (tmp_path / "manifest.json").exists()

    # Verify manifest fields
    assert manifest["total_rows"] == len(unified_df)
    assert manifest["raw_tier_counts"]["tier_a"] > 0
    assert manifest["raw_tier_counts"]["tier_b"] > 0
    assert manifest["raw_tier_counts"]["tier_c"] > 0
    assert "unified_posts_sha256" in manifest

    # Validate saved parquet directly
    loaded_df = pd.read_parquet(tmp_path / "unified_posts.parquet")
    assert len(loaded_df) == len(unified_df)
    is_valid, violations = validator.validate_dataframe(loaded_df)
    assert is_valid, f"Violations on saved parquet: {violations}"
