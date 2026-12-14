"""AdVisor ML Engine — Timezone & Temporal Cyclical Feature Extraction.

Converts UTC timestamps to local audience timezones (default Africa/Cairo)
and computes continuous cyclical representations for hour and day-of-week.
Reference: docs/04_system_architecture_and_specs.md §0.1 (D2), §2.4, §3.1.
"""

from datetime import datetime, timezone
from typing import Dict, Union
import math
import zoneinfo
import pandas as pd

from ml_engine.constants import DEFAULT_TIMEZONE


def parse_to_audience_local(
    timestamp: Union[str, datetime, pd.Timestamp],
    tz_name: str = DEFAULT_TIMEZONE,
) -> datetime:
    """
    [WHAT IT DOES]: Parses input timestamp and shifts it from UTC to the audience's local timezone.
    [CASE STUDY / EXAMPLE]: 18:00 UTC with "Africa/Cairo" (+02:00) -> returns 20:00 local time.
    [DEFENSE POINT]: Principle P3 - Aligns human social media habits with local circadian rhythms, not UTC.
    [SPEAKER CUE (بالعربي)]: بنحول الوقت من توقيت جرينتش UTC لتوقيت الجمهور المحلي (زي القاهرة) عشان سلوك الناس مرتبط بساعتهم هما مش توقيت الخادم.
    """
    try:
        tz = zoneinfo.ZoneInfo(tz_name)
    except Exception:
        tz = zoneinfo.ZoneInfo(DEFAULT_TIMEZONE)

    if isinstance(timestamp, str):
        dt = pd.to_datetime(timestamp)
    elif isinstance(timestamp, pd.Timestamp):
        dt = timestamp
    elif isinstance(timestamp, datetime):
        dt = timestamp
    else:
        raise ValueError(f"Unsupported timestamp format: {type(timestamp)}")

    # Ensure UTC awareness if naive
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    # Convert to audience local timezone
    return dt.astimezone(tz)


def extract_temporal_features(
    timestamp: Union[str, datetime, pd.Timestamp],
    tz_name: str = DEFAULT_TIMEZONE,
) -> Dict[str, float]:
    """
    [WHAT IT DOES]: Derives local hour, day-of-week, weekend indicator, and cyclical sin/cos coordinates.
    [CASE STUDY / EXAMPLE]: Hour 23 and Hour 0 become (sin=-0.26, cos=0.97) and (sin=0.0, cos=1.0) with Euclidean distance ~0.26 instead of 23.
    [DEFENSE POINT]: Trigonometric transformation prevents artificial boundary discontinuity at midnight (23:59 -> 00:00).
    [SPEAKER CUE (بالعربي)]: بنحول الساعة واليوم لدائرة وحدة باستخدام sin و cos عشان الساعة 23 والساعة 0 تكون المسافة بينهم ربع وحدة مش 23 خطوة كاملة.
    """
    local_dt = parse_to_audience_local(timestamp, tz_name)

    hour = local_dt.hour
    dow = local_dt.weekday()  # 0=Monday .. 6=Sunday
    # In both Western and Middle Eastern business contexts, weekend encompasses Saturday (5) & Sunday (6)
    is_weekend = 1.0 if dow in (5, 6) else 0.0

    # 24-hour cycle projection onto unit circle: sin(2*pi*hour/24), cos(2*pi*hour/24)
    sin_hour = math.sin(2.0 * math.pi * hour / 24.0)
    cos_hour = math.cos(2.0 * math.pi * hour / 24.0)

    # 7-day week cycle projection onto unit circle: sin(2*pi*dow/7), cos(2*pi*dow/7)
    sin_dow = math.sin(2.0 * math.pi * dow / 7.0)
    cos_dow = math.cos(2.0 * math.pi * dow / 7.0)

    return {
        "hour_local": float(hour),
        "dow_local": float(dow),
        "is_weekend": is_weekend,
        "sin_hour": round(sin_hour, 6),
        "cos_hour": round(cos_hour, 6),
        "sin_dow": round(sin_dow, 6),
        "cos_dow": round(cos_dow, 6),
    }


def compute_temporal_cyclical_dataframe(
    df: pd.DataFrame,
    timestamp_col: str = "post_timestamp",
    tz_name: str = DEFAULT_TIMEZONE,
) -> pd.DataFrame:
    """
    [WHAT IT DOES]: Batch extracts cyclical coordinates for all rows in a DataFrame.
    [CASE STUDY / EXAMPLE]: Appends sin_hour, cos_hour, sin_dow, cos_dow, is_weekend columns to input DataFrame.
    [DEFENSE POINT]: Vectorized transformation preparing raw timestamps for feature matrix X without leakage.
    [SPEAKER CUE (بالعربي)]: دالة مساعدة بتستخرج الإحداثيات الدائرية للجدول كله دفعة واحدة.
    """
    if timestamp_col not in df.columns:
        raise KeyError(f"Timestamp column '{timestamp_col}' not found in DataFrame.")

    temporal_records = [
        extract_temporal_features(ts, tz_name) for ts in df[timestamp_col]
    ]
    temporal_df = pd.DataFrame(temporal_records, index=df.index)

    return pd.concat([df, temporal_df], axis=1)
