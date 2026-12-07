"""Dashboard Agent — بناء لوحات معلومات ومؤشرات ورسوم بيانية.

حساب محلي بحت على بيانات مصرح بها → بلا موافقة، مع تحقق مستقل من المصدر.
"""
from __future__ import annotations

import re

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity


class DashboardAgent(Agent):
    name = "dashboard"
    description = "بناء لوحات معلومات ومؤشرات ورسوم بيانية من البيانات"

    @staticmethod
    def _detect_source(package: ContextPackage) -> str:
        low = package.request.message.lower()
        if any(k in low for k in ("المهام", "مهام", "tasks", "حالة المهام")):
            return "tasks"
        if any(k in low for k in ("الأحداث", "أحداث", "events", "تقويم")):
            return "events"
        if package.request.attachments:
            return "attachment"
        return "tasks"

    @staticmethod
    def _detect_chart(message: str) -> str:
        low = message.lower()
        if any(k in low for k in ("فئة", "تصنيف", "توزيع", "pie", "دائري")):
            return "pie"
        if any(k in low for k in ("اتجاه", "تطور", "مع الوقت", "التاريخ", "line", "خطي")):
            return "line"
        return "bar"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        msg = package.request.message.strip()
        source = self._detect_source(package)
        chart = self._detect_chart(msg)

        title = "لوحة معلومات"
        m = re.search(r"لوحة معلومات\s*(?:عن|حول|حسب|من|لحالة)?\s*[:：]?\s*(.+?)(?=$|[،,؛;])", msg, flags=re.IGNORECASE)
        if m:
            title = m.group(1).strip()

        args = {"source": source, "title": title, "chart_type": chart}
        if source == "attachment" and package.request.attachments:
            args["attachment_id"] = package.request.attachments[0].id

        action = ProposedAction(
            tool="generate_dashboard",
            args=args,
            summary=f"توليد لوحة معلومات ({source}، رسم {chart}) — {title}",
            requires_approval=False,
        )
        return AgentOutput(
            agent=self.name,
            reply_text=f"سأبني لوحة معلومات من المصدر «{source}» (رسم: {chart}).",
            proposed_actions=[action],
        )
