"""AdVisor ML Engine — Phase 2 Cyclical Temporal Feature Tests.

Exit Gate Verification:
1. Hour 23 and Hour 0 are close neighbors in cyclical Euclidean space (distance ≈ 0.26).
2. Day of week Sunday (6) and Monday (0) are close neighbors.
3. Weekend indicator is 1 for Saturday and Sunday, 0 for weekdays.
4. Timezone conversion correctly shifts UTC to audience local timezone (Africa/Cairo).
"""

import math
import pytest
from datetime import datetime, timezone

from ml_engine.preprocessing.timezone_utils import (
    extract_temporal_features,
    parse_to_audience_local,
)


def test_cyclical_hour_adjacency():
    """Assert hour 23 and hour 0 are close neighbors in sin/cos Euclidean space (d ≈ 0.26)."""
    ts_0 = datetime(2023, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    ts_23 = datetime(2023, 1, 1, 23, 0, 0, tzinfo=timezone.utc)

    # Use UTC so hour remains exactly 0 and 23
    feats_0 = extract_temporal_features(ts_0, tz_name="UTC")
    feats_23 = extract_temporal_features(ts_23, tz_name="UTC")

    assert feats_0["hour_local"] == 0.0
    assert feats_23["hour_local"] == 23.0

    # Euclidean distance in (sin_hour, cos_hour) space:
    dx = feats_0["sin_hour"] - feats_23["sin_hour"]
    dy = feats_0["cos_hour"] - feats_23["cos_hour"]
    dist = math.sqrt(dx * dx + dy * dy)

    # Expected distance: 2 * sin(pi / 24) ≈ 0.261052
    assert dist == pytest.approx(0.26105, abs=0.01), (
        f"Cyclical hour distance between 0 and 23 should be ≈ 0.261, got {dist}"
    )


def test_cyclical_dow_adjacency():
    """Assert Sunday (6) and Monday (0) are adjacent in cyclical space."""
    # 2023-01-01 is Sunday (weekday 6)
    ts_sun = datetime(2023, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
    # 2023-01-02 is Monday (weekday 0)
    ts_mon = datetime(2023, 1, 2, 12, 0, 0, tzinfo=timezone.utc)

    feats_sun = extract_temporal_features(ts_sun, tz_name="UTC")
    feats_mon = extract_temporal_features(ts_mon, tz_name="UTC")

    assert feats_sun["dow_local"] == 6.0
    assert feats_mon["dow_local"] == 0.0

    dx = feats_sun["sin_dow"] - feats_mon["sin_dow"]
    dy = feats_sun["cos_dow"] - feats_mon["cos_dow"]
    dist = math.sqrt(dx * dx + dy * dy)

    # Expected distance: 2 * sin(pi / 7) ≈ 0.867767
    assert dist == pytest.approx(0.868, abs=0.01)


def test_is_weekend_indicator():
    """Saturday (5) and Sunday (6) return 1.0; weekdays return 0.0."""
    # 2023-01-06 is Friday (4)
    # 2023-01-07 is Saturday (5)
    # 2023-01-08 is Sunday (6)
    # 2023-01-09 is Monday (0)
    ts_fri = datetime(2023, 1, 6, 12, 0, 0, tzinfo=timezone.utc)
    ts_sat = datetime(2023, 1, 7, 12, 0, 0, tzinfo=timezone.utc)
    ts_sun = datetime(2023, 1, 8, 12, 0, 0, tzinfo=timezone.utc)
    ts_mon = datetime(2023, 1, 9, 12, 0, 0, tzinfo=timezone.utc)

    assert extract_temporal_features(ts_fri, tz_name="UTC")["is_weekend"] == 0.0
    assert extract_temporal_features(ts_sat, tz_name="UTC")["is_weekend"] == 1.0
    assert extract_temporal_features(ts_sun, tz_name="UTC")["is_weekend"] == 1.0
    assert extract_temporal_features(ts_mon, tz_name="UTC")["is_weekend"] == 0.0


def test_timezone_conversion_cairo():
    """Verify UTC timestamp converts to Africa/Cairo local hour properly."""
    # UTC 20:00 on winter date in Cairo (UTC+2) -> 22:00 local time
    ts_utc = "2023-01-15T20:00:00+00:00"
    feats = extract_temporal_features(ts_utc, tz_name="Africa/Cairo")
    assert feats["hour_local"] == 22.0
