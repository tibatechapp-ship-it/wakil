"""Report Agent — تقارير منظمة بأقسام وملخصات وتوصيات."""
from __future__ import annotations

import re

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity


class ReportAgent(Agent):
    name = "report"
    description = "إنتاج تقارير منظمة مع أقسام وملخصات وتوصيات"

    @staticmethod
    def _detect_source(package: ContextPackage) -> str:
        low = package.request.message.lower()
        if any(k in low for k in ("المهام", "مهام", "tasks")):
            return "tasks"
        if any(k in low for k in ("الأحداث", "أحداث", "events", "تقويم")):
            return "events"
        if package.request.attachments:
            return "attachment"
        return "tasks"

    @staticmethod
    def _extract_title(message: str) -> str:
        m = re.search(
            r"(?:تقرير|أعد تقريراً|أنشئ تقريراً|جهز تقريراً)\s*"
            r"(?:عن|حول|حسب|بشأن)?\s*[:：]?\s*(.+?)(?=$|[،,؛;])",
            message, flags=re.IGNORECASE,
        )
        if m:
            return m.group(1).strip()
        return "تقرير الأداء"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        source = self._detect_source(package)
        title = self._extract_title(package.request.message)

        args = {"source": source, "title": title}
        if source == "attachment" and package.request.attachments:
            args["attachment_id"] = package.request.attachments[0].id

        action = ProposedAction(
            tool="generate_report",
            args=args,
            summary=f"توليد تقرير ({source}) — {title}",
            requires_approval=False,
        )
        return AgentOutput(
            agent=self.name,
            reply_text=f"سأجهز تقريراً من المصدر «{source}» بعنوان «{title}».",
            proposed_actions=[action],
        )
