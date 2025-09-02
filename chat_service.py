import json
import time
from typing import Dict, Any, Tuple
from models import ChatRequest, ChatResponse
from memory import Memory
from provider import call_chat
from prompt import SYSTEM_PROMPT
from intent_schema import ALLOWED_INTENTS, heuristic_intent_and_params, safe_json
from present_query import build_sql

class ChatService:
    def __init__(self):
        self.memory = Memory(max_messages=20)

    def _format_context(self, ctx: Dict[str, Any] | None) -> str:
        if not ctx:
            return ""
        # simple key=value list
        parts = []
        for k, v in ctx.items():
            parts.append(f"{k}={v}")
        return " | ".join(parts)

    def _intent_from_llm(self, history, user_msg: str, ctx: Dict[str, Any]) -> Tuple[str, Dict[str, Any], float, Dict[str,int], str, str]:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        # Optionally include a slim history window for context
        for m in history[-6:]:
            messages.append(m)
        context_str = self._format_context(ctx)
        user_compound = user_msg if not context_str else f"{user_msg}\n\n[context] {context_str}"
        messages.append({"role": "user", "content": user_compound})

        j, usage, provider, model = call_chat(messages)

        text = ""
        # Unify different provider shapes
        if "choices" in j and j["choices"]:
            text = j["choices"][0]["message"]["content"] or ""
        elif "result" in j:
            text = j["result"]
        parsed = safe_json(text) or {}
        intent = parsed.get("intent")
        params = parsed.get("params") or {}
        conf = float(parsed.get("confidence") or 0.0)

        if intent not in ALLOWED_INTENTS:
            # fallback heuristic
            intent, params = heuristic_intent_and_params(user_msg)
            conf = max(conf, 0.5)
        return intent, params, conf, usage, provider, model

    def _nl_answer(self, intent: str, params: Dict[str, Any]) -> str:
        # Lightweight, data-agnostic NL answer (we do not execute SQL).
        if intent == "asset_count_total":
            return "سيقوم الاستعلام بحساب إجمالي عدد الأصول باستثناء الحالة Disposed."
        if intent == "asset_count_by_site":
            return "سيعرض الاستعلام عدد الأصول لكل موقع (Site) بترتيب تنازلي."
        if intent == "asset_value_by_site":
            return "سيجمع الاستعلام قيمة الأصول (Cost) لكل موقع باستثناء Disposed."
        if intent == "assets_purchased_this_year":
            return "سيحسب الاستعلام عدد الأصول التي تم شراؤها خلال السنة التقويمية الحالية."
        if intent == "top_vendor_by_asset_count":
            return "سيُرجع الاستعلام المورد الأعلى من حيث عدد الأصول المورّدة."
        if intent == "total_billed_last_quarter":
            return "سيُرجع الاستعلام إجمالي المبالغ المفوترة خلال الربع السابق."
        if intent == "open_po_count":
            return "سيحسب الاستعلام عدد أوامر الشراء بحالة Open فقط."
        if intent == "asset_breakdown_by_category":
            return "سيعرض الاستعلام توزيع الأصول حسب الفئة (Category)."
        if intent == "sales_orders_for_customer_last_month":
            customer = params.get("customer")
            if customer:
                return f"سيحسب الاستعلام عدد أوامر البيع للشهر الماضي للعميل: {customer}."
            return "سيحسب الاستعلام عدد أوامر البيع للشهر الماضي لعميل محدد (يرجى تحديد اسم أو كود العميل)."
        return "سيقوم الاستعلام بإرجاع البيانات المطلوبة وفق النية المحددة."

    def handle_chat(self, req: ChatRequest) -> ChatResponse:
        history = self.memory.get(req.session_id)
        # append user message to history first for continuity
        history.append({"role": "user", "content": req.message})

        try:
            intent, params, conf, usage, provider, model = self._intent_from_llm(history, req.message, req.context or {})
            sql = build_sql(intent, params)
            nl = self._nl_answer(intent, params)

            # Save assistant "plan" into memory (not the SQL text to reduce tokens)
            plan_summary = json.dumps({"intent": intent, "params": params, "confidence": conf}, ensure_ascii=False)
            history.append({"role": "assistant", "content": plan_summary})

            return ChatResponse(
                natural_language_answer=nl,
                sql_query=sql,
                token_usage=usage,
                latency_ms=0,  # filled by caller
                provider=provider,
                model=model,
                status="ok",
            )
        except Exception as e:
            
            return ChatResponse(
                natural_language_answer=str(e),
                sql_query="",
                token_usage={"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
                latency_ms=0,
                provider="unknown",
                model="unknown",
                status="error",
                error_message=str(e),
            )
