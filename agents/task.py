"""Task Agent — إنشاء وتحديث المهام وإسنادها."""
from __future__ import annotations

import re

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

KNOWN_USERS = {
    "أليس": "user_alice",
    "بوب": "user_bob",
    "كارول": "user_carol",
}


class TaskAgent(Agent):
    name = "task"
    description = "إنشاء المهام وتحديثها وإسنادها للمسؤولين"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        msg = package.request.message.strip()

        # تحديث حالة مهمة
        if any(k in msg for k in ("أنجز", "أكمل المهمة", "أغلق المهمة", "أعد فتح")):
            status = "done" if "أعد فتح" not in msg else "open"
            action = ProposedAction(
                tool="update_task",
                args={"task_id": "", "status": status},
                summary=f"تحديث حالة مهمة إلى: {status}",
                requires_approval=True,
                approval_reason="تعديل حالة مهمة يتطلب موافقة مرتبطة بالمهمة",
            )
            return AgentOutput(
                agent=self.name,
                reply_text=f"سأحدّث حالة المهمة إلى «{status}» — أذكر معرف المهمة إن كان محدداً.",
                proposed_actions=[action],
            )

        # إنشاء مهمة
        m = re.search(r"مهمة[:：]\s*(.+?)(?:—|–|-|$)", msg)
        title = (m.group(1).strip() if m else msg.replace("أنشئ مهمة", "").strip(" :")) or "مهمة جديدة"

        assignee = ""
        m2 = re.search(r"المسؤول\s*[:：]?\s*(\S+)", msg)
        if m2:
            assignee = KNOWN_USERS.get(m2.group(1).strip(" —–-"), m2.group(1).strip(" —–-"))
        else:
            for name, uid in KNOWN_USERS.items():
                if name in msg:
                    assignee = uid
                    break

        due = ""
        m3 = re.search(r"(?:الموعد|قبل)\s*[:：]?\s*(.+)$", msg)
        if m3:
            due = m3.group(1).strip(" —–-")

        action = ProposedAction(
            tool="create_task",
            args={
                "title": title,
                "description": "مقترحة عبر وكيل المهام",
                "assignee_id": assignee,
                "due_date": due,
            },
            summary=f"إنشاء مهمة: {title}" + (f" — المسؤول: {assignee}" if assignee else ""),
            requires_approval=True,
            approval_reason="إنشاء مهمة وإسنادها يتطلب موافقة مرتبطة بالتفاصيل",
        )
        return AgentOutput(
            agent=self.name,
            reply_text=(
                f"سأنشئ مهمة: «{title}»"
                + (f" وأُسندها إلى {assignee}" if assignee else "")
                + (f" (الموعد: {due})" if due else "")
                + " — بانتظار موافقتك."
            ),
            proposed_actions=[action],
        )
