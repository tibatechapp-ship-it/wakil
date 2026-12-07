"""Research Agent — البحث العميق والتقارير الموثقة.

ينتج تقريراً موحداً من مصدرين مستقلين: قاعدة المعرفة المسموح بها +
المحادثة الداخلية. كل قسم يحمل مصدره ودرجة ثقته وإحالته، والعناصر
منخفضة الثقة تظهر كـ«غير مؤكدة» بدلاً من اختلاق إجابة وسطية.
"""
from __future__ import annotations

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

COMPARE_TRIGGERS = ("قارن", "مقارنة", "قارن بين", "أيهما أدق", "أيهما أفضل")


class ResearchAgent(Agent):
    name = "research"
    description = "البحث العميق وإنتاج تقارير موثقة مع إحالات ودرجات ثقة"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        query = package.request.message.strip()
        mode = "compare" if any(k in query for k in COMPARE_TRIGGERS) else "report"

        action = ProposedAction(
            tool="research_report",
            args={
                "query": query,
                "conversation_id": package.request.conversation_id,
                "mode": mode,
            },
            summary=f"إعداد تقرير بحثي ({mode}) عن: {query[:70]}",
            requires_approval=True,
            approval_reason="تقرير البحث يعتمد على مصادر خارجية ومحتوى محادثة ويتطلب موافقة مرتبطة بالنطاق والهدف",
        )
        return AgentOutput(
            agent=self.name,
            reply_text=(
                f"سأجري بحثاً عميقاً ({mode}) في المصادر المسموح بها "
                "وأجهز تقريراً مع إحالات ودرجات ثقة، ثم أعرضه للمراجعة."
            ),
            proposed_actions=[action],
        )
