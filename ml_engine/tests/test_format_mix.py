"""AdVisor ML Engine — Format Mix Optimizer Unit Tests.

Enforces:
- Every format share p_f >= floor (default floor = 0.10).
- Format shares sum strictly to 1.00.
- Floor variation adheres to bounds.
- Largest remainder rounding never creates negative or < floor shares.
"""

import numpy as np
import pandas as pd
import pytest

from ml_engine.constants import FormatType, MIN_FORMAT_SHARE_FLOOR
from ml_engine.inference.format_mix import compute_format_mix


def _create_mock_grid(reel_score: float, carousel_score: float, static_score: float) -> pd.DataFrame:
    """Helper to create a DataFrame with known mean predicted scores per format."""
    rows = []
    for fmt, score in [
        (FormatType.REEL.value, reel_score),
        (FormatType.CAROUSEL.value, carousel_score),
        (FormatType.STATIC.value, static_score),
    ]:
        for _ in range(10):
            rows.append({"format_type": fmt, "predicted_score": score})
    return pd.DataFrame(rows)


def test_format_mix_sums_to_one_and_respects_floor():
    """Format mix must sum to 1.00 and each share must be >= floor."""
    grid_df = _create_mock_grid(reel_score=0.8, carousel_score=0.2, static_score=-0.5)

    result = compute_format_mix(grid_df, floor=0.10)

    assert result["sums_to_one"] is True
    total = result["reel"] + result["carousel"] + result["static"]
    assert np.isclose(total, 1.00)
    assert result["reel"] >= 0.10
    assert result["carousel"] >= 0.10
    assert result["static"] >= 0.10


def test_format_mix_property_random_scores():
    """Property test across 100 random score vectors: always sums to 1.00 and >= floor."""
    np.random.seed(42)
    for _ in range(100):
        scores = np.random.uniform(-3.0, 3.0, size=3)
        grid_df = _create_mock_grid(scores[0], scores[1], scores[2])
        res = compute_format_mix(grid_df, floor=0.10)

        total = round(res["reel"] + res["carousel"] + res["static"], 2)
        assert total == 1.00, f"Total {total} != 1.00 for scores {scores}"
        assert res["reel"] >= 0.10
        assert res["carousel"] >= 0.10
        assert res["static"] >= 0.10


def test_format_mix_custom_floors():
    """Custom floor values between 0.10 and 0.30 must be respected."""
    grid_df = _create_mock_grid(reel_score=10.0, carousel_score=-10.0, static_score=-10.0)

    for test_floor in [0.10, 0.15, 0.20, 0.25]:
        res = compute_format_mix(grid_df, floor=test_floor)
        assert np.isclose(res["reel"] + res["carousel"] + res["static"], 1.00)
        assert res["reel"] >= test_floor
        assert res["carousel"] >= test_floor
        assert res["static"] >= test_floor


def test_format_mix_extreme_imbalance():
    """Even with extreme winner scores, floor guarantee holds."""
    grid_df = _create_mock_grid(reel_score=100.0, carousel_score=0.0, static_score=0.0)
    res = compute_format_mix(grid_df, floor=0.10, temperature=1.0)

    assert res["carousel"] >= 0.10
    assert res["static"] >= 0.10
    assert res["reel"] >= 0.10
    assert np.isclose(res["reel"] + res["carousel"] + res["static"], 1.00)
