"""Document Agent — قراءة المستندات وتحليلها واستخراج البيانات والمقارنة."""
from __future__ import annotations

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity


class DocumentAgent(Agent):
    name = "document"
    description = "قراءة وتحليل المستندات واستخراج البيانات والمقارنة"

    @staticmethod
    def _infer_operation(message: str) -> str:
        m = message.lower()
        if "قارن" in m or "مقارنة" in m:
            return "compare"
        if "استخرج" in m or "بيانات" in m or "جدول" in m:
            return "extract"
        if "لخص" in m or "تلخيص" in m or "ملخص" in m:
            return "summarize"
        return "analyze"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        attachments = package.request.attachments
        if not attachments:
            return AgentOutput(
                agent=self.name,
                reply_text=(
                    "لم أجد ملفات مرفقة بالطلب. أرفق ملفاً (نص/CSV/مستند) "
                    "لأقوم بتحليله، مثل: «استخرج الجدول من الملف المرفق»."
                ),
            )

        op = self._infer_operation(package.request.message)
        if op == "compare" and len(attachments) < 2:
            op = "analyze"

        action = ProposedAction(
            tool="document_analysis",
            args={
                "document_ids": [a.id for a in attachments],
                "operation": op,
            },
            summary=f"تحليل {len(attachments)} مستند (العملية: {op})",
            requires_approval=False,  # قراءة/تحليل ملفات مرفقة بإذن المستخدم
        )
        return AgentOutput(
            agent=self.name,
            reply_text=f"سأحلل {len(attachments)} مستند/مستندات (العملية: {op}) وأعرض النتيجة.",
            proposed_actions=[action],
        )
