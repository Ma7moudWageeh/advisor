"""AdVisor ML Engine — Automated Niche Assigner.

Assigns canonical business niches to unlabeled posts using the multi-lingual
lexicon in data/seeds/niche_keywords.yaml. Enforces confidence thresholds
so low-confidence posts are dropped from training rather than guessed (Risk R1).
"""

from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
import re
import yaml

from ml_engine.constants import BusinessNiche


class NicheAssigner:
    """Rule-based lexicon matcher for assigning business niches."""

    def __init__(
        self,
        lexicon_path: Optional[Path] = None,
        confidence_threshold: float = 0.35,
    ) -> None:
        if lexicon_path is None:
            lexicon_path = (
                Path(__file__).resolve().parent.parent.parent
                / "data"
                / "seeds"
                / "niche_keywords.yaml"
            )
        self.lexicon_path = lexicon_path
        self.confidence_threshold = confidence_threshold
        self.lexicon: Dict[str, Dict[str, Set[str]]] = self._load_lexicon()

    def _load_lexicon(self) -> Dict[str, Dict[str, Set[str]]]:
        """Loads and lowercases keywords and hashtags from YAML."""
        if not self.lexicon_path.exists():
            return {
                niche.value: {"keywords": set(), "hashtags": set()}
                for niche in BusinessNiche
            }

        with open(self.lexicon_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        niches_data = data.get("niches", {})
        parsed_lexicon: Dict[str, Dict[str, Set[str]]] = {}

        for niche_name in [n.value for n in BusinessNiche]:
            raw_entry = niches_data.get(niche_name, {})
            keywords = {str(k).lower().strip() for k in raw_entry.get("keywords", [])}
            hashtags = {
                str(h).lower().lstrip("#").strip()
                for h in raw_entry.get("hashtags", [])
            }
            parsed_lexicon[niche_name] = {
                "keywords": keywords,
                "hashtags": hashtags,
            }
        return parsed_lexicon

    def assign(
        self,
        caption: str,
        hashtags: Optional[List[str]] = None,
        existing_niche: Optional[str] = None,
    ) -> Tuple[Optional[str], float]:
        """Assigns a canonical niche based on keyword and hashtag matches.

        Returns (assigned_niche, confidence). If confidence is below threshold,
        returns (None, confidence) so the caller can drop the row.
        """
        # If already labeled with a valid niche, preserve with full confidence
        if existing_niche:
            val = str(existing_niche).lower().strip()
            valid_niches = {n.value for n in BusinessNiche}
            if val in valid_niches:
                return val, 1.0

        clean_caption = str(caption or "").lower()
        clean_hashtags = [
            str(h).lower().lstrip("#").strip() for h in (hashtags or [])
        ]

        # Extract tokens from caption (handling English alphanumeric and Arabic characters)
        tokens = set(re.findall(r"[\w\u0600-\u06FF]+", clean_caption))
        hashtag_set = set(clean_hashtags)

        scores: Dict[str, float] = {}
        for niche_name, lex in self.lexicon.items():
            kw_hits = len(tokens & lex["keywords"])
            # Hashtags carry 2x weight because they are deliberate categorizations
            ht_hits = len(hashtag_set & lex["hashtags"]) * 2.0
            scores[niche_name] = kw_hits + ht_hits

        total_score = sum(scores.values())
        if total_score == 0:
            return None, 0.0

        best_niche = max(scores, key=lambda k: scores[k])
        confidence = scores[best_niche] / total_score

        # Only assign if confidence meets threshold and there was at least one hit
        if confidence >= self.confidence_threshold and scores[best_niche] >= 1.0:
            return best_niche, round(confidence, 3)

        return None, round(confidence, 3)
