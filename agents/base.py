"""الأساس المشترك للوكلاء.

كل وكيل: اسم + وصف + run(package, user, rt) → AgentOutput.
الوكيل يقترح إجراءات فقط — التنفيذ يمر إجبارياً عبر
Policy Guard → Approval → Engine → Independent Verifier → Audit Ledger.
"""
from __future__ import annotations

from core.models import AgentOutput, AgentRuntime, ContextPackage, UserIdentity


class Agent:
    """الفئة الأساسية لكل وكلاء Wakil."""

    name: str = "agent"
    description: str = ""

    def run(
        self,
        package: ContextPackage,
        user: UserIdentity,
        rt: AgentRuntime,
    ) -> AgentOutput:
        raise NotImplementedError
