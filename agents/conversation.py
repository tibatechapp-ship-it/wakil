"""Conversation Agent — المحادثة العامة والردود الافتراضية."""
from __future__ import annotations

from agents.base import Agent, AgentRuntime
from agents.catalog import implemented_agents
from core.models import AgentOutput, ContextPackage, UserIdentity


class ConversationAgent(Agent):
    name = "conversation"
    description = "المحادثة العامة والإرشاد إلى الوكلاء الأنسب"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        names = "، ".join(implemented_agents())
        return AgentOutput(
            agent=self.name,
            reply_text=(
                "مرحباً بك في Wakil — إطار الوكلاء المحكومين.\n"
                "أنا وكيل المحادثة، وهذه هي قدرات المنظومة:\n"
                f"- الوكلاء المُنفَّذون: {names}\n"
                "- كل إجراء يمر عبر: سياسات ← موافقة ← تنفيذ ← تحقق مستقل ← سجل تدقيق.\n"
                "جرّب مثلاً: «ابحث عن التضخم في اليمن» أو «ترجم مرحبا بالعالم إلى الإنجليزية»."
            ),
        )
