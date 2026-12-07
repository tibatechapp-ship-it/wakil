"""Export Agent — تصدير البيانات إلى ملفات CSV/JSON (بموافقة مرتبطة)."""
from __future__ import annotations

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

SOURCE_KEYWORDS = {
    "tasks": ("المهام", "مهام", "tasks", "المهمات"),
    "events": ("الأحداث", "أحداث", "events", "تقويم"),
    "messages": ("الرسائل", "رسائل", "محادثة", "messages"),
}


class ExportAgent(Agent):
    name = "export"
    description = "تصدير البيانات إلى ملفات CSV/JSON"

    @staticmethod
    def _detect_source(message: str) -> str:
        low = message.lower()
        for src, kws in SOURCE_KEYWORDS.items():
            if any(k in low for k in kws):
                return src
        return "tasks"

    @staticmethod
    def _detect_format(message: str) -> str:
        if "json" in message.lower():
            return "json"
        return "csv"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        msg = package.request.message.strip()
        source = self._detect_source(msg)
        fmt = self._detect_format(msg)
        label = f"تصدير_{source}_{fmt}"

        action = ProposedAction(
            tool="export_data",
            args={"source": source, "format": fmt, "label": label},
            summary=f"تصدير بيانات «{source}» إلى ملف {fmt.upper()}",
            requires_approval=True,
            approval_reason="تصدير البيانات ينتج ملفاً خارجياً ويتطلب موافقة مرتبطة بالمصدر والنطاق",
        )
        return AgentOutput(
            agent=self.name,
            reply_text=f"سأصدّر بيانات «{source}» إلى ملف {fmt.upper()}.",
            proposed_actions=[action],
        )
