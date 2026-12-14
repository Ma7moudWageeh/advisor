"""AdVisor ML Engine — Constrained Format Mix Optimizer.

Calculates deterministic format distribution using temperature-scaled softmax
constrained by a mandatory diversity floor (floor >= 0.10):
    p_f = floor + (1 - 3 * floor) * softmax(z_f / T)
Guarantees: sum(p_f) == 1.0 and for all f, p_f >= floor.
Reference: docs/04_system_architecture_and_specs.md §2.2 (Stage 9), §3.1.
"""

from typing import Any, Dict, List
import numpy as np
import pandas as pd

from ml_engine.constants import FormatType, MIN_FORMAT_SHARE_FLOOR


def compute_format_mix(
    scored_grid_df: pd.DataFrame,
    floor: float = MIN_FORMAT_SHARE_FLOOR,
    temperature: float = 1.0,
) -> Dict[str, Any]:
    """
    [WHAT IT DOES]: Calculates format mix split percentages via temperature-scaled softmax with a mandatory diversity floor.
    [CASE STUDY / EXAMPLE]: Raw format mean scores -> returns {"reel": 0.45, "carousel": 0.40, "static": 0.15} summing to exactly 1.00.
    [DEFENSE POINT]: Principle P1 & Format Diversity - Guaranteed p_f >= 0.10 ensures no media type is starved to 0%.
    [SPEAKER CUE (بالعربي)]: بنحسب نسب توزيع الريلز والكاروسيل والصور بمعادلة Softmax مقيدة بحد أدنى 10% لكل فورمات ومجموع يقفل 100%.
    """
    # Enforce minimum diversity floor rule (0.10 <= floor <= 0.30)
    eff_floor = max(0.10, min(float(floor), 0.30))
    t = max(0.01, float(temperature))

    formats = [FormatType.REEL.value, FormatType.CAROUSEL.value, FormatType.STATIC.value]

    # Calculate per-format mean predicted scores
    per_format_mean: Dict[str, float] = {}
    z_scores: List[float] = []

    for fmt in formats:
        fmt_mask = scored_grid_df["format_type"] == fmt
        mean_score = float(scored_grid_df.loc[fmt_mask, "predicted_score"].mean()) if fmt_mask.any() else 0.0
        per_format_mean[fmt] = round(mean_score, 4)
        z_scores.append(mean_score)

    z_arr = np.array(z_scores, dtype=float)

    # Numerically stable softmax: subtract max_z before exponential to prevent overflow
    z_shifted = (z_arr - np.max(z_arr)) / t
    exp_z = np.exp(z_shifted)
    softmax_z = exp_z / np.sum(exp_z)

    # Constrained allocation formula: p_f = floor + (1 - 3*floor) * softmax(z_f / T)
    raw_shares = eff_floor + (1.0 - 3.0 * eff_floor) * softmax_z

    # Round to 2 decimal places with largest remainder adjustment (Hamilton's method) to guarantee exact sum == 1.00
    shares_cents = np.round(raw_shares * 100).astype(int)
    diff = 100 - np.sum(shares_cents)
    if diff != 0:
        # Assign remainder discrepancy to the format with highest raw score share
        best_idx = int(np.argmax(raw_shares))
        shares_cents[best_idx] += diff

    final_shares = shares_cents / 100.0

    return {
        "reel": float(final_shares[0]),
        "carousel": float(final_shares[1]),
        "static": float(final_shares[2]),
        "floor_applied": round(eff_floor, 2),
        "sums_to_one": bool(np.isclose(np.sum(final_shares), 1.0)),
        "per_format_mean_score": {
            "reel": per_format_mean[FormatType.REEL.value],
            "carousel": per_format_mean[FormatType.CAROUSEL.value],
            "static": per_format_mean[FormatType.STATIC.value],
        },
    }
