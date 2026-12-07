"""Notification Agent — إنشاء وعرض وإدارة الإشعارات والتنبيهات.

الإشعارات بينية (تُرسَل لآخرين → موافقة + صلاحية notification.send)،
بينما التذكيرات الشخصية من اختصاص Reminder Agent.
"""
from __future__ import annotations

import re

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

KNOWN_USERS = {"أليس": "user_alice", "بوب": "user_bob", "كارول": "user_carol"}

CREATE_TRIGGERS = ("نبهني", "نبه", "أبلغني", "أرسل إشعاراً", "أرسل إشعار", "إشعاراً", "تنبيه", "نوطة")
LIST_TRIGGERS = ("اعرض الإشعارات", "ما الإشعارات", "إشعاراتي", "المنبهات", "عرض الإشعارات")
READ_TRIGGERS = ("علّم", "كمقروء", "قرأت الإشعار")

_DAYS = {
    "غداً": "2026-11-16", "بعد غد": "2026-11-17",
    "الاثنين": "2026-11-16", "الثلاثاء": "2026-11-17", "الأربعاء": "2026-11-18",
    "الخميس": "2026-11-19", "الجمعة": "2026-11-20", "السبت": "2026-11-21", "الأحد": "2026-11-22",
}


def _extract_due(text: str) -> str:
    m = re.search(r"(?:\d{4}[-/]\d{1,2}[-/]\d{1,2})(?:T\d{2}:\d{2})?", text)
    if m:
        return m.group(0)
    for token, iso in _DAYS.items():
        if token in text:
            return iso + "T09:00:00"
    return ""


def _extract_recipient(message: str, user: UserIdentity) -> str:
    """المستلم الافتراضي هو المستخدم نفسه ما لم يُذكر اسم آخر."""
    for name, uid in KNOWN_USERS.items():
        if name in message and uid != user.id:
            return uid
    return user.id


class NotificationAgent(Agent):
    name = "notification"
    description = "إنشاء وعرض وإدارة الإشعارات والتنبيهات"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        msg = package.request.message.strip()
        low = msg.lower()

        # عرض الإشعارات
        if any(k in low for k in LIST_TRIGGERS):
            action = ProposedAction(
                tool="list_notifications",
                args={"limit": 30},
                summary="عرض الإشعارات",
                requires_approval=False,
            )
            return AgentOutput(
                agent=self.name,
                reply_text="سأعرض الإشعارات المتاحة لك.",
                proposed_actions=[action],
            )

        # تعليم كمقروء
        if any(k in low for k in READ_TRIGGERS) and ("إشعار" in low or "notification_" in low):
            m = re.search(r"notification_[a-f0-9]+", msg)
            notification_id = m.group(0) if m else None
            if not notification_id:
                notifs = rt.store.list_notifications(user.id, unread_only=True, limit=1)
                if notifs:
                    notification_id = notifs[0]["id"]
            if not notification_id:
                return AgentOutput(
                    agent=self.name,
                    reply_text="لا توجد إشعارات غير مقروءة لتعليمها.",
                )
            action = ProposedAction(
                tool="mark_notification_read",
                args={"notification_id": notification_id},
                summary=f"تعليم إشعار كمقروء ({notification_id})",
                requires_approval=False,
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأعلّم الإشعار {notification_id} كمقروء.",
                proposed_actions=[action],
            )

        # إنشاء إشعار
        if any(k in low for k in CREATE_TRIGGERS):
            recipient = _extract_recipient(msg, user)
            due = _extract_due(msg)
            text = msg
            for token in CREATE_TRIGGERS:
                text = re.sub(re.escape(token) + r"\s*", "", text, flags=re.IGNORECASE)
            text = re.sub(r"^\s*(?:إلى|لـ|ل)\s*\S+\s*", "", text)
            text = text.strip(" \t-–—:،,؛;؟?") or "تنبيه"
            action = ProposedAction(
                tool="send_notification",
                args={"to_user_id": recipient, "text": text, "due_at": due},
                summary=f"إرسال إشعار إلى {recipient}" + (f" (الموعد: {due})" if due else ""),
                requires_approval=True,
                approval_reason="إرسال إشعار لمستخدم يتطلب موافقة مرتبطة بالمستلم والمحتوى",
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأجهز إشعاراً إلى {recipient}: «{text}»" + (f" — {due}" if due else "") + ".",
                proposed_actions=[action],
            )

        return AgentOutput(
            agent=self.name,
            reply_text="يمكنني إدارة الإشعارات. جرّب: «نبهني قبل الاجتماع بيوم» أو «اعرض إشعاراتي».",
        )
