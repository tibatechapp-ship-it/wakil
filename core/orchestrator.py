"""المنسق (Orchestrator) — واجهة الدخول الوحيدة للمنظومة.

يستقبل طلباً، يوجهه للوكيل الأنسب، ثم يدير دورة الحياة الكاملة:
سياسات → (موافقة إن لزم) → تنفيذ → تحقق مستقل → سجل تدقيق → ردّ منظم.
"""
from __future__ import annotations

from core.models import (
    AgentRuntime,
    AssistantMode,
    AssistantRequest,
    AssistantResponse,
    ContextPackage,
)


class Orchestrator:
    def __init__(self, agents, engine, router, store=None, memory=None):
        self.agents = agents
        self.engine = engine
        self.router = router
        self.store = store
        self.memory = memory

    def handle(self, request: AssistantRequest) -> AssistantResponse:
        package = ContextPackage(request=request)
        user = self.engine.users.get(request.user_id)
        if user is None:
            return AssistantResponse(reply="مستخدم غير معروف.", agent="system")

        chain = self.router.route(request.message)
        agent = next((self.agents[n] for n in chain if n in self.agents), None)
        if agent is None:
            return AssistantResponse(reply="لا يوجد وكيل متاح لهذا الطلب.", agent="system")

        rt = AgentRuntime(
            engine=self.engine,
            guard=self.engine.guard,
            verifier=self.engine.verifier,
            ledger=self.engine.ledger,
            store=self.store,
            memory=self.memory,
            router=self.router,
        )
        out = agent.run(package, user, rt)

        response = AssistantResponse(
            reply=out.reply_text,
            agent=out.agent,
            proposed_actions=list(out.proposed_actions),
        )

        # وضع التنفيذ: تنفيذ فوري أو طلب موافقة أو رفض حتمي
        if request.mode == AssistantMode.EXECUTE:
            summary_parts: list[str] = []
            for action in out.proposed_actions:
                decision = self.engine.guard.decide(action.tool, user, action.args)
                if not decision.allowed:
                    rec = self.engine.execute(action, user.id)
                    response.executions.append(rec)
                    err = rec.tool_result.error if rec.tool_result else ""
                    summary_parts.append(f"✗ رُفض «{action.tool}»: {err}")
                    continue

                if action.requires_approval or decision.requires_approval:
                    # الموافقة إلزامية إذا طلبها الوكيل أو قررها عقد الأداة الحتمي —
                    # وكيل خاطئ لا يستطيع تجاوز متطلب العقد بإسقاط علمه.
                    appr = self.engine.register_approval(action, user.id)
                    response.pending_approvals.append(appr)
                    summary_parts.append(f"⏳ بانتظار موافقتك: {action.summary}")
                    continue

                rec = self.engine.execute(action, user.id)
                response.executions.append(rec)
                if rec.status == "verified":
                    summary_parts.append(f"✓ تم تنفيذ «{rec.action.tool}» والتحقق منه مستقلاً")
                    tool_def = self.engine.registry.get(rec.action.tool)
                    if tool_def and rec.tool_result and rec.tool_result.success:
                        for key in tool_def.contract.result_display:
                            val = rec.tool_result.data.get(key)
                            if val is not None:
                                summary_parts.append(f"   • {key}: {val}")
                elif rec.status == "rejected":
                    err = rec.tool_result.error if rec.tool_result else ""
                    summary_parts.append(f"✗ رُفض «{rec.action.tool}»: {err}")
                else:
                    summary_parts.append(f"⚠ فشل «{rec.action.tool}» ولم يجتز التحقق المستقل")

            if summary_parts:
                response.reply = (out.reply_text + "\n" if out.reply_text else "") + "\n".join(summary_parts)

        return response

    def execute_approved(self, approval_id: str, actor_id: str):
        """تنفيذ إجراء بعد اعتماده صراحةً — نفس الدورة الكاملة.

        المنطق الحتمي (قرار معتمد + صاحب الطلب فقط) في المحرك نفسه —
        هنا تفويض صرف."""
        return self.engine.execute_approved(approval_id, actor_id)
