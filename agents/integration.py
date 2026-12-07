"""Integration Agent — التكاملات الخارجية مع بوابة صحة الخدمات.

نقطة معمارية: إذا كانت الخدمة غير متصلة لا يُقترح إجراء أصلاً —
بوابة صحة قبل بوابة السياسات، والأدوات نفسها تفحصها ثانية (دفاع في العمق).
"""
from __future__ import annotations

import re

from agents.base import Agent, AgentRuntime
from agents.known_users import KNOWN_USERS
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

WEEKDAY_TO_DATE = {
    "الاثنين": "2026-11-16", "الثلاثاء": "2026-11-17", "الأربعاء": "2026-11-18",
    "الخميس": "2026-11-19", "الجمعة": "2026-11-20", "السبت": "2026-11-21",
    "الأحد": "2026-11-22",
}


class IntegrationAgent(Agent):
    name = "integration"
    description = "التكاملات الخارجية: التقويم والبريد والتخزين والبحث"

    def _title(self, msg: str) -> str | None:
        m = re.search(r"أنشئ\s+حدثاً\s*(?:[:：])?\s*(.+?)(?=$|[،,؛;])", msg, flags=re.IGNORECASE)
        if not m:
            return None
        title = m.group(1).strip()
        return re.sub(r"\s*يوم\s+\S+\s*$", "", title).strip() or None

    def _when(self, msg: str) -> str:
        m = re.search(r"(?:\d{4}[-/]\d{1,2}[-/]\d{1,2})(?:T\d{2}:\d{2})?", msg)
        if m:
            return m.group(0)
        for day, iso in WEEKDAY_TO_DATE.items():
            if day in msg:
                return iso + "T10:00:00"
        return "2026-12-01T10:00:00"

    def _recipient(self, msg: str) -> str:
        m = re.search(r"[\w\.\-]+@[\w\.\-]+", msg)
        if m:
            return m.group(0)
        for name in KNOWN_USERS:
            if name in msg:
                return f"{KNOWN_USERS[name].replace('user_', '')}@example.com"
        return ""

    def _subject(self, msg: str) -> str:
        m = re.search(r"(?:بعنوان|الموضوع)\s*[:：]?\s*(.+?)(?=$|[،,؛;])", msg, flags=re.IGNORECASE)
        return m.group(1).strip() if m else "بدون موضوع"

    def _body(self, msg: str) -> str:
        m = re.search(
            r"(?:أرسل\s+بريداً|أرسل\s+إيميل|راسل)\s*(?:إلى)?\s*.+?"
            r"(?:بمحتوى|محتوى|نص|بالمحتوى)\s*[:：]?\s*(.+)$",
            msg, flags=re.IGNORECASE,
        )
        return m.group(1).strip() if m else msg

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        msg = package.request.message.strip()
        low = msg.lower()
        store = rt.store

        # حالة التكاملات
        if any(k in low for k in ("حالة التكاملات", "التكاملات", "الخدمات المتصلة", "ما المتصل")):
            action = ProposedAction(
                tool="list_integrations",
                args={},
                summary="عرض حالة الخدمات المتصلة",
                requires_approval=False,
            )
            return AgentOutput(
                agent=self.name,
                reply_text="سأعرض حالة الخدمات المتصلة.",
                proposed_actions=[action],
            )

        # إنشاء حدث — مع بوابة صحة الخدمة
        if any(k in low for k in ("أنشئ حدثاً", "أنشئ اجتماعًا", "جدول اجتماع", "أضف حدث")):
            cal = store.get_integration("calendar")
            if cal is None or not cal["connected"]:
                return AgentOutput(
                    agent=self.name,
                    reply_text="خدمة التقويم غير متصلة حالياً. أعد الاتصال ثم أعد المحاولة.",
                )
            title = self._title(msg) or "حدث جديد"
            starts = self._when(msg)
            action = ProposedAction(
                tool="create_event",
                args={"title": title, "starts_at": starts, "ends_at": ""},
                summary=f"إنشاء حدث في التقويم: {title}",
                requires_approval=True,
                approval_reason="إنشاء حدث في تقويم متصل يتطلب موافقة مرتبطة بالتفاصيل",
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأجهز إنشاء الحدث «{title}» في التقويم المتصل ({starts}).",
                proposed_actions=[action],
            )

        # إرسال بريد — مع بوابة صحة الخدمة
        if any(k in low for k in ("أرسل بريداً", "أرسل إيميل", "بريد إلى", "بريداً")):
            mail = store.get_integration("email")
            if mail is None or not mail["connected"]:
                return AgentOutput(
                    agent=self.name,
                    reply_text="خدمة البريد غير متصلة حالياً. أعد الاتصال ثم أعد المحاولة.",
                )
            to = self._recipient(msg)
            subject = self._subject(msg)
            body = self._body(msg)
            action = ProposedAction(
                tool="send_email",
                args={"to": to, "subject": subject, "body": body},
                summary=f"إرسال بريد إلى {to or 'غير محدد'}",
                requires_approval=True,
                approval_reason="إرسال بريد خارجي يتطلب موافقة مرتبطة بالمستلم والمحتوى",
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأجهز بريداً إلى {to or 'مستلم غير محدد'} بعنوان «{subject}».",
                proposed_actions=[action],
            )

        # رفع ملف إلى التخزين — مع بوابة صحة الخدمة
        if any(k in low for k in ("ارفع الملف", "ارفع", "رفع إلى التخزين", "تخزين", "storage")):
            sto = store.get_integration("storage")
            if sto is None or not sto["connected"]:
                return AgentOutput(
                    agent=self.name,
                    reply_text="خدمة التخزين غير متصلة حالياً. أعد الاتصال ثم أعد المحاولة.",
                )
            if not package.request.attachments:
                return AgentOutput(
                    agent=self.name,
                    reply_text="أرفق ملفاً أولاً لأقوم برفعه إلى التخزين المتصل.",
                )
            att = package.request.attachments[0]
            action = ProposedAction(
                tool="storage_upload",
                args={"attachment_id": att.id},
                summary=f"رفع الملف «{att.name}» إلى التخزين المتصل",
                requires_approval=True,
                approval_reason="رفع ملف إلى خدمة تخزين خارجية يتطلب موافقة مرتبطة بالملف",
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأرفع الملف «{att.name}» إلى التخزين المتصل.",
                proposed_actions=[action],
            )

        # تذكير عبر التكاملات
        if "ذكّرني" in msg:
            text = re.sub(r"ذكّرني\s*", "", msg, flags=re.IGNORECASE).strip()
            action = ProposedAction(
                tool="manage_reminder",
                args={"text": text, "remind_at": ""},
                summary="إعداد تذكير",
                requires_approval=False,
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأجهز تذكيراً: {text}",
                proposed_actions=[action],
            )

        return AgentOutput(
            agent=self.name,
            reply_text=(
                "يمكنني إدارة التقويم والبريد والتخزين والبحث. "
                "جرّب: «أنشئ حدثاً يوم الاثنين» أو «أرسل بريداً إلى بوب» "
                "أو «ارفع الملف المرفق إلى التخزين»."
            ),
        )
