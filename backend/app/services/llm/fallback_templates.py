"""AdVisor Backend — Deterministic Fallback Blueprint Templates.

Generates rule-based, high-converting blueprints when LLM generation fails or exhausts retries.
Guarantees 100% compliance with numeric_guard, pacing constraints, and CTA contracts.
Reference: docs/04_system_architecture_and_specs.md §3.2.
"""

from typing import Any, Dict, List, Optional
import re

from ml_engine.preprocessing.hook_extractor import HookExtractor


class FallbackTemplates:
    """Deterministic fallback blueprint generator."""

    @classmethod
    def generate_fallback(
        cls,
        topic: str,
        format_type: str,
        campaign_goal: str,
        language: str = "en",
        tone: str = "educational",
        offer_or_product: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Returns a deterministic structured blueprint guaranteed to pass all validation guards."""
        is_ar = language.lower() == "ar"
        fmt = format_type.lower()
        goal = campaign_goal.lower()

        # Clean topic and extract number if present
        topic_numbers = re.findall(r"\d+", topic)
        num_str = topic_numbers[0] if topic_numbers else ""

        # 1. Objective statement
        if is_ar:
            if "save" in goal:
                obj_statement = f"تقديم دليل تعليمي واضح ومباشر حول {topic} ليحفظه المتابعون كمرجع."
                metric = "saves"
                cta_type = "save"
                cta_text = "احفظ هذا الدليل في المفضلة للرجوع إليه عند الحاجة."
            elif "loyalty" in goal:
                obj_statement = f"طرح رؤى قيّمة حول {topic} لتحفيز النقاش والمشاركة بين المتابعين."
                metric = "loyalty"
                cta_type = "comment"
                cta_text = "شاركنا رأيك في التعليقات: ما هي أكبر تجربة مررت بها في هذا الأمر؟"
            else:
                obj_statement = f"تسليط الضوء على أبرز ما يخص {topic} لزيادة وصول المنشور واكتشافه."
                metric = "reach"
                cta_type = "share"
                cta_text = "شارك هذا المنشور مع صديق مهتم بهذا المجال."
        else:
            if "save" in goal:
                obj_statement = f"Provide a practical checklist on {topic} so viewers save it for future reference."
                metric = "saves"
                cta_type = "save"
                cta_text = "Save this guide to refer back to it whenever you need it."
            elif "loyalty" in goal:
                obj_statement = f"Share actionable insights on {topic} to spark meaningful discussion and community engagement."
                metric = "loyalty"
                cta_type = "comment"
                cta_text = "What has your experience been with this? Share your thoughts below."
            else:
                obj_statement = f"Deliver clear and shareable value on {topic} to maximize organic discovery."
                metric = "reach"
                cta_type = "share"
                cta_text = "Share this post with someone who needs to see this today."

        # 2. Hook 3s
        if is_ar:
            if num_str:
                hook_text = f"{num_str} نقاط أساسية يجب معرفتها عن {topic}"
            else:
                hook_text = f"الدليل الأساسي والمباشر لفهم {topic}"
        else:
            if num_str:
                hook_text = f"{num_str} essential things you must know about {topic}"
            else:
                hook_text = f"The essential practical guide to {topic}"

        # Ensure length under 125 chars
        if len(hook_text) > 120:
            hook_text = hook_text[:117] + "..."

        hook_metrics = HookExtractor.extract_metrics(hook_text)
        hook_obj = {
            "text": hook_text,
            "char_count": hook_metrics["hook_length_chars"],
            "word_count": hook_metrics["hook_word_count"],
            "features": {
                "hook_has_number": hook_metrics["hook_has_number"],
                "hook_has_question": hook_metrics["hook_has_question"],
                "hook_has_exclamation": hook_metrics["hook_has_exclamation"],
            },
            "badge": "3-second hook",
        }

        # 3. Pacing items
        pacing_items: List[Dict[str, Any]] = []

        if fmt == "reel":
            if is_ar:
                pacing_items = [
                    {
                        "index": 1,
                        "kind": "scene",
                        "label": "المقدمة والخطاف",
                        "on_screen_text": hook_text,
                        "visual_direction": "لقطة قريبة متحدثاً بثقة مباشرة إلى الكاميرا مع نص بارز.",
                        "duration_s": 4.0,
                    },
                    {
                        "index": 2,
                        "kind": "scene",
                        "label": "المشكلة والتحدي",
                        "on_screen_text": f"التحدي الشائع الذي يواجهه الجميع في {topic}",
                        "visual_direction": "لقطة ديناميكية مع حركة كاميرا سريعة توضح المشكلة.",
                        "duration_s": 8.0,
                    },
                    {
                        "index": 3,
                        "kind": "scene",
                        "label": "الحل والخطوات",
                        "on_screen_text": "الحل العملي والخطوات التطبيقية المباشرة",
                        "visual_direction": "شرح عملي وتوضيح مرئي على الشاشة مع إشارات باليد.",
                        "duration_s": 10.0,
                    },
                    {
                        "index": 4,
                        "kind": "scene",
                        "label": "الدعوة لاتخاذ إجراء",
                        "on_screen_text": cta_text,
                        "visual_direction": "إشارة مباشرة إلى زر الحفظ أو المشاركة في التطبيق.",
                        "duration_s": 4.0,
                    },
                ]
            else:
                pacing_items = [
                    {
                        "index": 1,
                        "kind": "scene",
                        "label": "Hook Scene",
                        "on_screen_text": hook_text,
                        "visual_direction": "Close-up shot looking directly at camera with bold on-screen typography.",
                        "duration_s": 4.0,
                    },
                    {
                        "index": 2,
                        "kind": "scene",
                        "label": "The Core Challenge",
                        "on_screen_text": f"The biggest challenge people face with {topic}",
                        "visual_direction": "Dynamic b-roll illustrating the common obstacle with text overlay.",
                        "duration_s": 8.0,
                    },
                    {
                        "index": 3,
                        "kind": "scene",
                        "label": "Actionable Breakdown",
                        "on_screen_text": "Here is the exact framework to solve it",
                        "visual_direction": "Step-by-step screen demonstration or gestured explanation.",
                        "duration_s": 10.0,
                    },
                    {
                        "index": 4,
                        "kind": "scene",
                        "label": "Call To Action",
                        "on_screen_text": cta_text,
                        "visual_direction": "Direct pointer towards bookmark/share button with logo watermark.",
                        "duration_s": 4.0,
                    },
                ]

        elif fmt == "carousel":
            if is_ar:
                pacing_items = [
                    {
                        "index": 1,
                        "kind": "slide",
                        "label": "شريحة الغلاف",
                        "on_screen_text": hook_text,
                        "visual_direction": "تصميم غلاف عالي التباين بخلفية داكنة وعنوان رئيسي جذاب.",
                        "duration_s": None,
                    },
                    {
                        "index": 2,
                        "kind": "slide",
                        "label": "المشكلة والسياق",
                        "on_screen_text": f"لماذا يواجه معظم الناس صعوبة في {topic}؟",
                        "visual_direction": "نص موجز مع رسم توضيحي مبسط.",
                        "duration_s": None,
                    },
                    {
                        "index": 3,
                        "kind": "slide",
                        "label": "الركيزة الأساسية الأولى",
                        "on_screen_text": "الركيزة الأساسية لتطبيق الحل بالشكل الصحيح",
                        "visual_direction": "نص بخط واضح وقائمة نقطية منسقة.",
                        "duration_s": None,
                    },
                    {
                        "index": 4,
                        "kind": "slide",
                        "label": "الركيزة الأساسية الثانية",
                        "on_screen_text": "التطبيق العملي خطوة بخطوة لتحقيق أفضل نتيجة",
                        "visual_direction": "مخطط انسيابي بسيط يوضح الخطوات.",
                        "duration_s": None,
                    },
                    {
                        "index": 5,
                        "kind": "slide",
                        "label": "شريحة الملخص والدعوة",
                        "on_screen_text": cta_text,
                        "visual_direction": "شريحة ختامية أنيقة مع أيقونة حفظ ومشاركة واضحة.",
                        "duration_s": None,
                    },
                ]
            else:
                pacing_items = [
                    {
                        "index": 1,
                        "kind": "slide",
                        "label": "Cover Slide",
                        "on_screen_text": hook_text,
                        "visual_direction": "High-contrast dark canvas with bold header and brand accent outline.",
                        "duration_s": None,
                    },
                    {
                        "index": 2,
                        "kind": "slide",
                        "label": "The Core Obstacle",
                        "on_screen_text": f"Why most approaches to {topic} fail to deliver",
                        "visual_direction": "Concise typography with minimalistic supporting illustration.",
                        "duration_s": None,
                    },
                    {
                        "index": 3,
                        "kind": "slide",
                        "label": "Key Insight",
                        "on_screen_text": "The foundational principle you need to implement",
                        "visual_direction": "Clean bullet points with strong visual hierarchy.",
                        "duration_s": None,
                    },
                    {
                        "index": 4,
                        "kind": "slide",
                        "label": "Implementation Step",
                        "on_screen_text": "How to execute this step-by-step for optimal results",
                        "visual_direction": "Simple structured flowchart or diagram layout.",
                        "duration_s": None,
                    },
                    {
                        "index": 5,
                        "kind": "slide",
                        "label": "Summary & CTA",
                        "on_screen_text": cta_text,
                        "visual_direction": "Clean closing slide with prominent save/share icon prompts.",
                        "duration_s": None,
                    },
                ]

        else:  # static
            if is_ar:
                pacing_items = [
                    {
                        "index": 1,
                        "kind": "image",
                        "label": "التصميم الرئيسي",
                        "on_screen_text": hook_text,
                        "visual_direction": "صورة عالية الجودة أو بطاقة بيانية توضيحية مع نص رئيسي واضح.",
                        "duration_s": None,
                    }
                ]
            else:
                pacing_items = [
                    {
                        "index": 1,
                        "kind": "image",
                        "label": "Main Visual",
                        "on_screen_text": hook_text,
                        "visual_direction": "Focal graphic or clean single infographic card with bold header.",
                        "duration_s": None,
                    }
                ]

        # 4. Caption & Hashtags
        if is_ar:
            caption = (
                f"{hook_text}.\n\n"
                f"عند التعامل مع {topic}، يحتاج الكثيرون إلى توجيه عملي مباشر وواضح لتفادي الأخطاء المتكررة. "
                f"ركز دائماً على الخطوات الأساسية وقم بتطبيقها بانتظام.\n\n"
                f"{cta_text}"
            )
            hashtags = ["#نصائح", "#تطوير", "#استراتيجية", "#محتوى"]
        else:
            caption = (
                f"{hook_text}.\n\n"
                f"When approaching {topic}, having a clear and practical roadmap makes all the difference. "
                f"Focus on the core fundamentals first, implement consistently, and keep the process simple.\n\n"
                f"{cta_text}"
            )
            hashtags = ["#tips", "#strategy", "#content", "#insights"]

        return {
            "post_objective": {
                "statement": obj_statement,
                "primary_metric": metric,
            },
            "hook_3s": hook_obj,
            "visual_body_pacing": pacing_items,
            "cta": {
                "type": cta_type,
                "text": cta_text,
                "placement": "final_slide_and_caption" if fmt == "carousel" else "final_scene_and_caption",
            },
            "caption": caption,
            "hashtags": hashtags,
        }
