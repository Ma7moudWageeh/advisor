"""AdVisor ML Engine — Tier A Ingestion Loader.

Loads the real Instagram Insights export (119-post anchor dataset).
Maps native columns to canonical Unified Schema.
Enforces P5: saves_source="observed", sample_weight=1.0.
"""

from pathlib import Path
from typing import Optional
import datetime
import pandas as pd
import re

from ml_engine.constants import (
    BusinessNiche,
    FormatType,
    Platform,
    SOURCE_TIER_A,
    METRIC_SOURCE_OBSERVED,
    WEIGHT_OBSERVED,
    COLD_START_FOLLOWER_COUNT,
)


class TierALoader:
    """Loader and transformer for Tier A Instagram Insights anchor data."""

    def __init__(self, raw_dir: Optional[Path] = None) -> None:
        if raw_dir is None:
            raw_dir = (
                Path(__file__).resolve().parent.parent.parent
                / "data"
                / "raw"
                / "tier_a_instagram_insights"
            )
        self.raw_dir = raw_dir

    def load(self) -> pd.DataFrame:
        """Loads and transforms Tier A into Unified Schema DataFrame."""
        file_path = self.raw_dir / "instagram_insights_119.csv"
        date_file_path = self.raw_dir / "instagram_data_dates.csv"

        df_raw = None
        dates = []
        if date_file_path.exists():
            try:
                df_dates = pd.read_csv(date_file_path, encoding="utf-8")
                if "Date" in df_dates.columns:
                    dates = df_dates["Date"].tolist()
            except Exception:
                dates = []

        if file_path.exists():
            df_raw = pd.read_csv(file_path, encoding="utf-8")
        elif date_file_path.exists():
            df_raw = pd.read_csv(date_file_path, encoding="utf-8")
        else:
            # Fallback if neither found
            csvs = list(self.raw_dir.glob("*.csv"))
            if csvs:
                df_raw = pd.read_csv(csvs[0], encoding="utf-8")
            else:
                return pd.DataFrame()

        rows = []
        base_time = datetime.datetime(2022, 1, 1, 12, 0, 0, tzinfo=datetime.timezone.utc)

        for idx, row in df_raw.iterrows():
            # Derive publication timestamp (UTC)
            if idx < len(dates) and str(dates[idx]).strip():
                try:
                    dt = pd.to_datetime(dates[idx]).tz_localize("UTC")
                except Exception:
                    dt = base_time + datetime.timedelta(days=int(idx))
            else:
                dt = base_time + datetime.timedelta(days=int(idx))

            caption = str(row.get("Caption", "") or "")
            raw_hashtags = str(row.get("Hashtags", "") or "")
            hashtags = [
                h.strip()
                for h in re.findall(r"#\w+", raw_hashtags + " " + caption)
            ]

            likes = int(row.get("Likes", 0) or 0)
            comments = int(row.get("Comments", 0) or 0)
            shares = int(row.get("Shares", 0) or 0)
            saves = float(row.get("Saves", 0) or 0.0)
            impressions = int(row.get("Impressions", 0) or 0)

            # In Tier A Insights, impressions serves as the reach proxy
            reach = float(impressions)

            rows.append({
                "platform": Platform.INSTAGRAM.value,
                "post_id": f"tier_a_{idx:05d}",
                "account_id": "amankharwal_insights",
                "business_niche": BusinessNiche.CREATORS.value,
                "niche_confidence": 1.0,
                "follower_count": COLD_START_FOLLOWER_COUNT,
                "post_timestamp": dt.isoformat(),
                "format_type": FormatType.STATIC.value,
                "caption": caption,
                "hashtag_list": hashtags,
                "likes": likes,
                "comments": comments,
                "shares": shares,
                "saves": saves,
                "reach": reach,
                "views": impressions,
                "impressions": impressions,
                "data_source": SOURCE_TIER_A,
                "saves_source": METRIC_SOURCE_OBSERVED,
                "reach_source": METRIC_SOURCE_OBSERVED,
                "sample_weight": WEIGHT_OBSERVED,
            })

        return pd.DataFrame(rows)
