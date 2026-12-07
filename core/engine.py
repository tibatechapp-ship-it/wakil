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
        appr = self.pending.get(decision.approval_id)
        if appr is None:
            return None
        appr.decision = decision.decision
        self.ledger.append(
            f"approval.{decision.decision}", decision.decided_by,
            {"approval_id": decision.approval_id, "tool": appr.action.tool},
        )
        return appr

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
