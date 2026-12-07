"""المدقق المستقل (IndependentVerifier) — ثقة مبنية على أدلة، لا على «success=true».

يحكم على الأدلة التي ينتجها probe لكل أداة: لقطات، قراءات عكسية من المخزن،
إيصالات، وبصمات هوية المستندات. أي دليل فاشل = رفض النتيجة كاملة.
"""
from __future__ import annotations

from core.models import (
    EvidenceArtifact,
    ProposedAction,
    ToolContract,
    ToolResult,
    VerificationVerdict,
)


class IndependentVerifier:
    def verify(
        self,
        action: ProposedAction,
        result: ToolResult,
        evidence: list[EvidenceArtifact],
        contract: ToolContract,
    ) -> VerificationVerdict:
        checks: list[str] = []
        reasons: list[str] = []

        if result is None or not result.success:
            err = (result.error if result else "") or "نتيجة غير معروفة"
            return VerificationVerdict(
                valid=False,
                checks=checks,
                reasons=[f"فشل التنفيذ: {err}"],
                status="failed",
            )

        if not evidence:
            reasons.append("لا توجد أدلة مستقلة على التنفيذ")

        for art in evidence or []:
            if art.kind == "snapshot":
                row_count = art.payload.get("row_count")
                if row_count is not None:
                    checks.append(f"{art.description} ({row_count} سجل)")
                else:
                    checks.append(art.description)
            elif art.kind == "readback":
                if art.payload.get("found") is True:
                    checks.append(art.description)
                else:
                    reasons.append(art.description)
            elif art.kind == "document_identity":
                if art.payload.get("match") is True:
                    checks.append(f"هوية المستند مطابقة: {art.description}")
                else:
                    reasons.append(f"هوية المستند غير مطابقة: {art.description}")
            elif art.kind == "receipt":
                checks.append(art.description)
            else:
                checks.append(f"دليل ({art.kind}): {art.description}")

        valid = len(reasons) == 0 and len(checks) > 0
        return VerificationVerdict(
            valid=valid,
            checks=checks,
            reasons=reasons,
            status="verified" if valid else "failed",
        )
