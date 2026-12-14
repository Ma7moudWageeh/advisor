"""AdVisor ML Engine — Linguistic Hook & Caption Extractor.

Extracts the 3-second hook (first line / first sentence, max 125 characters)
and computes linguistic indicators with full bi-lingual support (English and Arabic RTL).
Reference: docs/04_system_architecture_and_specs.md §2.4, §3.1.
"""

from typing import Dict, List, Optional
import re
import pandas as pd

# Arabic & English sentence delimiter pattern: newline, period, question marks, exclamation marks
SENTENCE_DELIMITERS_PATTERN = re.compile(r"[\n.!?؟]")
# Word token pattern supporting Latin alphanumeric and Arabic Unicode characters
WORD_PATTERN = re.compile(r"[\w\u0600-\u06FF]+")
# Digit pattern supporting Western (0-9) and Arabic-Indic numerals (٠-٩)
DIGIT_PATTERN = re.compile(r"[\d\u0660-\u0669]")


class HookExtractor:
    """Extracts hook text and computes 8 pre-publication linguistic metrics."""

    MAX_HOOK_CHARS: int = 125

    @classmethod
    def extract_hook_text(cls, caption: str) -> str:
        """
        [WHAT IT DOES]: Isolates the first sentence or first line of a post caption, capped strictly at 125 characters.
        [CASE STUDY / EXAMPLE]: "5 tips for fitness! Read more..." -> extracts "5 tips for fitness!".
        [DEFENSE POINT]: The 3-second hook is the primary textual driver of initial viewer retention.
        [SPEAKER CUE (بالعربي)]: بنستخرج أول سطر أو أول جملة قبل علامات الترقيم وبحد أقصى 125 حرف، لأن ده هو خطاف الـ 3 ثواني المؤثر.
        """
        if not caption:
            return ""

        clean_text = str(caption).strip()
        if not clean_text:
            return ""

        # First split by newline to isolate the first line
        first_line = clean_text.splitlines()[0].strip()

        # Next check for sentence terminators (. ! ? ؟)
        match = SENTENCE_DELIMITERS_PATTERN.search(first_line)
        if match and match.start() > 0:
            hook = first_line[: match.end()].strip()
        else:
            hook = first_line

        # Cap strictly at 125 characters
        if len(hook) > cls.MAX_HOOK_CHARS:
            hook = hook[: cls.MAX_HOOK_CHARS].rstrip()

        return hook

    @classmethod
    def extract_metrics(
        cls,
        caption: str,
        hashtags: Optional[List[str]] = None,
    ) -> Dict[str, float]:
        """
        [WHAT IT DOES]: Extracts the 8 pre-publication linguistic features from caption and hook text.
        [CASE STUDY / EXAMPLE]: "3 ways to grow? #saas" -> hook_has_number=1.0, hook_has_question=1.0, hashtag_count=1.0.
        [DEFENSE POINT]: Fully bilingual regex patterns support both English and Arabic RTL text and numerals.
        [SPEAKER CUE (بالعربي)]: بنستخرج 8 خصائص لغوية من النص زي وجود أرقام أو أسئلة، والكود بيدعم العربي والإنجليزي كاملين.
        """
        raw_caption = str(caption or "")
        hook_text = cls.extract_hook_text(raw_caption)

        # 1. Hook character length
        hook_length_chars = float(len(hook_text))

        # 2. Hook word count
        hook_words = WORD_PATTERN.findall(hook_text)
        hook_word_count = float(len(hook_words))

        # 3. Hook has number (0-9 or Arabic-Indic numerals ٠-٩)
        hook_has_number = 1.0 if DIGIT_PATTERN.search(hook_text) else 0.0

        # 4. Hook has question mark (? or Arabic ؟)
        hook_has_question = 1.0 if ("?" in hook_text or "؟" in hook_text) else 0.0

        # 5. Hook has exclamation mark (!)
        hook_has_exclamation = 1.0 if ("!" in hook_text) else 0.0

        # 6. Total caption word count
        caption_words = WORD_PATTERN.findall(raw_caption)
        total_caption_words = float(len(caption_words))

        # 7. Hashtag count
        if hashtags is not None and len(hashtags) > 0:
            hashtag_count = float(len(hashtags))
        else:
            extracted_tags = re.findall(r"#\w+", raw_caption)
            hashtag_count = float(len(extracted_tags))

        # 8. Hashtag density = hashtag_count / max(1, total_caption_words)
        hashtag_density = hashtag_count / max(1.0, total_caption_words)

        return {
            "hook_length_chars": hook_length_chars,
            "hook_word_count": hook_word_count,
            "hook_has_number": hook_has_number,
            "hook_has_question": hook_has_question,
            "hook_has_exclamation": hook_has_exclamation,
            "total_caption_words": total_caption_words,
            "hashtag_count": hashtag_count,
            "hashtag_density": round(hashtag_density, 6),
        }

    @classmethod
    def process_dataframe(
        cls,
        df: pd.DataFrame,
        caption_col: str = "caption",
        hashtag_col: str = "hashtag_list",
    ) -> pd.DataFrame:
        """Computes and appends linguistic hook/caption columns to a DataFrame."""
        if caption_col not in df.columns:
            raise KeyError(f"Caption column '{caption_col}' not found in DataFrame.")

        records = []
        for _, row in df.iterrows():
            cap = row.get(caption_col, "")
            tags = row.get(hashtag_col, None) if hashtag_col in df.columns else None
            records.append(cls.extract_metrics(cap, tags))

        metrics_df = pd.DataFrame(records, index=df.index)
        return pd.concat([df, metrics_df], axis=1)
