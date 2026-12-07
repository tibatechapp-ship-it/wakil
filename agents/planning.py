"""Planning Agent — التخطيط وتقسيم الأهداف إلى مراحل (تقريري)."""
from __future__ import annotations

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, UserIdentity


class PlanningAgent(Agent):
    name = "planning"
    description = "تحويل الأهداف إلى خطط مرحلية قابلة للتنفيذ"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        goal = package.request.message.strip()
        return AgentOutput(
            agent=self.name,
            reply_text=(
                "خطة مقترحة (قابلة للتعديل):\n"
                f"الهدف: {goal[:100]}\n"
                "1. التهيئة — تحديد النطاق والمعايير والتبعيات.\n"
                "2. البناء — تنفيذ على دفعات قابلة للقياس مع مراجعة بعد كل دفعة.\n"
                "3. التحقق — اختبارات شاملة + مراجعة أمنية وخصوصية.\n"
                "4. الإطلاق — نشر تدريجي ومراقبة مؤشرات الأداء.\n"
                "5. التحسين — جمع الملاحظات وتحديث الخطة دورياً.\n"
                "لتحويل أي مرحلة إلى مهام، قل: «أنشئ مهمة: ...»."
            ),
        )
