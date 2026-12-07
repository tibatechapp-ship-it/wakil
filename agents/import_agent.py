"""Import Agent — استيراد بيانات من ملفات CSV/JSON (بموافقة مرتبطة).

ملاحظة تسمية: الملف import_agent.py (لا import.py) لتفادي التعارض
مع الكلمة المحجوزة `import` في بايثون.
"""
from __future__ import annotations

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity


class ImportAgent(Agent):
    name = "import"
    description = "استيراد بيانات من ملفات CSV/JSON إلى النظام"

    @staticmethod
    def _detect_target(message: str) -> str:
        low = message.lower()
        if any(k in low for k in ("أحداث", "events", "تقويم")):
            return "events"
        return "tasks"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        attachments = package.request.attachments
        if not attachments:
            return AgentOutput(
                agent=self.name,
                reply_text="أرفق ملف بيانات (CSV/JSON) لاستيراده إلى النظام.",
            )
        att = attachments[0]
        target = self._detect_target(package.request.message)

        action = ProposedAction(
            tool="import_data",
            args={"attachment_id": att.id, "target": target},
            summary=f"استيراد بيانات من «{att.name}» إلى {target}",
            requires_approval=True,
            approval_reason="استيراد بيانات يُنشئ سجلات في النظام ويتطلب موافقة مرتبطة بالملف والهدف",
        )
        return AgentOutput(
            agent=self.name,
            reply_text=f"سأستورد بيانات «{att.name}» إلى {target}.",
            proposed_actions=[action],
        )
