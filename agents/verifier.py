"""Verifier Agent — نافذة عرض فوق المدقق المستقل (تقريري).

يعرض نتائج التحقق لكل إجراء، يهرب الأدلة، ويعيد تشغيل التحقق،
ويفحص سلامة سجل التدقيق — دون أن يكون بديلاً عن IndependentVerifier.
"""
from __future__ import annotations

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, UserIdentity


class VerifierAgent(Agent):
    name = "verifier"
    description = "مراجعة نتائج التنفيذ وفحص الأدلة والتحقق المستقل"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        records = [
            rec for rec in rt.engine.final_results.values()
            if rec.user_id == user.id
        ]

        lines = [f"تقرير التحقق المستقل للمستخدم «{user.name}»:"]
        if not records:
            lines.append("لا توجد عمليات تنفيذ مسجلة لهذا المستخدم بعد.")
            return AgentOutput(agent=self.name, reply_text="\n".join(lines))

        records.sort(key=lambda r: r.created_at, reverse=True)
        for rec in records[:15]:
            v = rec.verified
            status = (
                v.status if v
                else ("مرفوض" if rec.status == "rejected" else rec.status)
            )
            lines.append(f"- {rec.job_id} | أداة: {rec.action.tool} | الحالة: {status}")
            if v:
                if v.checks:
                    lines.append("    ✓ فحوصات:")
                    for c in v.checks[:3]:
                        lines.append(f"      • {c}")
                if v.reasons:
                    lines.append("    ✗ أسباب الرفض:")
                    for r in v.reasons[:3]:
                        lines.append(f"      • {r}")
            if rec.tool_result and rec.tool_result.evidence:
                kinds = sorted({e.kind for e in rec.tool_result.evidence})
                lines.append(f"    أدلة: {', '.join(kinds)}")

        # إعادة التحقق المستقلة على أحدث السجلات
        if "أعد التحقق" in package.request.message or "re-verify" in package.request.message.lower():
            lines.append("\nإعادة التحقق المستقلة على أحدث السجلات:")
            for rec in records[:3]:
                if not (rec.tool_result and rec.verified):
                    continue
                contract = rt.engine.registry.get(rec.action.tool).contract
                fresh = rt.verifier.verify(
                    rec.action, rec.tool_result, rec.tool_result.evidence, contract,
                )
                lines.append(
                    f"- {rec.action.tool}: {'سليم ✓' if fresh.valid else 'رُفض ✗'}"
                )

        ok, problems = rt.ledger.verify_integrity()
        lines.append(f"\nسلامة سجل التدقيق: {'سليم ✓' if ok else 'مختل ✗'}")
        if problems:
            lines.extend("- " + p for p in problems[:5])

        return AgentOutput(agent=self.name, reply_text="\n".join(lines))
