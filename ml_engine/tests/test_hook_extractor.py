"""AdVisor ML Engine — Phase 2 Hook Extractor & FeatureBuilder Tests.

Exit Gate Verification:
1. English and Arabic hook parsing with sentence delimiters (., !, ?, ؟).
2. Detection of numbers (Western 0-9 and Arabic-Indic ٠-٩).
3. 125-character cap on hook text.
4. Hashtag density calculation.
5. FeatureBuilder produces the exact frozen 18-feature matrix without data leakage.
"""

import pandas as pd
import pytest

from ml_engine.constants import FEATURE_COLUMNS, PROHIBITED_POST_PUB_COLUMNS
from ml_engine.preprocessing.feature_builder import FeatureBuilder, FeatureLeakageError
from ml_engine.preprocessing.hook_extractor import HookExtractor


def test_english_hook_extraction():
    """Verify English hook extraction with question and exclamation marks."""
    caption_q = "Why do 90% of creators fail on TikTok? Watch this video to learn why #creator"
    metrics_q = HookExtractor.extract_metrics(caption_q)

    assert metrics_q["hook_has_question"] == 1.0
    assert metrics_q["hook_has_number"] == 1.0
    assert metrics_q["hook_has_exclamation"] == 0.0
    assert metrics_q["hook_length_chars"] > 0
    assert metrics_q["hook_word_count"] > 0

    caption_ex = "Stop scrolling! Here is the ultimate workout guide for fast muscle gains."
    metrics_ex = HookExtractor.extract_metrics(caption_ex)
    assert metrics_ex["hook_has_exclamation"] == 1.0
    assert metrics_ex["hook_has_question"] == 0.0


def test_arabic_hook_extraction():
    """Verify Arabic hook extraction with Arabic question mark (؟) and Arabic numerals."""
    # Arabic question hook
    caption_ar_q = "هل تبحث عن أفضل طريقة لمضاعفة مبيعات متجرك؟ إليك الحل السحري اليوم #تسوق"
    metrics_ar_q = HookExtractor.extract_metrics(caption_ar_q)

    assert metrics_ar_q["hook_has_question"] == 1.0
    assert metrics_ar_q["hook_has_exclamation"] == 0.0
    assert metrics_ar_q["hook_length_chars"] > 0

    # Arabic numerals (٣) and exclamation hook
    caption_ar_num = "٣ خطوات فقط لبدء مشروعك التقني بدون رأس مال! اقرأ التفاصيل #تقنية"
    metrics_ar_num = HookExtractor.extract_metrics(caption_ar_num)
    assert metrics_ar_num["hook_has_number"] == 1.0
    assert metrics_ar_num["hook_has_exclamation"] == 1.0


def test_hook_length_cap_125():
    """Verify hook length is strictly capped at 125 characters."""
    long_caption = "A" * 200 + " This is after."
    hook = HookExtractor.extract_hook_text(long_caption)
    assert len(hook) == 125


def test_hashtag_density():
    """Verify hashtag density = hashtag_count / max(1, total_caption_words)."""
    # 5 words + 2 hashtags = 7 words total
    caption = "This is a great product #sale #shop"
    metrics = HookExtractor.extract_metrics(caption)

    assert metrics["hashtag_count"] == 2.0
    expected_density = 2.0 / metrics["total_caption_words"]
    assert metrics["hashtag_density"] == pytest.approx(expected_density, abs=1e-5)


def test_feature_builder_exact_18_columns():
    """Verify FeatureBuilder produces strictly the 18 columns in FEATURE_COLUMNS."""
    sample_df = pd.DataFrame([{
        "platform": "instagram",
        "format_type": "carousel",
        "post_timestamp": "2023-05-15T14:30:00+00:00",
        "caption": "How to scale your SaaS revenue by 30%? Swipe to learn #saas #b2b",
        "niche_te": 0.45,
    }])

    X = FeatureBuilder.transform_dataframe(sample_df)

    assert list(X.columns) == list(FEATURE_COLUMNS)
    assert len(X.columns) == 18
    assert X.loc[0, "is_carousel"] == 1.0
    assert X.loc[0, "is_reel"] == 0.0
    assert X.loc[0, "is_tiktok"] == 0.0
    assert X.loc[0, "hook_has_number"] == 1.0
    assert X.loc[0, "hook_has_question"] == 1.0
    assert X.loc[0, "niche_te"] == 0.45

    # Check zero post-publication columns exist in X
    for post_pub in PROHIBITED_POST_PUB_COLUMNS:
        assert post_pub not in X.columns
