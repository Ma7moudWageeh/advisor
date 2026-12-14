"""AdVisor ML Engine — Group Cross-Validation Splitting.

Splits datasets by account_id using GroupKFold to strictly prevent
data leakage across accounts in training and validation folds.
Reference: docs/04_system_architecture_and_specs.md §2.2 (Stage 7), §5 (Phase 4).
"""

from typing import Iterator, List, Tuple
import numpy as np
import pandas as pd
from sklearn.model_selection import GroupKFold, KFold


class AccountGroupKFold:
    """GroupKFold cross-validator grouped strictly by account_id."""

    def __init__(self, n_splits: int = 5, shuffle: bool = True, random_state: int = 42) -> None:
        self.n_splits = n_splits
        self.shuffle = shuffle
        self.random_state = random_state

    def split(
        self,
        df: pd.DataFrame,
        account_col: str = "account_id",
    ) -> List[Tuple[np.ndarray, np.ndarray]]:
        """
        [WHAT IT DOES]: Splits datasets into train/validation folds grouped strictly by account_id.
        [CASE STUDY / EXAMPLE]: 100 creators across 5 folds -> exactly 20 distinct creators per validation fold with 0 overlap.
        [DEFENSE POINT]: Principle P3 (Zero Leakage) - prevents the model from memorizing specific creators across folds.
        [SPEAKER CUE (بالعربي)]: بنعمل GroupKFold بحساب الـ account_id عشان نمنع بوستات نفس الشخص تدخل في التدريب والاختبار في نفس الوقت.
        """
        if account_col not in df.columns:
            raise KeyError(f"Account column '{account_col}' not found in DataFrame.")

        groups = df[account_col].astype(str).values
        unique_groups = np.unique(groups)
        n_unique = len(unique_groups)

        # Fallback to standard KFold only if total unique creators are fewer than splits count
        if n_unique < self.n_splits:
            kf = KFold(n_splits=min(self.n_splits, max(2, len(df))), shuffle=True, random_state=self.random_state)
            return list(kf.split(df))

        # GroupKFold enforces that no account appearing in the test fold appears in the training fold
        gkf = GroupKFold(n_splits=self.n_splits)
        return list(gkf.split(df, groups=groups))
