"""Data Agent — الاستعلام عن البيانات المنظمة وحساب الإحصائيات.

استخراج قواعدي حتمي بمرادفات عربية لأسماء الأعمدة؛ العمود يُعاد
كاسم عربي مطابق لترويسات الملفات مباشرة.
"""
from __future__ import annotations

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

COLUMN_HEADERS = (
    "المنتج", "السلعة", "الاسم", "العنوان", "المهمة", "المسؤول", "الموعد",
    "التاريخ", "الشهر", "اليوم", "المبيعات", "الربح", "الكمية", "الكلفة",
    "المنطقة", "المدينة", "الحالة", "الفئة", "النوع", "title", "sales", "date",
)

METRIC_SYNONYMS = {
    "count": ("عدد", "count", "عدد السجلات"),
    "sum": ("مجموع", "إجمالي", "sum", "total"),
    "avg": ("متوسط", "average", "avg", "mean"),
    "min": ("أقل", "أدنى", "minimum", "min"),
    "max": ("أعلى", "أقصى", "maximum", "max"),
}

GROUP_HEADERS = ("المنطقة", "المدينة", "الفئة", "النوع", "المنتج", "المسؤول", "الحالة", "الشهر")


class DataAgent(Agent):
    name = "data"
    description = "الاستعلام عن البيانات المنظمة وحساب الإحصائيات"

    @staticmethod
    def _detect_metric(message: str) -> str:
        low = message.lower()
        for metric, keys in METRIC_SYNONYMS.items():
            if any(k in low for k in keys):
                return metric
        return "count"

    @staticmethod
    def _detect_column(message: str) -> str | None:
        """يعيد اسم الترويسة العربية كما هي في الملف (مطابقة مباشرة)."""
        for ar in COLUMN_HEADERS:
            if ar in message:
                return ar
        return None

    @staticmethod
    def _detect_group_by(message: str) -> str | None:
        low = message.lower()
        if not any(k in low for k in ("حسب", "لكل", "تصنيف", "تجميع")):
            return None
        for ar in GROUP_HEADERS:
            if ar in message:
                return ar
        return None

    @staticmethod
    def _is_query_request(message: str) -> bool:
        low = message.lower()
        return any(k in low for k in (
            "استخرج", "اعرض", "استعلام", "أعلى", "أقل", "أفضل",
            "فلتر", "فلترة", "رتب", "ترتيب", "top", "تصفية",
        ))

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        msg = package.request.message.strip()
        attachments = package.request.attachments
        if not attachments:
            return AgentOutput(
                agent=self.name,
                reply_text=(
                    "لم أجد ملف بيانات مرفقاً بالطلب. أرفق ملف CSV "
                    "(مثل: بيانات المبيعات) لأقوم بتحليله أو عرض إحصائياته."
                ),
            )

        att = attachments[0]
        column = self._detect_column(msg)
        metric = self._detect_metric(msg)
        group_by = self._detect_group_by(msg)

        if self._is_query_request(msg):
            action = ProposedAction(
                tool="query_data",
                args={
                    "attachment_id": att.id,
                    "column": column or "",
                    "filters": {},
                    "sort_by": column or "",
                    "sort_dir": "desc",
                    "limit": 20,
                },
                summary=f"استعلام على بيانات «{att.name}»" + (f" حسب {column}" if column else ""),
                requires_approval=False,
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأستعلم من بيانات «{att.name}»" + (f" (العمود: {column})" if column else "") + ".",
                proposed_actions=[action],
            )

        action = ProposedAction(
            tool="aggregate_data",
            args={
                "attachment_id": att.id,
                "metric": metric,
                "column": column or "",
                "group_by": group_by or "",
            },
            summary=f"حساب إحصائيات ({metric}) على «{att.name}»" + (f" حسب {group_by}" if group_by else ""),
            requires_approval=False,
        )
        return AgentOutput(
            agent=self.name,
            reply_text=f"سأحسب إحصائيات البيانات من «{att.name}» (القياس: {metric}).",
            proposed_actions=[action],
        )
