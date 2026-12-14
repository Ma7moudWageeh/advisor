"""AdVisor ML Engine — Common Calibration Features.

Extracts post-publication features shared across Tier A (anchor) and Tier C (public)
to train calibration models for saves and reach.
Reference: docs/04_system_architecture_and_specs.md §2.2 (Stage 3), §6 (R4, R5).
"""

from typing import List
import numpy as np
import pandas as pd


CALIBRATION_FEATURE_COLUMNS: List[str] = [
    "log_likes",
    "log_comments",
    "hashtag_count",
    "log_caption_words",
    "is_reel",
    "is_carousel",
    "is_static_image",
    "sin_hour",
    "cos_hour",
    "log_followers",
]


def extract_calibration_features(df: pd.DataFrame) -> pd.DataFrame:
    """Builds the feature matrix used strictly for saves and reach calibration regressions."""
    feat_df = pd.DataFrame(index=df.index)

    # 1. Log-transformed engagement signals
    likes = df.get("likes", 0).fillna(0).clip(lower=0)
    comments = df.get("comments", 0).fillna(0).clip(lower=0)
    feat_df["log_likes"] = np.log1p(likes.astype(float))
    feat_df["log_comments"] = np.log1p(comments.astype(float))

    # 2. Text and hashtag characteristics
    if "hashtag_count" in df.columns:
        feat_df["hashtag_count"] = df["hashtag_count"].fillna(0).astype(float)
    else:
        feat_df["hashtag_count"] = df.get("hashtag_list", []).apply(lambda x: len(x) if isinstance(x, list) else 0).astype(float)

    if "total_caption_words" in df.columns:
        words = df["total_caption_words"].fillna(0).clip(lower=0)
    else:
        words = df.get("caption", "").apply(lambda x: len(str(x).split())).clip(lower=0)
    feat_df["log_caption_words"] = np.log1p(words.astype(float))

    # 3. Content format indicators
    fmt = df.get("format_type", "static").astype(str).str.lower()
    feat_df["is_reel"] = (fmt.isin(["reel", "video"])).astype(float)
    feat_df["is_carousel"] = (fmt.isin(["carousel", "album"])).astype(float)
    feat_df["is_static_image"] = (fmt.isin(["static", "photo", "image"])).astype(float)

    # 4. Cyclical temporal coordinates
    feat_df["sin_hour"] = df.get("sin_hour", 0.0).fillna(0.0).astype(float)
    feat_df["cos_hour"] = df.get("cos_hour", 1.0).fillna(1.0).astype(float)

    # 5. Account scale
    followers = df.get("follower_count", 10000).fillna(10000).clip(lower=0)
    feat_df["log_followers"] = np.log1p(followers.astype(float))

    return feat_df[CALIBRATION_FEATURE_COLUMNS]
