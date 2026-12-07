"""Archive Agent — الأرشفة والبحث في الأرشيف واسترجاع المستندات.

أرشفة واسترجاع بموافقة مرتبطة وصلاحية archive.manage؛
البحث قراءة فقط بصلاحية archive.read.
"""
from __future__ import annotations

import re

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

ARCHIVE_SEARCH_TRIGGERS = ("ابحث في الأرشيف", "في الأرشيف", "أرشيف", "بحث في الأرشيف")
RESTORE_TRIGGERS = ("استرجع", "استعادة", "أعد الملف", "أعد المستند", "restore")
ARCHIVE_TRIGGERS = ("أرشف", "أرشفة")


class ArchiveAgent(Agent):
    name = "archive"
    description = "الأرشفة والبحث في الأرشيف واسترجاع المستندات"

    @staticmethod
    def _extract_query(message: str) -> str:
        text = message
        for token in ("ابحث في الأرشيف", "ابحث في", "ابحث", "البحث في", "في الأرشيف", "أرشيف"):
            text = re.sub(re.escape(token) + r"\s*", "", text, flags=re.IGNORECASE)
        text = re.sub(r"^عن\s+", "", text, flags=re.IGNORECASE)
        return text.strip(" \t-–—:،,؛;؟?")

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        msg = package.request.message.strip()
        low = msg.lower()

        # (1) الاسترجاع من الأرشيف — موافقة مرتبطة (أولاً: «استرجع» تحدد النية)
        if any(k in low for k in RESTORE_TRIGGERS):
            m = re.search(r"(?:archive|arc)_[a-f0-9]+", msg)
            archive_id = m.group(0) if m else None
            if not archive_id:
                archives = rt.store.list_archives(limit=5)
                if not archives:
                    return AgentOutput(
                        agent=self.name,
                        reply_text="لا توجد مستندات في الأرشيف لاسترجاعها.",
                    )
                archive_id = archives[0]["id"]
            action = ProposedAction(
                tool="restore_document",
                args={"archive_id": archive_id},
                summary=f"استرجاع المستند {archive_id} من الأرشيف",
                requires_approval=True,
                approval_reason="استرجاع مستند من الأرشيف يغيّر حالة الملف ويتطلب موافقة مرتبطة",
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأستعيد المستند {archive_id} من الأرشيف إلى الملفات النشطة.",
                proposed_actions=[action],
            )

        # (2) الأرشفة — موافقة مرتبطة (قبل البحث: «أرشف» تحدد النية حتى لو ذكرت كلمة أرشيف لاحقاً)
        if any(k in low for k in ARCHIVE_TRIGGERS):
            attachments = package.request.attachments
            if not attachments:
                return AgentOutput(
                    agent=self.name,
                    reply_text=(
                        "أرفق ملفاً أولاً لأقوم بأرشفته. "
                        "مثال: «أرشف الملف المرفق مع ملاحظة: أرشيف 2026»."
                    ),
                )
            att = attachments[0]
            reason = ""
            m = re.search(r"(?:ملاحظة|سبب)\s*[:：]?\s*(.+?)(?=$|[،,؛;])", msg, flags=re.IGNORECASE)
            if m:
                reason = m.group(1).strip()
            action = ProposedAction(
                tool="archive_document",
                args={"attachment_id": att.id, "reason": reason},
                summary=f"أرشفة الملف «{att.name}»" + (f" (السبب: {reason})" if reason else ""),
                requires_approval=True,
                approval_reason="أرشفة ملف تنقله من الحالة النشطة وتتطلب موافقة مرتبطة بالملف",
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأرشف الملف «{att.name}»" + (f" — السبب: {reason}" if reason else "") + ".",
                proposed_actions=[action],
            )

        # (3) البحث في الأرشيف — قراءة فقط بلا موافقة
        if any(k in low for k in ARCHIVE_SEARCH_TRIGGERS):
            query = self._extract_query(msg) or msg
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

        return AgentOutput(
            agent=self.name,
            reply_text=(
                "يمكنني إدارة الأرشيف: أرشفة الملفات، البحث فيها، واسترجاعها. "
                "جرّب: «أرشف الملف المرفق» أو «ابحث في الأرشيف عن تقرير»."
            ),
        )
