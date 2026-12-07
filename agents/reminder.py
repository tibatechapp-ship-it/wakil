"""Reminder Agent — التذكيرات الشخصية.

التذكيرات شخصية للمستخدم نفسه فقط (بلا موافقة)، بينما التنبيه لآخرين
من اختصاص Notification Agent بموافقة مرتبطة.
"""
from __future__ import annotations

import re

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

CREATE_TRIGGERS = ("ذكّرني", "ذكّر", "تذكير", "منبه", "أضف تذكيراً")
LIST_TRIGGERS = (
    "اعرض التذكيرات", "التذكيرات", "تذكيراتي", "ما التذكيرات", "عرض التذكيرات",
    "اعرض المنبهات", "عرض المنبهات", "ما المنبهات", "المنبهات", "منبهاتي",
)
DISMISS_TRIGGERS = ("ألغِ التذكير", "ألغِ", "إلغاء التذكير", "إلغاء", "أنهي التذكير", "dismiss")

_WEEKDAY_TO_DATE = {
    "الاثنين": "2026-11-16", "الثلاثاء": "2026-11-17", "الأربعاء": "2026-11-18",
    "الخميس": "2026-11-19", "الجمعة": "2026-11-20", "السبت": "2026-11-21", "الأحد": "2026-11-22",
}


def _extract_when(text: str) -> str:
    m = re.search(r"(?:\d{4}[-/]\d{1,2}[-/]\d{1,2})(?:T\d{2}:\d{2})?", text)
    if m:
        return m.group(0)
    for token, iso in _WEEKDAY_TO_DATE.items():
        if token in text:
            return iso + "T09:00:00"
    if "غداً" in text or "غدًا" in text:
        return "2026-11-16T09:00:00"
    if "بعد غد" in text:
        return "2026-11-17T09:00:00"
    return ""


class ReminderAgent(Agent):
    name = "reminder"
    description = "إدارة التذكيرات الشخصية: إنشاء وعرض وإلغاء"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        msg = package.request.message.strip()
        low = msg.lower()

        # (1) عرض التذكيرات
        if any(k in low for k in LIST_TRIGGERS):
            action = ProposedAction(
                tool="list_reminders",
                args={"limit": 50},
                summary="عرض التذكيرات الشخصية",
                requires_approval=False,
            )
            return AgentOutput(
                agent=self.name,
                reply_text="سأعرض تذكيراتك الشخصية.",
                proposed_actions=[action],
            )

        # (2) إلغاء تذكير
        if any(k in low for k in DISMISS_TRIGGERS):
            m = re.search(r"rem_[a-f0-9]+", msg)
            reminder_id = m.group(0) if m else None
            if not reminder_id:
                active = rt.store.list_reminders(user.id, active_only=True, limit=1)
                if not active:
                    return AgentOutput(
                        agent=self.name,
                        reply_text="لا توجد تذكيرات نشطة لإلغائها.",
                    )
                reminder_id = active[0]["id"]
            action = ProposedAction(
                tool="dismiss_reminder",
                args={"reminder_id": reminder_id},
                summary=f"إلغاء التذكير {reminder_id}",
                requires_approval=False,
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سألغي التذكير {reminder_id}.",
                proposed_actions=[action],
            )

        # (3) إنشاء تذكير شخصي
        if any(low.startswith(t) for t in CREATE_TRIGGERS) or any(k in low for k in CREATE_TRIGGERS):
            text = msg
            for token in CREATE_TRIGGERS:
                text = re.sub(re.escape(token) + r"\s*", "", text, flags=re.IGNORECASE)
            text = text.strip(" \t-–—:،,؛;؟?")
            when = _extract_when(msg)
            if not text:
                return AgentOutput(
                    agent=self.name,
                    reply_text="اذكر نص التذكير، مثل: «ذكّرني باجتماع الغد صباحاً».",
                )
            action = ProposedAction(
                tool="create_reminder",
                args={"text": text, "remind_at": when},
                summary=f"إنشاء تذكير: {text}" + (f" (الموعد: {when})" if when else ""),
                requires_approval=False,
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأجهز تذكيراً:\n«{text}»" + (f"\nالموعد: {when}" if when else ""),
                proposed_actions=[action],
            )

        return AgentOutput(
            agent=self.name,
            reply_text=(
                "يمكنني إدارة تذكيراتك الشخصية. جرّب: "
                "«ذكّرني باجتماع الغد صباحاً» أو «اعرض تذكيراتي»."
            ),
        )
