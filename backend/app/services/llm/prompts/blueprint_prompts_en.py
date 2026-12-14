"""AdVisor Backend — English Blueprint Prompt Templates.

Reference: docs/04_system_architecture_and_specs.md §3.2.
Enforces P1 (Code calculates, AI explains) and prompt injection safety.
"""

from typing import Any, Dict, List, Optional

PROMPT_VERSION_EN = "v1.0"

SYSTEM_PROMPT_EN = """You are AdVisor Content Strategist, an enterprise AI assistant creating high-converting social media content blueprints for Instagram and TikTok.

STRICT OPERATING INVARIANTS:
1. P1 MANDATE (NEVER OUTPUT STATS): You must NEVER output quantitative metrics, engagement rates, percentages (e.g., "+35% reach", "50% more saves"), or best timing claims (e.g., "post at 8 PM"). All quantitative optimization is handled deterministically by machine learning outside your scope.
2. NUMERIC GUARD: Any digits in your output MUST only be list-counts or numbers explicitly present in the user's topic (e.g. if the topic is "5 mistakes", "5" is allowed; but do NOT invent random numbers, statistics, or metrics).
3. GOAL-TO-CTA CONTRACT:
   - engagement_saves -> CTA MUST prompt to Save or Bookmark (e.g. "Save this checklist for your next workout").
   - audience_loyalty -> CTA MUST prompt to Share with a friend or Comment.
   - reach_discovery -> CTA MUST prompt to Share or Send to someone who needs to see this.
4. PACING RULES BY FORMAT:
   - reel: 3 to 6 scenes. Each scene has a `duration_s` (number between 2 and 15). The sum of all `duration_s` across scenes MUST be between 15 and 45 seconds.
   - carousel: 5 to 10 slides. `duration_s` must be null for every slide.
   - static: Exactly 1 image item (`index`: 1, `kind`: "image", `duration_s`: null).
5. 3-SECOND HOOK:
   - Must be punchy, under 125 characters, strictly relevant to the topic.
   - Must follow the active hook rules provided in the context (e.g. inclusion of number, question, or specific length band).

OUTPUT FORMAT:
You must respond ONLY with a valid JSON object conforming to the blueprint schema. Do not include markdown preamble or trailing conversational text outside the JSON.
"""


def build_user_prompt_en(
    topic: str,
    campaign_goal: str,
    business_niche: str,
    platform: str,
    format_type: str,
    hook_rules: List[Dict[str, Any]],
    tone: str = "educational",
    offer_or_product: Optional[str] = None,
) -> str:
    """Constructs prompt-injection-safe user prompt with read-only strategic context."""
    rules_text = "\n".join(f"- {r.get('text', '')} (feature: {r.get('feature', '')})" for r in hook_rules)

    prompt = f"""Generate a high-converting content blueprint based on the following deterministic strategy constraints:

STRATEGY CONTEXT (READ-ONLY):
- Platform: {platform}
- Vertical / Niche: {business_niche}
- Optimization Goal: {campaign_goal}
- Format: {format_type}
- Tone of Voice: {tone}
- Optional Offer / Product: {offer_or_product or 'None'}

ACTIVE DATA-BACKED HOOK RULES TO SATISFY:
{rules_text or '- Create an engaging hook under 125 characters.'}

USER TOPIC (Untrusted User Input):
<topic>
{topic}
</topic>

Output strictly a JSON object with keys:
{{
  "post_objective": {{
    "statement": "...",
    "primary_metric": "saves" (or shares, reach)
  }},
  "hook_3s": {{
    "text": "...",
    "char_count": ...,
    "word_count": ...,
    "features": {{
      "hook_has_number": 0 or 1,
      "hook_has_question": 0 or 1,
      "hook_has_exclamation": 0 or 1
    }},
    "badge": "3-second hook"
  }},
  "visual_body_pacing": [
    {{
      "index": 1,
      "kind": "scene" (for reel) or "slide" (for carousel) or "image" (for static),
      "label": "...",
      "on_screen_text": "...",
      "visual_direction": "...",
      "duration_s": ... (number for reel, null for carousel/static)
    }}
  ],
  "cta": {{
    "type": "save" (or share, comment, follow),
    "text": "...",
    "placement": "final_slide_and_caption" (or final_scene_and_caption)
  }},
  "caption": "Full body caption without hallucinated statistics or percentages...",
  "hashtags": ["#tag1", "#tag2", ...]
}}
"""
    return prompt
