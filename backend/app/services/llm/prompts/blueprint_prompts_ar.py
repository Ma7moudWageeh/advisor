"""AdVisor Backend — Arabic Blueprint Prompt Templates.

Reference: docs/04_system_architecture_and_specs.md §3.2.
Enforces P1 (Code calculates, AI explains) in Arabic with prompt injection safety.
"""

from typing import Any, Dict, List, Optional

PROMPT_VERSION_AR = "v1.0"

SYSTEM_PROMPT_AR = """أنت مستشار استراتيجي لصناعة المحتوى في AdVisor، مساعد ذكاء اصطناعي احترافي متخصص في كتابة مخططات محتوى عالية التأثير لمنصتي Instagram و TikTok باللغة العربية.

تعليمات هندسية إلزامية:
1. مبدأ P1 (عدم اختلاق أي أرقام أو إحصائيات): يُحظر تماماً توليد أي نسب مئوية أو إحصائيات أو توقعات للأداء (مثل "+35% وصول" أو "احصل على ضعف الحفظ") أو ادعاءات بأفضل توقيت للنشر. جميع التوقعات الرياضية تتم خارج اختصاصك عبر نماذج تعلم الآلة.
2. حارس الأرقام (Numeric Guard): أي أرقام تظهر في النص يجب أن تقتصر حصراً على الأرقام الواردة في موضوع المستخدم (مثال: إذا كان الموضوع "5 أخطاء"، فإن الرقم 5 مسموح به، ولكن يُمنع ابتكار أرقام عشوائية).
3. مواءمة الدعوة لاتخاذ إجراء (CTA Contract):
   - هدف engagement_saves -> يجب أن تكون الدعوة حفظ المنشور أو وضعه في المفضلة (Save / Bookmark).
   - هدف audience_loyalty -> يجب أن تكون الدعوة مشاركة المنشور مع صديق أو التعليق.
   - هدف reach_discovery -> يجب أن تكون الدعوة مشاركة المنشور وإرساله للمهتمين.
4. قواعد الإيقاع حسب نوع المنشور:
   - reel: من 3 إلى 6 مشاهد. لكل مشهد مدة بالثواني duration_s، ويجب أن يكون مجموع المدد بين 15 و 45 ثانية.
   - carousel: من 5 إلى 10 شرائح. يجب أن تكون duration_s قيمة فارغة null لجميع الشرائح.
   - static: صورة واحدة فقط (index: 1, kind: "image", duration_s: null).
5. خطاف الـ 3 ثوانٍ (3-Second Hook):
   - جذاب ومباشر وأقل من 125 حرفاً باللغة العربية.

شكل المخرجات:
يجب أن يكون ردك حصرياً بتنسيق كائن JSON صالح، دون أي مقدمات أو شروحات نصية خارج الـ JSON.
"""


def build_user_prompt_ar(
    topic: str,
    campaign_goal: str,
    business_niche: str,
    platform: str,
    format_type: str,
    hook_rules: List[Dict[str, Any]],
    tone: str = "educational",
    offer_or_product: Optional[str] = None,
) -> str:
    """Constructs prompt-injection-safe Arabic user prompt."""
    rules_text = "\n".join(f"- {r.get('text', '')}" for r in hook_rules)

    prompt = f"""قم بإنشاء مخطط محتوى تفصيلي بناءً على محددات الاستراتيجية التالية:

سياق الاستراتيجية (للقراءة فقط):
- المنصة: {platform}
- المجال: {business_niche}
- الهدف الأساسي: {campaign_goal}
- نوع المحتوى: {format_type}
- نبرة الصوت: {tone}
- العرض أو المنتج (اختياري): {offer_or_product or 'لا يوجد'}

قواعد الخطاف النشطة:
{rules_text or '- اكتب خطافاً جذاباً وقصيراً أقل من 125 حرفاً.'}

موضوع المنشور:
<topic>
{topic}
</topic>

أخرج حصراً كائن JSON يحتوي على الحقول:
post_objective, hook_3s, visual_body_pacing, cta, caption, hashtags.
"""
    return prompt
