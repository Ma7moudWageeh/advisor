"""AdVisor ML Engine — Tier C Ingestion Loader.

Loads Public Instagram Metadata (e.g. Spanish influencers dataset, Apify archive).
Provides format variation across Reel, Carousel, and Static image.
Enforces P5:
  saves_source = "calibrated"
  reach_source = "calibrated"
  sample_weight = 0.5
  saves & reach are initialized to None/NaN pending Phase 3 calibration models.
"""

from pathlib import Path
from typing import Optional
import datetime
import numpy as np
import pandas as pd
import re

from ml_engine.constants import (
    BusinessNiche,
    FormatType,
    Platform,
    SOURCE_TIER_C,
    METRIC_SOURCE_CALIBRATED,
    WEIGHT_CALIBRATED,
    COLD_START_FOLLOWER_COUNT,
)
from ml_engine.ingestion.niche_assigner import NicheAssigner


class TierCLoader:
    """Loader and transformer for Tier C Public Instagram metadata."""

    def __init__(
        self,
        raw_dir: Optional[Path] = None,
        niche_assigner: Optional[NicheAssigner] = None,
    ) -> None:
        if raw_dir is None:
            raw_dir = (
                Path(__file__).resolve().parent.parent.parent
                / "data"
                / "raw"
                / "tier_c_instagram_public"
            )
        self.raw_dir = raw_dir
        self.niche_assigner = niche_assigner or NicheAssigner()

    def load(self) -> pd.DataFrame:
        """Loads raw Tier C files or generates representative multi-format data."""
        raw_files = list(self.raw_dir.glob("*.parquet")) + list(self.raw_dir.glob("*.csv")) + list(self.raw_dir.glob("*.jsonl"))

        if raw_files:
            df_raw = self._read_file(raw_files[0])
        else:
            df_raw = self._generate_representative_seed_corpus()

        rows = []
        for idx, row in df_raw.iterrows():
            caption = str(row.get("caption", "") or "")
            raw_hashtags = row.get("hashtags", row.get("hashtag_list", []))
            if isinstance(raw_hashtags, str):
                hashtags = [
                    h.strip()
                    for h in re.findall(r"#\w+", raw_hashtags + " " + caption)
                ]
            elif isinstance(raw_hashtags, list):
                hashtags = [str(h).strip() for h in raw_hashtags]
            else:
                hashtags = [
                    h.strip()
                    for h in re.findall(r"#\w+", caption)
                ]

            existing_niche = row.get("business_niche", None)
            assigned_niche, confidence = self.niche_assigner.assign(
                caption=caption,
                hashtags=hashtags,
                existing_niche=existing_niche,
            )

            if assigned_niche is None:
                continue

            raw_format = str(row.get("format_type", row.get("type", "static"))).lower()
            if "reel" in raw_format or "video" in raw_format:
                fmt = FormatType.REEL.value
            elif "carousel" in raw_format or "album" in raw_format:
                fmt = FormatType.CAROUSEL.value
            else:
                fmt = FormatType.STATIC.value

            post_id = str(row.get("post_id", f"tier_c_{idx:06d}"))
            account_id = str(row.get("account_id", f"ig_user_{idx % 40}"))
            follower_count = int(row.get("follower_count", COLD_START_FOLLOWER_COUNT) or COLD_START_FOLLOWER_COUNT)

            raw_ts = row.get("post_timestamp", row.get("timestamp", None))
            if raw_ts:
                try:
                    dt = pd.to_datetime(raw_ts).tz_convert("UTC") if pd.to_datetime(raw_ts).tzinfo else pd.to_datetime(raw_ts).tz_localize("UTC")
                except Exception:
                    dt = datetime.datetime.now(datetime.timezone.utc)
            else:
                dt = datetime.datetime.now(datetime.timezone.utc)

            likes = int(row.get("likes", 0) or 0)
            comments = int(row.get("comments", 0) or 0)
            shares = int(row.get("shares", 0) or 0)

            # In Tier C, saves and reach are unobserved and must be imputed via Tier A calibration
            saves = np.nan
            reach = np.nan
            views = int(row.get("views", 0) or 0) if fmt == FormatType.REEL.value else None
            impressions = None

            rows.append({
                "platform": Platform.INSTAGRAM.value,
                "post_id": post_id,
                "account_id": account_id,
                "business_niche": assigned_niche,
                "niche_confidence": confidence,
                "follower_count": follower_count,
                "post_timestamp": dt.isoformat(),
                "format_type": fmt,
                "caption": caption,
                "hashtag_list": hashtags,
                "likes": likes,
                "comments": comments,
                "shares": shares,
                "saves": saves,
                "reach": reach,
                "views": views,
                "impressions": impressions,
                "data_source": SOURCE_TIER_C,
                "saves_source": METRIC_SOURCE_CALIBRATED,
                "reach_source": METRIC_SOURCE_CALIBRATED,
                "sample_weight": WEIGHT_CALIBRATED,
            })

        return pd.DataFrame(rows)

    def _read_file(self, file_path: Path) -> pd.DataFrame:
        if file_path.suffix == ".parquet":
            return pd.read_parquet(file_path)
        elif file_path.suffix == ".csv":
            return pd.read_csv(file_path)
        elif file_path.suffix == ".jsonl":
            return pd.read_json(file_path, lines=True)
        return pd.DataFrame()

    def _generate_representative_seed_corpus(self) -> pd.DataFrame:
        """Generates representative multi-format Instagram posts across all 4 niches."""
        formats = [FormatType.REEL.value, FormatType.CAROUSEL.value, FormatType.STATIC.value]
        niches = [BusinessNiche.ECOMMERCE.value, BusinessNiche.B2B_SAAS.value, BusinessNiche.FITNESS.value, BusinessNiche.CREATORS.value]

        seed_rows = []
        base_time = datetime.datetime(2023, 7, 1, 9, 0, 0, tzinfo=datetime.timezone.utc)

        counter = 0
        for niche in niches:
            for fmt in formats:
                for rep in range(3):
                    counter += 1
                    if niche == "ecommerce":
                        caption = f"Exclusive drops for our new seasonal catalog! Check the link in bio #shop #store #sale #ecommerce item {rep}"
                    elif niche == "b2b_saas":
                        caption = f"Why your SaaS onboarding needs automated product tours: Slide breakdown #saas #b2b #automation #productivity tip {rep}"
                    elif niche == "fitness":
                        caption = f"Stop making this squat mistake! Swipe to see full breakdown #workout #gymlife #fitness #training guide {rep}"
                    else:
                        caption = f"3 storytelling mistakes every beginner creator makes in their vlogs #creator #contentcreator #filmmaking #{rep}"

                    seed_rows.append({
                        "post_id": f"tier_c_{counter:04d}",
                        "account_id": f"brand_{niche}_{rep+1}",
                        "business_niche": niche,
                        "format_type": fmt,
                        "caption": caption,
                        "follower_count": 12000 + (counter * 1500),
                        "timestamp": (base_time + datetime.timedelta(hours=counter * 8)).isoformat(),
                        "likes": 400 + (counter * 85),
                        "comments": 25 + (counter * 6),
                        "shares": 15 + (counter * 3),
                        "views": 4500 + (counter * 900) if fmt == FormatType.REEL.value else 0,
                    })

        return pd.DataFrame(seed_rows)
