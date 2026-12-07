"""Policy Agent — نافذة شرح قراءة فقط فوق بوابة السياسات (تقريري).

ليس المطبِّق للسياسات: التطبيق الحتمي يبقى في PolicyGuard كطبقة
مستقلة إلزامية. هذا الوكيل يشرح الصلاحيات وسبب السماح/الرفض.
"""
from __future__ import annotations

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

TOOL_KEYWORDS = {
    "send_message": ["رسالة", "send_message"],
    "create_task": ["مهمة", "create_task"],
    "update_task": ["update_task", "تحديث مهمة"],
    "search_messages": ["search_messages", "البحث في الرسائل"],
    "summarize_conversation": ["تلخيص", "summarize_conversation"],
    "translate_text": ["ترجم", "translate_text"],
    "analyze_document": ["analyze_document", "تحليل مستند"],
    "create_event": ["حدث", "create_event", "تقويم"],
    "search_web": ["search_web", "بحث ويب"],
    "manage_reminder": ["تذكير", "manage_reminder"],
    "research_report": ["research_report", "تقرير بحثي"],
    "document_analysis": ["document_analysis", "تحليل ملفات"],
    "send_email": ["بريد", "send_email", "email"],
}


class PolicyAgent(Agent):
    name = "policy"
    description = "فحص الصلاحيات والسياسات وشرح أسباب السماح أو الرفض"

    def _explain_tool(
        self, tool_name: str, package: ContextPackage,
        user: UserIdentity, rt: AgentRuntime,
    ) -> list[str]:
        tool = rt.engine.registry.get(tool_name)
        if tool is None:
            return [f"أداة غير معروفة: {tool_name}"]

        contract = tool.contract
        perm = contract.permission
        dec = rt.guard.decide(tool_name=tool_name, user=user, args={}, package=package)

        lines = [f"الأداة «{tool_name}»:"]
        lines.append(f"- الوصف: {contract.description}")
        lines.append(f"- الصلاحية المطلوبة: {perm.value if perm else 'لا شيء'}")
        lines.append(
            f"- هل يملكها المستخدم؟ {'نعم' if (perm is None or user.has(perm)) else 'لا'}"
        )
        lines.append(f"- القرار: {'مسموح' if dec.allowed else 'مرفوض'}")
        if dec.requires_approval:
            lines.append("- متطلب: موافقة مرتبطة بالفعل والهدف والمستلم والبيانات")
        for r in dec.reasons:
            lines.append(f"- السبب: {r}")
        return lines

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        msg = package.request.message.lower()

        requested = None
        for tool_name, kws in TOOL_KEYWORDS.items():
            if any(k in msg for k in kws):
                requested = tool_name
                break

        # سؤال استفساري محدد: شرح سبب السماح/الرفض
        if requested and any(k in msg for k in (
            "لماذا", "رُفض", "رفض", "مُنع", "لا أستطيع", "ممنوع",
        )):
            return AgentOutput(
                agent=self.name,
                reply_text="\n".join(self._explain_tool(requested, package, user, rt)),
            )

        # تقرير الصلاحيات الشامل
        lines = [
            f"تقرير السياسات للمستخدم «{user.name}» في المحادثة "
            f"{package.request.conversation_id}:"
        ]
        for name in rt.engine.registry.names():
            contract = rt.engine.registry.get(name).contract
            perm = contract.permission
            has = perm is None or user.has(perm)
            status = "مسموح" if has else "مرفوض"
            appr = " + موافقة" if contract.requires_approval else ""
            lines.append(f"- {name}: {status}{appr}")

        lines.append("\nللاستفسار عن أداة محددة، اسأل مثل: «لماذا لا أستطيع إرسال بريد؟»")
        return AgentOutput(agent=self.name, reply_text="\n".join(lines))
