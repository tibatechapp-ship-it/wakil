"""Writing Agent — الكتابة وإعادة الصياغة والنبرة."""
from __future__ import annotations

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity


class WritingAgent(Agent):
    name = "writing"
    description = "صياغة النصوص وإعادة كتابتها وتعديل النبرة"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        msg = package.request.message.strip()
        low = msg.lower()

        if "صحح" in low or "تصحيح" in low:
            return AgentOutput(
                agent=self.name,
                reply_text=(
                    "أستطيع تصحيح المسودات قبل إرسالها. أرسل نص المسودة وسأعيد "
                    "صياغتها، ثم أقترح إرسالها عبر أداة الرسائل بعد موافقتك."
                ),
                proposed_actions=[ProposedAction(
                    tool="send_message",
                    args={"to_conversation_id": package.request.conversation_id,
                          "text": msg.replace("صحح", "").strip(" :") or "مسودة مُصحّحة"},
                    summary="إرسال المسودة المصححة",
                    requires_approval=True,
                    approval_reason="إرسال رسالة يتطلب موافقة مرتبطة بالمحتوى",
                )],
            )

        return AgentOutput(
            agent=self.name,
            reply_text=(
                "أستطيع مساعدتك في: صياغة رسائل وبريد، إعادة صياغة نصوص، "
                "تعديل النبرة (رسمية/ودّية)، وتصحيح المسودات قبل الإرسال.\n"
                "جرّب: «اكتب رسالة شكر للفريق» أو «أعد صياغة هذه المسودة بنبرة رسمية»."
            ),
        )
