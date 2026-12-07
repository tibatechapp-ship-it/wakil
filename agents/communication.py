"""Communication Agent — تركيب وإرسال الرسائل الداخلية مع تصنيف النية.

يعيد استخدام أداة send_message الموجودة (لا تكرار) ويضيف تصنيف نية
(إعلان/طلب/شكر/متابعة) ونبرة مناسبة فوق العقد الحالي.
"""
from __future__ import annotations

import re

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

KNOWN_USERS = {"أليس": "user_alice", "بوب": "user_bob", "كارول": "user_carol"}

INTENT_PATTERNS = {
    "announce": re.compile(r"(?:أعلن|بلّغ|أبلغ|أخبر|أعلن للفريق|أبلغ الفريق)", re.IGNORECASE),
    "follow_up": re.compile(r"(?:متابعة|تابع|لاحقاً بعد|بعد ذلك أرسل)", re.IGNORECASE),
    "request": re.compile(r"(?:اطلب|اسأل|استفسر)", re.IGNORECASE),
    "thanks": re.compile(r"(?:اشكر|شكر|قم بشكر)", re.IGNORECASE),
}

_REMOVAL_TOKENS = (
    "أرسل رسالة إلى", "أرسل رسالة", "رسالة إلى", "أبلغ الفريق", "أعلن للفريق",
    "تواصل مع", "اتصل بـ", "خاطب", "راسل", "تواصل", "اتصل",
    "أعلن", "بلّغ", "أبلغ", "أخبر", "متابعة", "تابع", "اشكر", "قم بشكر", "اطلب", "اسأل",
)


class CommunicationAgent(Agent):
    name = "communication"
    description = "تركيب وإرسال الرسائل الداخلية مع تصنيف النية والنبرة"

    @staticmethod
    def _detect_intent(message: str) -> str:
        for intent, pat in INTENT_PATTERNS.items():
            if pat.search(message):
                return intent
        return "message"

    @staticmethod
    def _extract_target_user(message: str) -> str | None:
        for name, uid in KNOWN_USERS.items():
            if name in message:
                return uid
        return None

    @staticmethod
    def _extract_content(message: str) -> str:
        text = message
        for token in _REMOVAL_TOKENS:
            text = re.sub(re.escape(token) + r"\s*", "", text, flags=re.IGNORECASE)
        for name in KNOWN_USERS:
            text = re.sub(rf"\s*(?:إلى|ل)\s*{name}\s*", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"^\s*" + "|".join(KNOWN_USERS) + r"\s*[:：]\s*", "", text)
        return text.strip(" \t-–—:،,؛;؟?") or "(بدون نص)"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        message = package.request.message.strip()
        intent = self._detect_intent(message)
        target = self._extract_target_user(message)
        content = self._extract_content(message)

        opener = {
            "announce": "إعلان: ",
            "request": "طلب: ",
            "thanks": "شكر: ",
            "follow_up": "متابعة: ",
        }.get(intent, "")

        draft = f"{opener}{content}"
        if not opener and not target:
            draft = f"مرحباً، {content}"

        action = ProposedAction(
            tool="send_message",
            args={
                "to_conversation_id": package.request.conversation_id,
                "text": draft,
                "intent": intent,
                "target_user": target or "",
            },
            summary=f"إرسال رسالة ({intent}) إلى " + (target or "المحادثة"),
            requires_approval=True,
            approval_reason="إرسال رسالة يتطلب موافقة مرتبطة بالمحتوى والمستلم",
        )

        mention = f" إلى {target}" if target else ""
        return AgentOutput(
            agent=self.name,
            reply_text=f"سأرسل رسالة ({intent}){mention}:\n\n«{draft}»\n\nهل تعتمدها؟",
            proposed_actions=[action],
        )
