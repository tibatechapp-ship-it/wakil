"""محرك التنفيذ (ExecutionEngine) — الحارس الوحيد لأي أداة.

لا أداة تُستدعى من خارج هذا المحرك. كل استدعاء يمر:
بوابة سياسات → تنفيذ → أدلة (probe) → تحقق مستقل → سجل تدقيق.
"""
from __future__ import annotations

from core.models import (
    ApprovalDecision,
    ApprovalRequest,
    ExecutionRecord,
    ProposedAction,
    ToolResult,
    UserIdentity,
    new_id,
    utcnow,
)


class ExecutionEngine:
    def __init__(self, registry, guard, verifier, ledger, users: dict[str, UserIdentity]):
        self.registry = registry
        self.guard = guard
        self.verifier = verifier
        self.ledger = ledger
        self.users = users
        self.pending: dict[str, ApprovalRequest] = {}
        self.final_results: dict[str, ExecutionRecord] = {}

    # ---------------------------------------------------------------- الموافقات
    def register_approval(self, action: ProposedAction, user_id: str) -> ApprovalRequest:
        appr = ApprovalRequest(
            approval_id=new_id("appr"),
            action=action,
            user_id=user_id,
            created_at=utcnow(),
        )
        self.pending[appr.approval_id] = appr
        self.ledger.append("approval.requested", user_id, {
            "approval_id": appr.approval_id, "tool": action.tool, "summary": action.summary,
        })
        return appr

    def approve(self, decision: ApprovalDecision) -> ApprovalRequest | None:
        """تسجيل قرار موافقة — حتمي: قرار صحيح + من صاحب الطلب نفسه فقط."""
        appr = self.pending.get(decision.approval_id)
        if appr is None:
            return None
        if decision.decision not in ("approved", "rejected"):
            return None
        if decision.decided_by != appr.user_id:
            # لا أحد يعتمد طلب غيره — الاعتماد مرتبط بصاحب الطلب حصراً
            return None
        appr.decision = decision.decision
        self.ledger.append(
            f"approval.{decision.decision}", decision.decided_by,
            {"approval_id": decision.approval_id, "tool": appr.action.tool},
        )
        return appr

    def execute_approved(self, approval_id: str, actor_id: str) -> ExecutionRecord:
        """تنفيذ إجراء معتمد — يرفض التنفيذ إن كان القرار رفضاً أو من غير صاحب الطلب."""
        appr = self.pending.get(approval_id)
        if appr is None:
            return None
        if appr.decision != "approved":
            self.pending.pop(approval_id, None)
            return self._reject(
                appr.action, actor_id,
                "الإجراء مرفوض أو لم يُعتمد صراحةً — لا تنفيذ", approval_id=approval_id,
            )
        if appr.user_id != actor_id:
            return self._reject(
                appr.action, actor_id,
                "التنفيذ متاح لصاحب الطلب فقط", approval_id=approval_id,
            )
        self.pending.pop(approval_id, None)
        return self.execute(appr.action, actor_id, approval_id=approval_id)

    # ---------------------------------------------------------------- التنفيذ
    def _reject(self, action: ProposedAction, user_id: str, error: str, approval_id=None) -> ExecutionRecord:
        job_id = new_id("job")
        rec = ExecutionRecord(
            job_id=job_id,
            user_id=user_id,
            action=action,
            status="rejected",
            tool_result=ToolResult(success=False, error=error),
            approval_id=approval_id,
        )
        self.final_results[job_id] = rec
        self.ledger.append("execution.done", user_id, {
            "job_id": job_id, "tool": action.tool, "status": "rejected", "reason": error,
        })
        return rec

    def execute(self, action: ProposedAction, actor_id: str, approval_id: str | None = None) -> ExecutionRecord:
        job_id = new_id("job")
        self.ledger.append("execution.started", actor_id, {
            "job_id": job_id, "tool": action.tool,
        })

        tool = self.registry.get(action.tool)
        if tool is None:
            return self._reject(action, actor_id, f"أداة غير معروفة: {action.tool}", approval_id)

        user = self.users.get(actor_id) or UserIdentity(id=actor_id, name=actor_id)
        decision = self.guard.decide(action.tool, user, action.args)
        if not decision.allowed:
            return self._reject(action, actor_id, "; ".join(decision.reasons), approval_id)

        # بوابة الموافقة الحتمية: قراءة من عقد الأداة لا من اقتراح الوكيل —
        # أي أداة requires_approval=True لا تنفَّذ هنا إلا عبر execute_approved.
        if decision.requires_approval and approval_id is None:
            return self._reject(
                action, actor_id,
                "هذا الإجراء يتطلب موافقة مرتبطة قبل التنفيذ (بوابة العقد الحتمية)",
                approval_id,
            )

        try:
            result = tool.execute(action.args, actor_id)
        except Exception as exc:  # noqa: BLE001 - عزل أعطال الأدوات عن المنظومة مقصود
            return self._reject(action, actor_id, f"استثناء في الأداة: {exc}", approval_id)

        evidence = []
        try:
            evidence = tool.probe(action, actor_id, result) or []
        except Exception:  # noqa: BLE001 - فشل جمع الأدلة لا يجب أن يُسقط التنفيذ
            evidence = []
        result.evidence = list(result.evidence or []) + list(evidence)

        verdict = self.verifier.verify(action, result, result.evidence, tool.contract)

        if not result.success:
            status = "failed"
        elif verdict.valid:
            status = "verified"
        else:
            status = "failed"

        rec = ExecutionRecord(
            job_id=job_id,
            user_id=actor_id,
            action=action,
            status=status,
            tool_result=result,
            verified=verdict,
            approval_id=approval_id,
        )
        self.final_results[job_id] = rec
        self.ledger.append("execution.done", actor_id, {
            "job_id": job_id, "tool": action.tool, "status": status,
        })
        self.ledger.append("verification.done", "verifier", {
            "job_id": job_id, "valid": verdict.valid,
            "checks": len(verdict.checks), "reasons": len(verdict.reasons),
        })
        return rec
