"""Analytics Agent — تحليلات متقدمة: اتجاهات وتوزيعات ومقارنات."""
from __future__ import annotations

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

METRIC_KEYWORDS = {
    "sum": ("مجموع", "إجمالي", "total", "sum"),
    "avg": ("متوسط", "average", "avg", "mean"),
    "max": ("أعلى", "أقصى", "max", "maximum"),
    "min": ("أقل", "أدنى", "min", "minimum"),
}

GROUP_HEADERS = ("المنطقة", "المدينة", "الفئة", "النوع", "المنتج", "المسؤول", "الحالة", "الشهر")


class AnalyticsAgent(Agent):
    name = "analytics"
    description = "تحليلات متقدمة: اتجاهات وتوزيعات ومقارنات"

    @staticmethod
    def _detect_metric(message: str) -> str:
        low = message.lower()
        for metric, keys in METRIC_KEYWORDS.items():
            if any(k in low for k in keys):
                return metric
        return "sum"

    @staticmethod
    def _detect_group(message: str) -> str | None:
        low = message.lower()
        if not any(k in low for k in ("حسب", "لكل", "توزيع", "تصنيف")):
            return None
        for ar in GROUP_HEADERS:
            if ar in message:
                return ar
        return None

    @staticmethod
    def _wants_trend(message: str) -> bool:
        low = message.lower()
        return any(k in low for k in (
            "اتجاه", "تطور", "مع الوقت", "شهري", "مقارنة شهرية", "trend", "سلسلة زمنية",
        ))

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        if not package.request.attachments:
            return AgentOutput(
                agent=self.name,
                reply_text="أرفق ملف بيانات (CSV) لأجري عليه التحليلات المتقدمة.",
            )

        att = package.request.attachments[0]
        metric = self._detect_metric(package.request.message)
        group = self._detect_group(package.request.message)
        trend = self._wants_trend(package.request.message)

        args = {
            "attachment_id": att.id,
            "metric": metric,
            "group_by": group or "",
            "trend": trend,
        }
        action = ProposedAction(
            tool="analytics_analysis",
            args=args,
            summary=(
                f"تحليلات على «{att.name}» (القياس: {metric})"
                + (f" حسب {group}" if group else "")
                + (" — مع اتجاه زمني" if trend else "")
            ),
            requires_approval=False,
        )
        return AgentOutput(
            agent=self.name,
            reply_text=f"سأجري تحليلات على بيانات «{att.name}» (القياس: {metric}).",
            proposed_actions=[action],
        )
