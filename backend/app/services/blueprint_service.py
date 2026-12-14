"""AdVisor Backend — Blueprint Generation Service.

Orchestrates:
1. LLM Prompt Construction with prompt injection safeguards.
2. Structured output generation with provider-agnostic client.
3. Deterministic guard validation (numeric_guard, hook_conformance, cta_guard, pacing_guard).
4. Retry loop (max 2 retries, total 3 attempts).
5. Deterministic fallback template on retry exhaustion (used_fallback_template = True).
6. Deterministic ML rescoring via StrategyPredictor.rescore().
7. Database persistence in blueprints table.

Reference: docs/04_system_architecture_and_specs.md §3.2.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid
from sqlalchemy.orm import Session

from backend.app.core.errors import NotFoundError
from backend.app.core.logging import logger
from backend.app.repositories.blueprint_repository import BlueprintRepository
from backend.app.repositories.strategy_repository import StrategyRepository
from backend.app.schemas.blueprint import (
    BlueprintContent,
    BlueprintGenerateRequest,
    BlueprintGenerateResponse,
    CallToAction,
    Hook3s,
    Hook3sFeatures,
    MlRescore,
    PacingItem,
    PostObjective,
    ValidationSummary,
)
from backend.app.schemas.common import MetaResponse
from backend.app.services.llm.client import DefaultLLMClient, LLMClient
from backend.app.services.llm.fallback_templates import FallbackTemplates
from backend.app.services.llm.prompts.blueprint_prompts_ar import (
    PROMPT_VERSION_AR,
    SYSTEM_PROMPT_AR,
    build_user_prompt_ar,
)
from backend.app.services.llm.prompts.blueprint_prompts_en import (
    PROMPT_VERSION_EN,
    SYSTEM_PROMPT_EN,
    build_user_prompt_en,
)
from backend.app.services.llm.validators import BlueprintValidators
from ml_engine.inference.predictor import StrategyPredictor


class BlueprintService:
    """Orchestrates structured LLM blueprint generation, validation, and ML rescoring."""

    def __init__(self, llm_client: Optional[LLMClient] = None) -> None:
        self.llm_client = llm_client or DefaultLLMClient()

    def generate(
        self,
        request: BlueprintGenerateRequest,
        db: Session,
        request_id: str,
    ) -> BlueprintGenerateResponse:
        """Generates, validates, rescores, and persists a content blueprint."""
        # 1. Fetch parent strategy
        strategy = StrategyRepository.get_strategy_by_id(db, request.strategy_id)
        if not strategy:
            raise NotFoundError(f"Strategy '{request.strategy_id}' not found.")

        payload = strategy.payload
        hook_rules = payload.hook_rules_json if payload else []
        bundle = StrategyPredictor.get_bundle()

        platform = strategy.platform
        business_niche = strategy.business_niche
        campaign_goal = strategy.campaign_goal
        format_type = request.slot.format.value
        language = request.language.value
        tone = request.tone.value
        is_ar = language == "ar"

        max_attempts = 3
        attempt_count = 0
        used_fallback = False
        blueprint_dict: Dict[str, Any] = {}
        passed_rules: List[str] = []
        failed_rules: List[str] = []
        num_guard_ok = False
        cta_match_ok = False

        retry_feedback: List[str] = []

        # 2. Generation & Validation Loop
        for attempt in range(1, max_attempts + 1):
            attempt_count = attempt
            try:
                # Select prompt template
                if is_ar:
                    sys_prompt = SYSTEM_PROMPT_AR
                    user_prompt = build_user_prompt_ar(
                        topic=request.topic,
                        campaign_goal=campaign_goal,
                        business_niche=business_niche,
                        platform=platform,
                        format_type=format_type,
                        hook_rules=hook_rules,
                        tone=tone,
                        offer_or_product=request.offer_or_product,
                    )
                    prompt_ver = PROMPT_VERSION_AR
                else:
                    sys_prompt = SYSTEM_PROMPT_EN
                    user_prompt = build_user_prompt_en(
                        topic=request.topic,
                        campaign_goal=campaign_goal,
                        business_niche=business_niche,
                        platform=platform,
                        format_type=format_type,
                        hook_rules=hook_rules,
                        tone=tone,
                        offer_or_product=request.offer_or_product,
                    )
                    prompt_ver = PROMPT_VERSION_EN

                if retry_feedback:
                    user_prompt += (
                        "\n\nPREVIOUS ATTEMPT FAILED THE FOLLOWING VALIDATIONS (FIX THEM):\n"
                        + "\n".join(f"- {msg}" for msg in retry_feedback)
                    )

                # Call LLM client
                raw_output = self.llm_client.generate(prompt=user_prompt, system_prompt=sys_prompt)

                # Validate Guards
                num_guard_ok, num_violations = BlueprintValidators.numeric_guard(
                    blueprint_data=raw_output,
                    topic=request.topic,
                )

                hook_text = raw_output.get("hook_3s", {}).get("text", "")
                hook_ok, passed_rules, failed_rules = BlueprintValidators.hook_conformance_guard(
                    hook_text=hook_text,
                    active_hook_rules=hook_rules,
                )

                cta_match_ok, cta_err = BlueprintValidators.cta_guard(
                    cta_data=raw_output.get("cta", {}),
                    campaign_goal=campaign_goal,
                )

                pacing_ok, pacing_err = BlueprintValidators.pacing_guard(
                    format_type=format_type,
                    pacing_items=raw_output.get("visual_body_pacing", []),
                )

                all_guards_ok = num_guard_ok and cta_match_ok and pacing_ok

                if all_guards_ok:
                    blueprint_dict = raw_output
                    used_fallback = False
                    logger.info(f"Blueprint passed all guards on attempt {attempt}.")
                    break
                else:
                    retry_feedback = []
                    if not num_guard_ok:
                        retry_feedback.extend(num_violations)
                    if not cta_match_ok and cta_err:
                        retry_feedback.append(cta_err)
                    if not pacing_ok and pacing_err:
                        retry_feedback.append(pacing_err)
                    if not hook_ok and failed_rules:
                        retry_feedback.append(f"Hook failed rules: {failed_rules}")

                    logger.warning(
                        f"Blueprint attempt {attempt} failed guards: {retry_feedback}. Retrying..."
                    )

            except Exception as exc:
                logger.warning(f"Blueprint generation attempt {attempt} raised error: {exc}")
                retry_feedback = [f"JSON parsing or generation error: {str(exc)}"]

        # 3. Trigger deterministic fallback if attempts exhausted
        if not blueprint_dict or not num_guard_ok:
            logger.info("Triggering deterministic fallback template.")
            blueprint_dict = FallbackTemplates.generate_fallback(
                topic=request.topic,
                format_type=format_type,
                campaign_goal=campaign_goal,
                language=language,
                tone=tone,
                offer_or_product=request.offer_or_product,
            )
            used_fallback = True
            num_guard_ok = True
            cta_match_ok = True
            _, passed_rules, failed_rules = BlueprintValidators.hook_conformance_guard(
                hook_text=blueprint_dict["hook_3s"]["text"],
                active_hook_rules=hook_rules,
            )

        # 4. Deterministic ML Rescore of Draft Hook & Caption
        slot_ctx = {
            "platform": platform,
            "business_niche": business_niche,
            "follower_count": strategy.follower_count_used,
            "audience_timezone": strategy.audience_timezone,
            "day_of_week": request.slot.day_of_week,
            "hour_local": request.slot.hour_local,
            "format_type": format_type,
        }

        baseline_res = StrategyPredictor.rescore(
            draft_caption="",
            slot_context=slot_ctx,
            campaign_goal=campaign_goal,
        )
        baseline_score = float(baseline_res["draft_predicted_score"])

        final_draft_text = f"{blueprint_dict['hook_3s']['text']}\n{blueprint_dict.get('caption', '')}"
        rescore_res = StrategyPredictor.rescore(
            draft_caption=final_draft_text,
            slot_context=slot_ctx,
            campaign_goal=campaign_goal,
        )
        draft_score = float(rescore_res["draft_predicted_score"])
        beats_baseline = draft_score >= baseline_score

        # 5. Persist to Database
        blueprint_id = str(uuid.uuid4())
        validation_info = {
            "numeric_guard_passed": num_guard_ok,
            "hook_rules_passed": passed_rules,
            "hook_rules_failed": failed_rules,
            "cta_type_matches_goal": cta_match_ok,
            "attempts": attempt_count,
            "used_fallback_template": used_fallback,
        }

        BlueprintRepository.save_blueprint(
            db=db,
            blueprint_id=blueprint_id,
            strategy_id=strategy.strategy_id,
            slot_dict=request.slot.model_dump(),
            topic=request.topic,
            language=language,
            blueprint_dict=blueprint_dict,
            validation_dict=validation_info,
            llm_model="mock" if used_fallback else "gpt-4o-mini",
            prompt_version=PROMPT_VERSION_AR if is_ar else PROMPT_VERSION_EN,
        )

        # 6. Format Response
        hook_features = blueprint_dict["hook_3s"]["features"]
        hook_3s_model = Hook3s(
            text=blueprint_dict["hook_3s"]["text"],
            char_count=blueprint_dict["hook_3s"]["char_count"],
            word_count=blueprint_dict["hook_3s"]["word_count"],
            features=Hook3sFeatures(
                hook_has_number=int(hook_features["hook_has_number"]),
                hook_has_question=int(hook_features["hook_has_question"]),
                hook_has_exclamation=int(hook_features["hook_has_exclamation"]),
            ),
            badge=blueprint_dict["hook_3s"].get("badge", "3-second hook"),
        )

        pacing_models = [
            PacingItem(
                index=int(item["index"]),
                kind=item["kind"],
                label=item["label"],
                on_screen_text=item["on_screen_text"],
                visual_direction=item["visual_direction"],
                duration_s=float(item["duration_s"]) if item.get("duration_s") is not None else None,
            )
            for item in blueprint_dict["visual_body_pacing"]
        ]

        content_model = BlueprintContent(
            post_objective=PostObjective(**blueprint_dict["post_objective"]),
            hook_3s=hook_3s_model,
            visual_body_pacing=pacing_models,
            cta=CallToAction(**blueprint_dict["cta"]),
            caption=blueprint_dict["caption"],
            hashtags=blueprint_dict.get("hashtags", []),
        )

        rescore_model = MlRescore(
            draft_predicted_score=draft_score,
            baseline_predicted_score=baseline_score,
            beats_baseline=beats_baseline,
        )

        validation_model = ValidationSummary(**validation_info)

        meta = MetaResponse(
            request_id=request_id,
            model_version=bundle.version,
            feature_schema_hash=bundle.schema_hash,
            generated_at=datetime.now(timezone.utc).isoformat(),
        )

        return BlueprintGenerateResponse(
            blueprint_id=blueprint_id,
            strategy_id=strategy.strategy_id,
            format=format_type,
            goal=campaign_goal,
            blueprint=content_model,
            ml_rescore=rescore_model,
            validation=validation_model,
            meta=meta,
        )
