"""AdVisor Backend — LLM Validation Guards.

Enforces:
- P1: Code Calculates, AI Explains via numeric_guard (strictly rejects hallucinated stats).
- Hook conformance via HookExtractor feature verification against active rules.
- Goal-to-CTA contract alignment.
- Format-specific pacing validation (Reel 15-45s duration sum, Carousel 5-10 slides, Static 1 visual).

Reference: docs/04_system_architecture_and_specs.md §3.2.
"""

import re
from typing import Any, Dict, List, Optional, Set, Tuple

from ml_engine.preprocessing.hook_extractor import HookExtractor


class BlueprintValidators:
    """Collection of deterministic guards ensuring LLM output validity."""

    # Disallowed statistical indicators
    DISALLOWED_METRIC_PATTERNS = [
        re.compile(r"\b\d+[\s]*%", re.IGNORECASE),  # Percentages like 35%, 20 %
        re.compile(r"\b\d+[\s]*x\b", re.IGNORECASE),  # Multipliers like 2x, 10x
        re.compile(r"\b\d+[\s]*(?:k|m|million|thousand)\b", re.IGNORECASE),  # 10k, 1M
        re.compile(r"\b\d{1,2}:\d{2}\b"),  # Time claims like 20:00, 8:30
        re.compile(r"\b(?:reach|likes|saves|impressions|views)\s*(?:by|up to|\+)\s*\d+", re.IGNORECASE),
        re.compile(r"نسبة\s*\d+", re.IGNORECASE),  # Arabic percentage claims
        re.compile(r"ضعف", re.IGNORECASE),  # Arabic multiplier claims
    ]

    @classmethod
    def numeric_guard(
        cls,
        blueprint_data: Dict[str, Any],
        topic: str,
    ) -> Tuple[bool, List[str]]:
        """Strictly rejects any hallucinated quantitative metrics or disallowed numbers.

        Digits are only permitted if they appear in the user's topic or are standard item list enumerations.
        """
        violations: List[str] = []

        objective_text = blueprint_data.get("post_objective", {}).get("statement", "")
        cta_text = blueprint_data.get("cta", {}).get("text", "")
        caption_text = blueprint_data.get("caption", "")
        hook_text = blueprint_data.get("hook_3s", {}).get("text", "")

        combined_text = f"{objective_text} {cta_text} {caption_text}"

        # 1. Check for disallowed statistical indicators (percentages, multipliers, metrics)
        for pattern in cls.DISALLOWED_METRIC_PATTERNS:
            matches = pattern.findall(combined_text)
            if matches:
                violations.append(
                    f"Hallucinated statistical pattern detected: {matches}. Quantitative metrics are forbidden (P1)."
                )

        # 2. Extract all numbers present in the user topic and hook
        topic_numbers: Set[str] = set(re.findall(r"\d+", topic))
        hook_numbers: Set[str] = set(re.findall(r"\d+", hook_text))
        allowed_numbers: Set[str] = topic_numbers.union(hook_numbers)

        # Also allow standard step/item enumeration numbers 1..10 in the caption if structured
        allowed_enumerations = {str(i) for i in range(1, 11)}

        # Find all numbers in objective and CTA
        objective_numbers = set(re.findall(r"\d+", objective_text))
        cta_numbers = set(re.findall(r"\d+", cta_text))

        for num in objective_numbers:
            if num not in allowed_numbers:
                violations.append(
                    f"Forbidden digit '{num}' in post_objective.statement not present in topic."
                )

        for num in cta_numbers:
            if num not in allowed_numbers:
                violations.append(
                    f"Forbidden digit '{num}' in cta.text not present in topic."
                )

        # In caption, numbers must be either in topic/hook or standard 1..10 enumeration
        caption_numbers = set(re.findall(r"\d+", caption_text))
        for num in caption_numbers:
            if num not in allowed_numbers and num not in allowed_enumerations:
                violations.append(
                    f"Hallucinated number '{num}' in caption text not present in topic or standard list count."
                )

        is_passed = len(violations) == 0
        return is_passed, violations

    @classmethod
    def hook_conformance_guard(
        cls,
        hook_text: str,
        active_hook_rules: List[Dict[str, Any]],
    ) -> Tuple[bool, List[str], List[str]]:
        """Verifies hook text conforms to active data-backed hook heuristics."""
        passed_rules: List[str] = []
        failed_rules: List[str] = []

        metrics = HookExtractor.extract_metrics(hook_text)

        for rule in active_hook_rules:
            rule_id = rule.get("rule_id", "")
            feat = rule.get("feature", "")
            cond = rule.get("condition", "")

            passed = True
            if "hook_has_number" in feat:
                if metrics["hook_has_number"] != 1:
                    passed = False
            elif "hook_length_chars" in feat:
                chars = metrics["hook_length_chars"]
                if "35" in cond and "70" in cond:
                    if not (35 <= chars <= 70):
                        passed = False
                elif chars > 125:
                    passed = False
            elif "hook_has_question" in feat:
                if metrics["hook_has_question"] != 1:
                    passed = False

            if passed:
                passed_rules.append(rule_id)
            else:
                failed_rules.append(rule_id)

        all_passed = len(failed_rules) == 0
        return all_passed, passed_rules, failed_rules

    @classmethod
    def cta_guard(
        cls,
        cta_data: Dict[str, Any],
        campaign_goal: str,
    ) -> Tuple[bool, Optional[str]]:
        """Ensures Call to Action strictly matches the campaign optimization goal."""
        cta_type = str(cta_data.get("type", "")).lower()
        cta_text = str(cta_data.get("text", "")).lower()

        if "save" in campaign_goal:
            if cta_type != "save" and "save" not in cta_text and "bookmark" not in cta_text and "احفظ" not in cta_text and "حفظ" not in cta_text:
                return False, f"Campaign goal '{campaign_goal}' requires Save/Bookmark CTA, got type '{cta_type}'."
        elif "loyalty" in campaign_goal:
            if cta_type not in ("share", "comment") and "share" not in cta_text and "comment" not in cta_text and "شارك" not in cta_text and "علق" not in cta_text:
                return False, f"Campaign goal '{campaign_goal}' requires Share or Comment CTA, got type '{cta_type}'."
        elif "reach" in campaign_goal:
            if cta_type not in ("share", "follow") and "share" not in cta_text and "send" not in cta_text and "انشر" not in cta_text and "شارك" not in cta_text:
                return False, f"Campaign goal '{campaign_goal}' requires Share CTA, got type '{cta_type}'."

        return True, None

    @classmethod
    def pacing_guard(
        cls,
        format_type: str,
        pacing_items: List[Dict[str, Any]],
    ) -> Tuple[bool, Optional[str]]:
        """Validates format-specific visual pacing constraints."""
        fmt = format_type.lower()
        n_items = len(pacing_items)

        if fmt == "reel":
            if not (3 <= n_items <= 6):
                return False, f"Reel must have between 3 and 6 scenes, got {n_items}."
            total_duration = 0.0
            for item in pacing_items:
                dur = item.get("duration_s")
                if dur is None or dur <= 0:
                    return False, f"Reel scene index {item.get('index')} is missing a positive duration_s."
                total_duration += float(dur)
            if not (15.0 <= total_duration <= 45.0):
                return False, f"Total Reel duration must be between 15s and 45s, got {total_duration:.1f}s."

        elif fmt == "carousel":
            if not (5 <= n_items <= 10):
                return False, f"Carousel must have between 5 and 10 slides, got {n_items}."
            for item in pacing_items:
                if item.get("duration_s") is not None:
                    return False, f"Carousel slide index {item.get('index')} must have null duration_s."

        elif fmt in ("static", "static_image"):
            if n_items != 1:
                return False, f"Static format must have exactly 1 image item, got {n_items}."
            if pacing_items[0].get("duration_s") is not None:
                return False, "Static format must have null duration_s."

        return True, None
