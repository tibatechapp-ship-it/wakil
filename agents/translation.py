"""Translation Agent — الترجمة متعددة اللغات.

كشف حتمي للغة المصدر، وتحديد الهدف من نص الطلب أو بالتبادل،
واقتراح translate_text (بلا موافقة — معالجة محلية تحديدية).
"""
from __future__ import annotations

import re

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, ProposedAction, UserIdentity

LANG_NAMES = {
    "الإنجليزية": "en", "الانجليزية": "en", "إنجليزية": "en", "english": "en",
    "العربية": "ar", "العربي": "ar", "arabic": "ar", "عربية": "ar",
    "الفرنسية": "fr", "الفرنسيه": "fr", "french": "fr", "فرنسية": "fr",
    "الإسبانية": "es", "الاسبانية": "es", "spanish": "es",
    "الألمانية": "de", "الالمانية": "de", "german": "de",
    "التركية": "tr", "التركيه": "tr", "turkish": "tr",
    "الإيطالية": "it", "italian": "it",
}

REMOVAL_PATTERNS = ("العبارة التالية", "النص التالي", "العبارة", "النص", "من فضلك")


def detect_language(text: str) -> str:
    """كشف حتمي بسيط للغة."""
    ar = sum(1 for ch in text if "\u0600" <= ch <= "\u06FF")
    if ar > max(1, len(text) * 0.05):
        return "ar"
    if any(ch in text.lower() for ch in "éèêëàâîïôûùçœ"):
        return "fr"
    return "en"


class TranslationAgent(Agent):
    name = "translation"
    description = "الترجمة متعددة اللغات والحفاظ على المعنى والنبرة"

    @staticmethod
    def _source_text(msg: str) -> str:
        """استخراج النص المراد ترجمته بعد إزالة الأوامر والهدف."""
        text = msg
        for pat in REMOVAL_PATTERNS:
            text = re.sub(rf"{pat}\s*[:：]?", "", text, flags=re.IGNORECASE)
        text = re.sub(r"^(?:ترجم|ترجمي|ترجمه|ترجمة|الترجمة)\s*[:：]?\s*", "", text, flags=re.IGNORECASE)
        for name in LANG_NAMES:
            text = re.sub(rf"(?:إلى|إلي)\s*(?:ال)?{name}\s*[:：]?\s*", "", text, flags=re.IGNORECASE)
        return text.strip(" \t-–—:،,؛;؟?\"“”«»'")

    @staticmethod
    def _target_lang(msg: str) -> str | None:
        m = re.search(r"إلى\s*(?:ال)?([^\s،,؛;]+)", msg, flags=re.IGNORECASE)
        if not m:
            return None
        key = m.group(1).strip()
        for name, code in LANG_NAMES.items():
            if key in name or name in key:
                return code
        return None

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        msg = package.request.message.strip()
        src = detect_language(msg)
        tgt = self._target_lang(msg) or ("en" if src == "ar" else "ar")
        text = self._source_text(msg) or msg

        action = ProposedAction(
            tool="translate_text",
            args={"text": text, "source_lang": src, "target_lang": tgt},
            summary=f"ترجمة من {src} إلى {tgt}",
            requires_approval=False,
        )
        return AgentOutput(
            agent=self.name,
            reply_text=(
                f"سأترجم النص من {src} إلى {tgt}، وسأعرض النتيجة "
                "للمراجعة قبل أي إرسال لاحق."
            ),
            proposed_actions=[action],
        )
