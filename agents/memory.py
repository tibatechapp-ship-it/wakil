"""Memory Agent — إدارة الذاكرة الشخصية والتفضيلات.

تشغيلي بأدوات فعلية (save_memory / forget_memory) تمر بالدورة الكاملة.
الاستعلام قراءة فقط من MemoryEngine مع عزل إلزامي بين المستخدمين.
"""
from __future__ import annotations

import re

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

SAVE_PREFIXES = ("احفظ", "احفظي", "تذكر", "تذكري", "حفظ")
DELETE_PREFIXES = ("امسح", "امسحي", "احذف", "احذفي", "حذف")
DELETE_STOPWORDS = {"ذاكرة", "ذاكرتي", "الذاكرة", "تفضيل", "التفضيل", "عن", "بشأن", "من", "في", "ال"}
RECALL_KEYWORDS = (
    "ماذا تتذكر", "ماذا تعرف", "اعرض ذاكرتي", "اعرض الذاكرة",
    "الذاكرة", "ما التفضيلات", "ما هي تفضيلاتي", "معلوماتك عني",
    "ذاكرتي", "عرض الذاكرة",
)
PREFERENCE_INTENT = ("في المستقبل", "دائماً", "تفضيل", "يفضل", "أفضل", "أريد")


class MemoryAgent(Agent):
    name = "memory"
    description = "إدارة الذاكرة الشخصية والتفضيلات واسترجاعها"

    @staticmethod
    def _extract_save_content(msg: str) -> str:
        text = msg.strip()
        low = text.lower()
        for p in SAVE_PREFIXES:
            if low.startswith(p):
                text = text[len(p):].lstrip(" \t:：،,;-")
                break
        low2 = text.lower()
        if low2.startswith("في المستقبل"):
            text = text[len("في المستقبل"):].lstrip(" \t:：،,;-")
        text = re.sub(r"\s*كتفضيل\s*$", "", text, flags=re.IGNORECASE).strip()
        return text

    @staticmethod
    def _is_preference_intent(msg: str) -> bool:
        low = msg.lower()
        return any(k in low for k in PREFERENCE_INTENT)

    @staticmethod
    def _match_tokens(query: str) -> list[str]:
        tokens = [
            t for t in re.findall(r"\w+", query.lower())
            if t not in DELETE_STOPWORDS and not (t.startswith("ال") and t[2:] in DELETE_STOPWORDS)
        ]
        return tokens or [t for t in re.findall(r"\w+", query.lower())]

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        msg = package.request.message.strip()
        low = msg.lower()

        # استعلام: ماذا تتذكر / اعرض الذاكرة
        if any(k in low for k in RECALL_KEYWORDS):
            entries = rt.memory.recall(owner_id=user.id, kinds=["personal", "preference", "task"])
            if not entries:
                return AgentOutput(agent=self.name, reply_text="لا توجد معلومات محفوظة عنك بعد.")
            kind_names = {"personal": "معلومة", "preference": "تفضيل", "task": "مهمة"}
            lines = ["ما تحفظه الذاكرة عنك:"]
            for e in entries:
                lines.append(f"- ({kind_names.get(e.kind, e.kind)}) {e.content}")
            return AgentOutput(agent=self.name, reply_text="\n".join(lines))

        # حذف
        if any(low.startswith(p) for p in DELETE_PREFIXES) or any(k in low for k in ("احذف", "امسح")):
            query = ""
            for p in DELETE_PREFIXES:
                if low.startswith(p):
                    query = msg[len(p):].strip(" \t:：،,;-")
                    break
            if not query:
                m = re.search(r"(?:ذاكرة|تفضيل|ذاكرتي)\s*(?:عن|بشأن)?\s*[:：]?\s*(.+)$", msg, flags=re.IGNORECASE)
                if m:
                    query = m.group(1).strip()
            tokens = self._match_tokens(query)
            candidates = rt.memory.recall(owner_id=user.id, kinds=["personal", "preference"])

            def _hit(content_lower: str) -> bool:
                for t in tokens:
                    if t in content_lower:
                        return True
                    if t.startswith("ال") and len(t) > 2 and t[2:] in content_lower:
                        return True
                return False

            matched = [e for e in candidates if not tokens or _hit(e.content.lower())][:5]
            if not matched:
                return AgentOutput(
                    agent=self.name,
                    reply_text="لا أجد ما يطابق طلب الحذف في ذاكرتك.",
                )
            actions = [
                ProposedAction(
                    tool="forget_memory",
                    args={"memory_id": e.id},
                    summary=f"حذف: {e.content[:40]}",
                    requires_approval=True,
                    approval_reason="حذف ذاكرة نهائي يتطلب موافقة مرتبطة بالعنصر",
                )
                for e in matched
            ]
            lines = [f"سأحذف {len(matched)} عنصراً من الذاكرة:"]
            lines.extend(f"- {e.content[:60]}" for e in matched)
            lines.append("هل تعتمد الحذف؟")
            return AgentOutput(agent=self.name, reply_text="\n".join(lines), proposed_actions=actions)

        # حفظ
        wants_save = (
            any(low.startswith(p) for p in SAVE_PREFIXES)
            or any(k in low for k in ("كتفضيل", "احفظ", "تذكر"))
            or self._is_preference_intent(msg)
        )
        if wants_save:
            content = self._extract_save_content(msg) or msg
            kind = "preference" if self._is_preference_intent(msg) else "personal"
            permanent = kind == "preference"
            action = ProposedAction(
                tool="save_memory",
                args={
                    "content": content,
                    "kind": kind,
                    "scope": "personal",
                    "permanent": permanent,
                },
                summary=f"حفظ في الذاكرة ({kind}): {content[:50]}",
                requires_approval=True,
                approval_reason="الحفظ في الذاكرة الدائمة يتطلب موافقة مرتبطة بالمحتوى",
            )
            return AgentOutput(
                agent=self.name,
                reply_text=(
                    f"سأحفظ: «{content}» كـ {kind} "
                    f"{'دائم' if permanent else 'مؤقت'} — هل تعتمد هذا؟"
                ),
                proposed_actions=[action],
            )

        return AgentOutput(
            agent=self.name,
            reply_text=(
                "يمكنني حفظ تفضيلاتك واسترجاعها وحذفها. "
                "جرّب: «احفظ أنني أفضل التقارير بالعربية» أو «ماذا تتذكر عني؟»."
            ),
        )
