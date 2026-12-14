"""AdVisor ML Engine — Feature Family Mapping & Aggregation.

Aggregates individual feature TreeSHAP attributions into 5 canonical families:
timing, format, hook, hashtags, niche. Normalizes family shares to sum strictly to 1.0.
Reference: docs/04_system_architecture_and_specs.md §2.2 (Stage 10), §3.1.
"""

from typing import Dict, List
import numpy as np

from ml_engine.constants import FEATURE_FAMILIES


class FamilyMapper:
    """Aggregates feature-level SHAP values into normalized family importances."""

    @classmethod
    def aggregate_family_shares(
        cls,
        feature_importance_map: Dict[str, float],
    ) -> Dict[str, float]:
        """Sums feature importances by family and normalizes to sum to 1.0."""
        family_totals: Dict[str, float] = {}

        for family_name, feature_list in FEATURE_FAMILIES.items():
            total = sum(float(feature_importance_map.get(feat, 0.0)) for feat in feature_list)
            family_totals[family_name] = max(0.0, total)

        sum_all = sum(family_totals.values())
        if sum_all == 0.0:
            # Fallback uniform
            return {fam: 0.20 for fam in FEATURE_FAMILIES}

        # Normalize to sum 1.0
        normalized = {fam: val / sum_all for fam, val in family_totals.items()}

        # Round to 2 decimals with largest-remainder adjustment
        cents = {fam: int(round(val * 100)) for fam, val in normalized.items()}
        diff = 100 - sum(cents.values())
        if diff != 0:
            best_fam = max(normalized, key=lambda k: normalized[k])
            cents[best_fam] += diff

        return {fam: round(cents[fam] / 100.0, 2) for fam in FEATURE_FAMILIES}
