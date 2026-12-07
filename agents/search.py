"""Search Agent — البحث السريع والمتقدم وفي الأرشيف.

سريع (محادثة) ← متقدم متعدد المصادر مع تصفية وترتيب بالصلة ←
خارجي على الويب بموافقة. وطلبات الأرشيف تُوجَّه إلى search_archive.
"""
from __future__ import annotations

import re

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

KNOWN_USER_IDS = {"أليس": "user_alice", "بوب": "user_bob", "كارول": "user_carol"}

QUICK_TRIGGERS = ("ابحث في المحادثة", "دوّر في الرسائل", "ابحث بين الرسائل", "ابحث ضمن المحادثة")
EXTERNAL_TRIGGERS = ("الإنترنت", "الويب", "ويب", "الشبكة", "مصادر خارجية", "داخلي وخارجي", "خارجي")
ATTACHMENT_TRIGGERS = ("الملفات", "ملفات", "المرفقات", "مرفقات", "المستندات")
KB_TRIGGERS = ("قاعدة المعرفة", "الموسوعة", "معرفة عامة", "قاعدة بيانات المعرفة")
ARCHIVE_TRIGGERS = ("ابحث في الأرشيف", "في الأرشيف", "أرشيف", "بحث في الأرشيف")

_REMOVAL_TOKENS = (
    "ابحث عن", "ابحث في", "ابحث", "دوّر عن", "دوّر على", "دوّر", "أوجد", "اعثر على", "اعثر",
    "بحث متقدم", "بحث متقدّم", "بشكل متقدم", "متقدم", "متقدّم",
    "في المحادثة", "ضمن المحادثة", "بين الرسائل", "في الرسائل", "المحادثة", "الرسائل",
    "في الملفات", "في المرفقات", "من الملفات", "الملفات", "المرفقات", "المستندات",
    "قاعدة المعرفة", "قاعدة بيانات المعرفة",
    "في الإنترنت", "على الإنترنت", "في الويب", "من الويب", "الإنترنت",
    "من الأسبوع الماضي", "من الشهر الماضي",
)


class SearchAgent(Agent):
    name = "search"
    description = "البحث السريع والمتقدم في المحادثة والملفات وقاعدة المعرفة والويب"

    @staticmethod
    def _extract_query(message: str) -> str:
        text = message
        for token in _REMOVAL_TOKENS:
            text = re.sub(re.escape(token) + r"\s*", "", text, flags=re.IGNORECASE)
        text = text.strip(" \t-–—:،,؛;؟?")
        text = re.sub(r"^عن\s+", "", text, flags=re.IGNORECASE)
        text = re.sub(r"^من\s+", "", text, flags=re.IGNORECASE)
        return text.strip()

    @staticmethod
    def _extract_authors(message: str) -> list[str]:
        authors = []
        for name, uid in KNOWN_USER_IDS.items():
            if name in message:
                authors.append(uid)
        return authors

    @staticmethod
    def _extract_kinds(message: str) -> list[str]:
        kinds = ["conversation"]
        if any(k in message for k in ATTACHMENT_TRIGGERS):
            kinds.append("attachment")
        if any(k in message for k in KB_TRIGGERS):
            kinds.append("kb")
        return kinds

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        message = package.request.message.strip()
        low = message.lower()

        # (0) بحث في الأرشيف — يُوجَّه إلى أداة search_archive
        if any(k in low for k in ARCHIVE_TRIGGERS):
            query = self._extract_query(message) or message
            action = ProposedAction(
                tool="search_archive",
                args={"query": query, "limit": 30},
                summary=f"البحث في الأرشيف عن: {query}",
                requires_approval=False,
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأبحث في الأرشيف عن «{query}».",
                proposed_actions=[action],
            )

        # (أ) بحث سريع داخل المحادثة فقط
        if any(k in low for k in QUICK_TRIGGERS):
            query = self._extract_query(message)
            action = ProposedAction(
                tool="search_messages",
                args={"query": query, "conversation_id": package.request.conversation_id, "limit": 20},
                summary=f"بحث سريع في المحادثة عن: {query}",
                requires_approval=False,
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأبحث الآن في المحادثة عن «{query}».",
                proposed_actions=[action],
            )

        # (ب) بحث متقدم متعدد المصادر
        advanced = any(k in low for k in ("بحث متقدم", "بحث متقدّم", "متقدم", "متقدّم", "فلترة", "مصادر متعددة"))
        advanced = advanced or (
            any(k in low for k in ("ابحث", "دوّر", "اعثر"))
            and any(k2 in low for k2 in ("ملفات", "مصادر", "قاعدة"))
        )
        if advanced:
            query = self._extract_query(message)
            authors = self._extract_authors(message)
            kinds = self._extract_kinds(message)
            action = ProposedAction(
                tool="search_advanced",
                args={
                    "query": query,
                    "conversation_id": package.request.conversation_id,
                    "kinds": kinds,
                    "authors": authors,
                    "limit": 20,
                },
                summary=(
                    f"بحث متقدم عن: {query} — المصادر: {', '.join(kinds)}"
                    + (f" — المؤلفون: {', '.join(authors)}" if authors else "")
                ),
                requires_approval=False,
            )
            return AgentOutput(
                agent=self.name,
                reply_text=(
                    f"سأجري بحثاً متقدماً عن «{query}» في: {', '.join(kinds)}"
                    + (f" (للمؤلفين: {', '.join(authors)})" if authors else "") + "."
                ),
                proposed_actions=[action],
            )

        # (ج) بحث ويب خارجي — موافقة مطلوبة
        if any(k in low for k in EXTERNAL_TRIGGERS) and any(k in low for k in ("ابحث", "دوّر", "اعثر")):
            query = self._extract_query(message)
            action = ProposedAction(
                tool="search_web",
                args={"query": query},
                summary=f"بحث خارجي على الويب عن: {query}",
                requires_approval=True,
                approval_reason="البحث الخارجي يرسل الاستعلام إلى خدمة خارجية ويتطلب موافقة مرتبطة بالاستعلام",
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأبحث خارجياً على الويب عن «{query}» (يتطلب موافقتك).",
                proposed_actions=[action],
            )

        # (د) افتراضي: بحث متقدم محلي
        query = self._extract_query(message) or message
        action = ProposedAction(
            tool="search_advanced",
            args={
                "query": query,
                "conversation_id": package.request.conversation_id,
                "kinds": ["conversation", "kb"],
                "authors": [],
                "limit": 20,
            },
            summary=f"بحث عن: {query}",
            requires_approval=False,
        )
        return AgentOutput(
            agent=self.name,
            reply_text=f"سأبحث عن «{query}» في المحادثة وقاعدة المعرفة.",
            proposed_actions=[action],
        )
