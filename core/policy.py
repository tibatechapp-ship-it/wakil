"""بوابة السياسات (Policy Guard) — الطبقة الحتمية الإلزامية.

لا قرار لنموذج هنا: الفحص قواعدي بحت (صلاحية + موافقة + وجود الأداة).
كل تنفيذ يمر عبر هذه الطبقة قبل لمس أي أداة — لا استثناءات.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from core.models import Permission, UserIdentity


@dataclass
class GuardDecision:
    allowed: bool
    requires_approval: bool = False
    reasons: list[str] = field(default_factory=list)


class PolicyGuard:
    """الفحص الحتمي: صلاحية ناقصة → رفض فوري قبل أي تنفيذ."""

    def __init__(self, registry):
        self.registry = registry

    def decide(
        self,
        tool_name: str,
        user: UserIdentity,
        args: Optional[dict] = None,
        package=None,
    ) -> GuardDecision:
        tool = self.registry.get(tool_name)
        if tool is None:
            return GuardDecision(False, False, [f"أداة غير معروفة: {tool_name}"])

        contract = tool.contract
        reasons: list[str] = []

        if contract.permission is not None and not user.has(contract.permission):
            reasons.append(f"صلاحية ناقصة: {contract.permission.value}")
            return GuardDecision(False, False, reasons)

        return GuardDecision(
            allowed=True,
            requires_approval=contract.requires_approval,
            reasons=reasons,
        )
