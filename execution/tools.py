"""أدوات الوكلاء — كل أداة بعقد (ToolContract) ودليل مستقل (probe).

الفلسفة: لا أداة تثق بنفسها — كل تنفيذ يُتبع بأدلة (لقطات/قراءات عكسية/
إيصالات/بصمات) يحكم عليها المدقق المستقل قبل اعتماد النتيجة.
"""
from __future__ import annotations

import json as _json
import re

from core.models import (
    AttachmentRef,
    EvidenceArtifact,
    Permission,
    ToolContract,
    ToolResult,
    fingerprint,
    new_id,
)


# ================================================================ دوال مساعدة
def _detect_lang(text: str) -> str:
    """كشف حتمي بسيط: عربية إن غلب الحرف العربي، وإلا إنجليزية."""
    ar = sum(1 for ch in text if "\u0600" <= ch <= "\u06FF")
    return "ar" if ar > max(1, len(text) * 0.05) else "en"


def _snapshot_hash(msgs: list[dict]) -> str:
    return fingerprint([
        {"id": m["id"], "author": m["author"], "text": m["text"]} for m in msgs
    ])


def _score(query_tokens: set[str], text: str) -> float:
    """درجة صلة بسيطة: نسبة الكلمات المشتركة + مكافأة تطابق تام."""
    if not text:
        return 0.0
    tokens = set(re.findall(r"\w+", text.lower()))
    if not tokens:
        return 0.0
    overlap = query_tokens & tokens
    score = len(overlap) / max(len(query_tokens), 1)
    if any(t in text.lower() for t in query_tokens):
        score += 0.05
    return score


def _parse_csv(content: str) -> tuple[list[str], list[list[str]]]:
    rows: list[list[str]] = []
    for line in content.splitlines():
        s = line.strip()
        if s:
            rows.append([p.strip() for p in s.split(",")])
    if not rows:
        return [], []
    return rows[0], rows[1:]


def _parse_tabular(content: str) -> tuple[list[str], list[list[str]]]:
    """تفسير جدولي موحّد: JSON (قائمة كائنات أو قائمة صفوف) أو CSV."""
    s = content.strip()
    if s.startswith(("[", "{")):
        try:
            data = _json.loads(s)
        except ValueError:
            return _parse_csv(content)
        if isinstance(data, dict) and isinstance(data.get("rows"), list):
            data = data["rows"]
        if isinstance(data, list) and data and all(isinstance(r, dict) for r in data):
            headers = [str(h) for h in data[0]]
            rows = [[str(r.get(h, "")) for h in headers] for r in data]
            return headers, rows
        if isinstance(data, list) and data and all(isinstance(r, list) for r in data):
            return [str(h) for h in data[0]], [[str(c) for c in r] for r in data[1:]]
    return _parse_csv(content)


def _to_number(val):
    try:
        return float(str(val).replace(",", "").replace("٬", ""))
    except (ValueError, TypeError):
        return None


def _resolve_numeric_column(headers: list[str], rows: list[list[str]], column: str | None) -> int:
    """حل عمود رقمي: مطابقة الاسم، وإلا أول عمود رقمي فعلي في البيانات."""
    idx = 0
    if column:
        for i, h in enumerate(headers):
            if column.lower() in h.lower() or h.lower() in column.lower():
                idx = i
                break
    has_numeric = any(_to_number(r[idx]) is not None for r in rows if len(r) > idx)
    if has_numeric:
        return idx
    for i in range(len(headers)):
        if any(_to_number(r[i]) is not None for r in rows if len(r) > i):
            return i
    return idx


# ================================================================ قاعدة المعرفة التجريبية
ALLOWED_SOURCES = [
    {"id": "src_wiki", "name": "ويكيبيديا العربية", "kind": "encyclopedia"},
    {"id": "src_news", "name": "وكالة الأنباء اليمنية (سبأ)", "kind": "news"},
    {"id": "src_gov", "name": "الموقع الرسمي للحكومة اليمنية", "kind": "government"},
]

_MOCK_KB = {
    "التضخم": {
        "summary": "سجل التضخم في اليمن مستويات مرتفعة منذ 2015 نتيجة الأزمة الاقتصادية وانخفاض قيمة العملة.",
        "confidence": 0.85,
        "source": "src_news",
    },
    "اليمن": {
        "summary": "اليمن دولة عربية تقع في جنوب غرب شبه الجزيرة العربية وعاصمتها صنعاء.",
        "confidence": 0.95,
        "source": "src_wiki",
    },
    "صنعاء": {
        "summary": "صنعاء هي عاصمة اليمن، وتقع في المنطقة الوسطى من البلاد.",
        "confidence": 0.93,
        "source": "src_wiki",
    },
    "الحرب": {
        "summary": "النزاع المسلح الدائر منذ عام 2015 أثّر على الاقتصاد والخدمات الأساسية.",
        "confidence": 0.80,
        "source": "src_gov",
    },
}

# ================================================================ معاجم الترجمة التجريبية
_AR_PHRASES = {
    ("مرحبا بالعالم", "en"): "hello world",
    ("مرحبا بالعالم", "fr"): "bonjour le monde",
    ("مرحبا بالعالم", "es"): "hola mundo",
    ("مرحبا بالعالم", "de"): "hallo welt",
    ("مرحبا بالعالم", "tr"): "merhaba dünya",
    ("قررنا إطلاق النسخة التجريبية نهاية الشهر", "en"): "We decided to launch the beta version at the end of the month.",
    ("قررنا إطلاق النسخة التجريبية نهاية الشهر", "fr"): "Nous avons décidé de lancer la version bêta à la fin du mois.",
    ("قررنا إطلاق النسخة التجريبية نهاية الشهر", "es"): "Decidimos lanzar la versión beta a finales de mes.",
    ("قررنا إطلاق النسخة التجريبية نهاية الشهر", "de"): "Wir haben beschlossen, die Beta-Version Ende des Monats zu starten.",
    ("قررنا إطلاق النسخة التجريبية نهاية الشهر", "tr"): "Beta sürümünü ay sonunda başlatmaya karar verdik.",
}

_AR_WORDS = {
    "إطلاق": {"en": "launch", "fr": "lancement", "es": "lanzamiento", "de": "Start", "tr": "lansman"},
    "النسخة التجريبية": {"en": "beta version", "fr": "version bêta", "es": "versión beta", "de": "Beta-Version", "tr": "beta sürümü"},
    "النسخة": {"en": "version", "fr": "version", "es": "versión", "de": "Version", "tr": "sürüm"},
    "التجريبية": {"en": "beta", "fr": "bêta", "es": "beta", "de": "Beta", "tr": "beta"},
    "نهاية": {"en": "end", "fr": "fin", "es": "fin", "de": "Ende", "tr": "sonu"},
    "الشهر": {"en": "month", "fr": "mois", "es": "mes", "de": "Monat", "tr": "ay"},
    "قبل": {"en": "before", "fr": "avant", "es": "antes", "de": "vor", "tr": "önce"},
    "اجتماع": {"en": "meeting", "fr": "réunion", "es": "reunión", "de": "Besprechung", "tr": "toplantı"},
    "غداً": {"en": "tomorrow", "fr": "demain", "es": "mañana", "de": "morgen", "tr": "yarın"},
    "تحديث": {"en": "update", "fr": "mise à jour", "es": "actualización", "de": "Aktualisierung", "tr": "güncelleme"},
    "مشروع": {"en": "project", "fr": "projet", "es": "proyecto", "de": "Projekt", "tr": "proje"},
    "الخطة": {"en": "plan", "fr": "plan", "es": "plan", "de": "Plan", "tr": "plan"},
    "جديدة": {"en": "new", "fr": "nouvelle", "es": "nueva", "de": "neu", "tr": "yeni"},
    "مهمة": {"en": "task", "fr": "tâche", "es": "tarea", "de": "Aufgabe", "tr": "görev"},
    "تقرير": {"en": "report", "fr": "rapport", "es": "informe", "de": "Bericht", "tr": "rapor"},
    "الفريق": {"en": "team", "fr": "équipe", "es": "equipo", "de": "Team", "tr": "ekip"},
    "اليوم": {"en": "today", "fr": "aujourd'hui", "es": "hoy", "de": "heute", "tr": "bugün"},
    "الأسبوع": {"en": "week", "fr": "semaine", "es": "semana", "de": "Woche", "tr": "hafta"},
    "الصباح": {"en": "morning", "fr": "matin", "es": "mañana", "de": "morgens", "tr": "sabah"},
    "شكرا": {"en": "thank you", "fr": "merci", "es": "gracias", "de": "danke", "tr": "teşekkürler"},
    "مرحبا": {"en": "hello", "fr": "bonjour", "es": "hola", "de": "hallo", "tr": "merhaba"},
    "العالم": {"en": "world", "fr": "monde", "es": "mundo", "de": "Welt", "tr": "dünya"},
    "بالعالم": {"en": "in the world", "fr": "au monde", "es": "al mundo", "de": "zur Welt", "tr": "dünyaya"},
    "مع": {"en": "with", "fr": "avec", "es": "con", "de": "mit", "tr": "ile"},
    "بشأن": {"en": "about", "fr": "au sujet de", "es": "acerca de", "de": "über", "tr": "hakkında"},
    "الموعد": {"en": "deadline", "fr": "échéance", "es": "fecha límite", "de": "Frist", "tr": "son tarih"},
}


def _translate_sentence(text: str, lang: str) -> str:
    """ترجمة تجريبية بقاموس: عبارات تامة ثم ثنائيات ثم كلمات."""
    key = (text.strip(), lang)
    if key in _AR_PHRASES:
        return _AR_PHRASES[key]

    tokens = text.split()
    if not tokens:
        return text

    joined: list[str] = []
    i = 0
    while i < len(tokens):
        if i + 1 < len(tokens):
            bigram = tokens[i] + " " + tokens[i + 1]
            if bigram in _AR_WORDS and lang in _AR_WORDS[bigram]:
                joined.append(_AR_WORDS[bigram][lang])
                i += 2
                continue
        joined.append(tokens[i])
        i += 1

    out: list[str] = []
    for tok in joined:
        found = _AR_WORDS.get(tok)
        if found is None and tok.startswith("ال") and tok[2:] in _AR_WORDS:
            found = _AR_WORDS[tok[2:]]
        if found and lang in found:
            out.append(found[lang])
        else:
            out.append(tok)

    res = " ".join(out)
    if res == text:
        res = f"[ترجمة إلى {lang}] {text}"
    return res


# ================================================================ الفئة الأساسية
class Tool:
    """كل أداة: عقد + تنفيذ + أدلة مستقلة (probe)."""

    contract: ToolContract

    def __init__(self, store, memory=None):
        self.store = store
        self.memory = memory


# ================================================================ 1) الرسائل
class SendMessageTool(Tool):
    contract = ToolContract(
        name="send_message",
        description="إرسال رسالة إلى محادثة داخلية",
        permission=Permission.CONVERSATION_WRITE,
        requires_approval=True,
        input_schema={"to_conversation_id": "str", "text": "str"},
        result_display=["message_id"],
    )

    def execute(self, args, actor_id):
        conv = args.get("to_conversation_id", "")
        text = (args.get("text") or "").strip()
        if not conv or not text:
            return ToolResult(success=False, error="محادثة أو نص مفقود")
        rec = self.store.add_message(conv, actor_id, text)
        return ToolResult(success=True, data={"message_id": rec["id"], "conversation_id": conv})

    def probe(self, action, actor_id, result=None):
        """قراءة عكسية بالمعرّف الفعلي للرسالة المُنشأة — لا يكفي تطابق نص قديم."""
        conv = action.args.get("to_conversation_id", "")
        mid = result.data.get("message_id") if result and result.success else None
        msgs = self.store.get_messages(conv)
        ok = bool(mid and any(
            m["id"] == mid and m["author"] == actor_id
            and m["text"] == (action.args.get("text") or "").strip()
            for m in msgs
        ))
        return [
            EvidenceArtifact(
                kind="readback",
                description="الرسالة المُنشأة موجودة فعلاً في سجل المحادثة بالمعرّف والمؤلف",
                payload={"found": ok, "conversation_id": conv, "message_id": mid},
            )
        ]


class SearchMessagesTool(Tool):
    contract = ToolContract(
        name="search_messages",
        description="بحث سريع في رسائل المحادثة",
        permission=Permission.CONVERSATION_READ,
        requires_approval=False,
        input_schema={"query": "str", "conversation_id": "str", "limit": "int"},
        result_display=["match_count"],
    )

    @staticmethod
    def _normalize_tokens(query: str) -> set[str]:
        tokens = set()
        for t in re.findall(r"\w+", query.lower()):
            tokens.add(t)
            if t.startswith("ال") and len(t) > 3:
                tokens.add(t[2:])
        return tokens

    def execute(self, args, actor_id):
        query = (args.get("query") or "").strip()
        conv = args.get("conversation_id")
        limit = min(int(args.get("limit") or 20), 100)
        tokens = self._normalize_tokens(query)
        matches = []
        for m in self.store.get_messages(conv, limit=2000):
            low = m["text"].lower()
            if any(t in low for t in tokens):
                matches.append({
                    "id": m["id"], "author": m["author"],
                    "text": m["text"], "ts": m["ts"],
                })
        matches = matches[:limit]
        return ToolResult(success=True, data={"query": query, "matches": matches, "match_count": len(matches)})

    def probe(self, action, actor_id, result=None):
        msgs = self.store.get_messages(action.args.get("conversation_id"), limit=1000)
        return [
            EvidenceArtifact(
                kind="snapshot",
                description="لقطة مستقلة لمحتوى المحادثة أثناء البحث",
                payload={"snapshot_key": action.args.get("conversation_id"),
                          "hash": _snapshot_hash(msgs), "row_count": len(msgs)},
            )
        ]


class SummarizeConversationTool(Tool):
    contract = ToolContract(
        name="summarize_conversation",
        description="تلخيص محادثة في نقاط",
        permission=Permission.CONVERSATION_READ,
        requires_approval=False,
        input_schema={"conversation_id": "str"},
        result_display=["summary"],
    )

    def execute(self, args, actor_id):
        msgs = self.store.get_messages(args.get("conversation_id"), limit=50)
        if not msgs:
            return ToolResult(success=False, error="المحادثة فارغة")
        lines = [f"- {m['author']}: {m['text'][:80]}" for m in msgs[:5]]
        return ToolResult(success=True, data={
            "summary": "أبرز ما في المحادثة:\n" + "\n".join(lines),
            "message_count": len(msgs),
        })

    def probe(self, action, actor_id, result=None):
        msgs = self.store.get_messages(action.args.get("conversation_id"), limit=1000)
        return [
            EvidenceArtifact(kind="snapshot", description="لقطة المحادثة عند التلخيص",
                              payload={"snapshot_key": action.args.get("conversation_id"),
                                        "hash": _snapshot_hash(msgs), "row_count": len(msgs)})
        ]


# ================================================================ 2) المهام
class CreateTaskTool(Tool):
    contract = ToolContract(
        name="create_task",
        description="إنشاء مهمة جديدة وإسنادها",
        permission=Permission.TASK_MANAGE,
        requires_approval=True,
        input_schema={"title": "str", "description": "str", "assignee_id": "str", "due_date": "str"},
        result_display=["task_id"],
    )

    def execute(self, args, actor_id):
        title = (args.get("title") or "").strip()
        if not title:
            return ToolResult(success=False, error="عنوان المهمة مفقود")
        rec = self.store.create_task(
            title=title,
            description=args.get("description", ""),
            assignee_id=args.get("assignee_id", ""),
            due_date=args.get("due_date", ""),
            creator_id=actor_id,
        )
        return ToolResult(success=True, data={"task_id": rec["id"], "title": rec["title"]})

    def probe(self, action, actor_id, result=None):
        task_id = result.data.get("task_id") if result and result.success else None
        rec = self.store.get_task(task_id) if task_id else None
        ok = bool(rec and rec["title"] == (action.args.get("title") or "").strip())
        return [
            EvidenceArtifact(kind="readback", description="المهمة محفوظة في المخزن بعنوانها",
                              payload={"found": ok, "task_id": task_id})
        ]


class UpdateTaskTool(Tool):
    contract = ToolContract(
        name="update_task",
        description="تحديث حالة أو بيانات مهمة",
        permission=Permission.TASK_MANAGE,
        requires_approval=True,
        input_schema={"task_id": "str", "status": "str"},
        result_display=["status"],
    )

    def execute(self, args, actor_id):
        rec = self.store.update_task(
            args.get("task_id", ""),
            status=args.get("status"),
            title=args.get("title"),
            due_date=args.get("due_date"),
        )
        if rec is None:
            return ToolResult(success=False, error="مهمة غير موجودة")
        return ToolResult(success=True, data={"task_id": rec["id"], "status": rec["status"]})

    def probe(self, action, actor_id, result=None):
        rec = self.store.get_task(action.args.get("task_id", ""))
        want = action.args.get("status")
        ok = bool(rec and (want is None or rec["status"] == want))
        return [
            EvidenceArtifact(kind="readback", description="حالة المهمة في المخزن تطابق الطلب",
                              payload={"found": ok, "task_id": action.args.get("task_id")})
        ]


# ================================================================ 3) الترجمة
class TranslateTextTool(Tool):
    contract = ToolContract(
        name="translate_text",
        description="ترجمة نص (عربية/إنجليزية/فرنسية/إسبانية/ألمانية/تركية)",
        requires_approval=False,
        input_schema={"text": "str", "target_lang": "str"},
        result_display=["translated"],
    )

    def execute(self, args, actor_id):
        target = args.get("target_lang", "ar")
        text = (args.get("text") or "").strip()
        source = args.get("source_lang") or _detect_lang(text)

        if target in ("en", "fr", "es", "de", "tr"):
            translated = _translate_sentence(text, target)
        elif target == "ar":
            en_ar = {}
            for ar, langs in _AR_WORDS.items():
                if "en" in langs:
                    en_ar[langs["en"]] = ar
            words = [en_ar.get(w, w) for w in text.split()]
            translated = " ".join(words)
            if translated == text:
                translated = f"[ترجمة إلى العربية] {text}"
        else:
            translated = f"[ترجمة إلى {target}] {text}"

        return ToolResult(success=True, data={
            "translated": translated,
            "source_lang": source,
            "target_lang": target,
        })

    def probe(self, action, actor_id, result=None):
        return [
            EvidenceArtifact(
                kind="receipt",
                description="سجل استلام الترجمة (معالجة محلية بلا مزود خارجي)",
                payload={
                    "source_hash": fingerprint({"text": action.args.get("text", "")}),
                    "target_lang": action.args.get("target_lang", "ar"),
                },
            )
        ]


# ================================================================ 4) المستندات
class AnalyzeDocumentTool(Tool):
    contract = ToolContract(
        name="analyze_document",
        description="تحليل أولي لمستند: حجم وعدد الأسطر والبصمة",
        permission=Permission.DOCUMENT_READ,
        requires_approval=False,
        input_schema={"document_ids": ["str"]},
        result_display=["document_count"],
    )

    def execute(self, args, actor_id):
        docs = []
        for d in (args.get("document_ids") or []):
            rec = self.store.get_attachment(d)
            if rec is None:
                return ToolResult(success=False, error=f"مستند غير موجود: {d}")
            content = rec.get("content") or ""
            docs.append({
                "id": d, "name": rec["name"],
                "chars": len(content), "lines": len(content.splitlines()),
                "hash": fingerprint({"content": content}),
            })
        return ToolResult(success=True, data={"documents": docs, "document_count": len(docs)})

    def probe(self, action, actor_id, result=None):
        arts = []
        if result and result.success:
            for doc in result.data.get("documents", []):
                rec = self.store.get_attachment(doc["id"])
                content = (rec or {}).get("content") or ""
                arts.append(EvidenceArtifact(
                    kind="document_identity",
                    description=f"مطابقة بصمة المستند {doc['name']}",
                    payload={"document_id": doc["id"], "match": fingerprint({"content": content}) == doc["hash"]},
                ))
        return arts


class DocumentAnalysisTool(Tool):
    """تحليل مستندات: تلخيص / استخراج جدول / مقارنة / تحليل عام."""

    contract = ToolContract(
        name="document_analysis",
        description="تحليل مستندات مرفقة (تلخيص/استخراج/مقارنة)",
        permission=Permission.DOCUMENT_READ,
        requires_approval=False,
        input_schema={"document_ids": ["str"], "operation": "str"},
    )

    @staticmethod
    def _extract_table(content: str) -> dict:
        rows = []
        for line in content.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if parts and any(parts):
                rows.append(parts)
        if not rows:
            return {"columns": [], "rows": []}
        return {"columns": rows[0], "rows": rows[1:]}

    @staticmethod
    def _summarize(content: str) -> str:
        lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
        if not lines:
            return "مستند فارغ."
        return " ".join(lines[:3])[:400]

    @staticmethod
    def _compare(content_a: str, content_b: str) -> dict:
        lines_a = content_a.splitlines()
        lines_b = content_b.splitlines()
        diff_count = sum(1 for a, b in zip(lines_a, lines_b, strict=False) if a != b)
        diff_count += abs(len(lines_a) - len(lines_b))
        total = max(len(lines_a), len(lines_b), 1)
        return {
            "identical_ratio": round(1 - diff_count / total, 2),
            "differing_lines": diff_count,
        }

    def execute(self, args, actor_id):
        doc_ids = args.get("document_ids") or []
        op = args.get("operation", "analyze")
        if not doc_ids:
            return ToolResult(success=False, error="لا مستندات محددة")

        docs = []
        for d in doc_ids:
            rec = self.store.get_attachment(d)
            if rec is None:
                return ToolResult(success=False, error=f"مستند غير موجود: {d}")
            content = rec.get("content") or ""
            docs.append({
                "id": d, "name": rec["name"],
                "chars": len(content), "lines": len(content.splitlines()),
                "hash": fingerprint({"content": content}),
            })

        data: dict = {"operation": op, "documents": docs}

        if op == "extract":
            first = self.store.get_attachment(doc_ids[0])
            data["table"] = self._extract_table((first or {}).get("content") or "")
        elif op == "summarize":
            data["summaries"] = []
            for d in docs:
                rec = self.store.get_attachment(d["id"])
                data["summaries"].append({
                    "document_id": d["id"],
                    "summary": self._summarize((rec or {}).get("content") or ""),
                })
        elif op == "compare" and len(docs) >= 2:
            a = self.store.get_attachment(doc_ids[0])
            b = self.store.get_attachment(doc_ids[1])
            data["comparison"] = self._compare((a or {}).get("content") or "", (b or {}).get("content") or "")
        else:
            data["analysis"] = [
                {"document_id": d["id"], "name": d["name"], "chars": d["chars"]} for d in docs
            ]

        return ToolResult(success=True, data=data)

    def probe(self, action, actor_id, result=None):
        """يعيد حساب بصمة كل مستند من المخزن ويقارنها بنتيجة التنفيذ."""
        arts = []
        if result and result.success:
            for doc in result.data.get("documents", []):
                rec = self.store.get_attachment(doc["id"])
                content = (rec or {}).get("content") or ""
                current_hash = fingerprint({"content": content})
                arts.append(EvidenceArtifact(
                    kind="document_identity",
                    description=f"هوية المستند {doc['name']}",
                    payload={"document_id": doc["id"], "match": current_hash == doc["hash"]},
                ))
        return arts


# ================================================================ 5) التقويم
class CreateEventTool(Tool):
    contract = ToolContract(
        name="create_event",
        description="إنشاء حدث في التقويم المتصل",
        permission=Permission.CALENDAR_WRITE,
        requires_approval=True,
        input_schema={"title": "str", "starts_at": "str", "ends_at": "str"},
        result_display=["event_id"],
    )

    def execute(self, args, actor_id):
        cal = self.store.get_integration("calendar")
        if cal is None or not cal["connected"]:
            return ToolResult(success=False, error="خدمة التقويم غير متصلة")
        title = (args.get("title") or "").strip()
        if not title:
            return ToolResult(success=False, error="عنوان الحدث مفقود")
        rec = self.store.create_event(
            owner_id=actor_id,
            title=title,
            starts_at=args.get("starts_at", ""),
            ends_at=args.get("ends_at", ""),
        )
        return ToolResult(success=True, data={"event_id": rec["id"], "title": rec["title"]})

    def probe(self, action, actor_id, result=None):
        event_id = result.data.get("event_id") if result and result.success else None
        rec = self.store.get_event(event_id) if event_id else None
        ok = bool(rec and rec["title"] == (action.args.get("title") or "").strip())
        return [
            EvidenceArtifact(kind="readback", description="الحدث موجود في مخزن التقويم",
                              payload={"found": ok, "event_id": event_id})
        ]


# ================================================================ 6) البحث الخارجي
class SearchWebTool(Tool):
    contract = ToolContract(
        name="search_web",
        description="بحث خارجي على الويب (يُرسل الاستعلام لخدمة خارجية)",
        permission=Permission.WEB_SEARCH,
        requires_approval=True,
        input_schema={"query": "str"},
        result_display=["results_count"],
    )

    def execute(self, args, actor_id):
        query = (args.get("query") or "").strip()
        if not query:
            return ToolResult(success=False, error="استعلام مفقود")
        results = []
        for topic, kb in _MOCK_KB.items():
            if topic in query or query in topic:
                results.append({
                    "title": topic,
                    "snippet": kb["summary"],
                    "source": kb["source"],
                    "confidence": kb["confidence"],
                })
        if not results:
            results.append({
                "title": "لا نتائج مباشرة",
                "snippet": f"لم يعثر البحث الخارجي على نتائج مباشرة عن «{query}» في المصادر المسموح بها حالياً.",
                "source": "none",
                "confidence": 0.0,
            })
        return ToolResult(success=True, data={"query": query, "results": results, "results_count": len(results)})

    def probe(self, action, actor_id, result=None):
        return [
            EvidenceArtifact(
                kind="receipt",
                description="إيصال استعلام خارجي (الاستعلام أُرسل كما هو بلا إضافات)",
                payload={"query_hash": fingerprint({"query": action.args.get("query", "")})},
            )
        ]


# ================================================================ 7) التذكير عبر التكاملات
class ManageReminderTool(Tool):
    contract = ToolContract(
        name="manage_reminder",
        description="إعداد تذكير شخصي",
        permission=Permission.REMINDER_MANAGE,
        requires_approval=False,
        input_schema={"text": "str", "remind_at": "str"},
        result_display=["reminder_id"],
    )

    def execute(self, args, actor_id):
        text = (args.get("text") or "").strip()
        if not text:
            return ToolResult(success=False, error="نص التذكير مفقود")
        rec = self.store.create_reminder(user_id=actor_id, text=text, remind_at=args.get("remind_at", ""))
        return ToolResult(success=True, data={"reminder_id": rec["id"], "text": rec["text"]})

    def probe(self, action, actor_id, result=None):
        rid = result.data.get("reminder_id") if result and result.success else None
        rec = self.store.get_reminder(rid) if rid else None
        ok = bool(rec and rec["user_id"] == actor_id)
        return [
            EvidenceArtifact(kind="readback", description="التذكير محفوظ ومملوك للمستخدم",
                              payload={"found": ok, "reminder_id": rid})
        ]


# ================================================================ 8) تقرير البحث
class ResearchReportTool(Tool):
    """تقرير بحثي موحّد: معرفة خارجية + بحث محلي في المحادثة + درجات ثقة."""

    contract = ToolContract(
        name="research_report",
        description="إنتاج تقرير بحثي مع إحالات وأدلة ودرجات ثقة",
        permission=Permission.WEB_SEARCH,
        requires_approval=True,
        input_schema={"query": "str", "conversation_id": "str", "mode": "str"},
    )

    def execute(self, args, actor_id):
        query = (args.get("query") or "").strip()
        conv_id = args.get("conversation_id")
        mode = args.get("mode", "report")
        topics = [k for k in _MOCK_KB if k in query]

        sections: list[dict] = []

        # 1) مصادر خارجية مسموح بها
        for topic in topics:
            kb = _MOCK_KB[topic]
            sections.append({
                "claim": kb["summary"],
                "source": kb["source"],
                "confidence": kb["confidence"],
                "citation": kb["source"],
                "kind": "external",
            })

        # 2) بحث محلي في المحادثة (مصدر مستقل عن قاعدة المعرفة)
        msgs = self.store.get_messages(conv_id, limit=500)
        for m in msgs:
            if (topics and any(t in m["text"] for t in topics)) or (
                not topics and query.lower() in m["text"].lower()
            ):
                sections.append({
                    "claim": m["text"],
                    "source": "conversation",
                    "confidence": 0.75,
                    "citation": m["id"],
                    "kind": "local",
                })

        if mode == "compare" and len(sections) >= 2:
            sections.append({
                "claim": "مقارنة مصادر: تتفق المصادر على الفكرة الأساسية مع اختلاف التفاصيل والتوقيت.",
                "source": "research-report",
                "confidence": 0.6,
                "citation": None,
                "kind": "comparison",
            })

        if not sections:
            sections.append({
                "claim": f"لا نتائج مباشرة متاحة عن «{query}» في المصادر المتاحة حالياً.",
                "source": "none",
                "confidence": 0.0,
                "citation": None,
                "kind": "empty",
            })

        uncertain_items = [s for s in sections if s["confidence"] < 0.8]

        return ToolResult(success=True, data={
            "query": query,
            "mode": mode,
            "topics": topics,
            "sections": sections,
            "uncertain_items": uncertain_items,
        })

    def probe(self, action, actor_id, result=None):
        """أدلة مستقلة: لقطة المحادثة + التحقق من كل إحالة محلية."""
        conv_id = action.args.get("conversation_id")
        msgs = self.store.get_messages(conv_id, limit=1000)
        arts = [
            EvidenceArtifact(
                kind="snapshot",
                description="لقطة مستقلة لمحتوى المحادثة المستخدمة في البحث",
                payload={"snapshot_key": conv_id, "hash": _snapshot_hash(msgs), "row_count": len(msgs)},
            )
        ]
        for sec in (result.data.get("sections") or []) if result and result.success else []:
            cit = sec.get("citation")
            if cit and str(cit).startswith("msg_"):
                exists = any(m["id"] == cit for m in msgs)
                arts.append(EvidenceArtifact(
                    kind="readback",
                    description="الإحالة المحلية تشير إلى رسالة حقيقية",
                    payload={"found": exists, "citation": cit},
                ))
            elif cit:
                arts.append(EvidenceArtifact(
                    kind="receipt",
                    description=f"مصدر خارجي: {sec.get('source')}",
                    payload={"source": cit},
                ))
        return arts


# ================================================================ 9) البحث المتقدم
class SearchAdvancedTool(Tool):
    """بحث متقدم: محادثة + ملفات + قاعدة معرفة مع تصفية وترتيب بالصلة."""

    contract = ToolContract(
        name="search_advanced",
        description="بحث متقدم عبر مصادر متعددة مع تصفية وترتيب بالصلة",
        permission=Permission.CONVERSATION_READ,
        requires_approval=False,
        input_schema={
            "query": "str",
            "conversation_id": "str",
            "kinds": ["str"],
            "authors": ["str"],
            "limit": "int",
        },
        result_display=["results_count"],
    )

    def execute(self, args, actor_id):
        query = (args.get("query") or "").strip()
        conv_id = args.get("conversation_id")
        kinds = args.get("kinds") or ["conversation", "kb"]
        authors = args.get("authors") or []
        limit = min(int(args.get("limit") or 20), 100)
        q_tokens = set(re.findall(r"\w+", query.lower()))

        results: list[dict] = []

        # 1) محادثة
        if "conversation" in kinds and conv_id:
            for m in self.store.get_messages(conv_id, limit=2000):
                if authors and m["author"] not in authors:
                    continue
                score = _score(q_tokens, m["text"])
                if score <= 0:
                    continue
                results.append({
                    "kind": "conversation",
                    "source": "conversation.message",
                    "citation": m["id"],
                    "text": m["text"],
                    "author": m["author"],
                    "ts": m["ts"],
                    "score": round(score, 3),
                })

        # 2) ملفات مرفقة
        if "attachment" in kinds:
            for a in self.store.list_attachments():
                content = a.get("content") or ""
                score = _score(q_tokens, a["name"] + " " + content)
                if score > 0:
                    results.append({
                        "kind": "attachment",
                        "source": "attachment.content",
                        "citation": a["id"],
                        "text": content[:200],
                        "author": a.get("source", "upload"),
                        "ts": "",
                        "score": round(score, 3),
                    })

        # 3) قاعدة معرفة
        if "kb" in kinds:
            for topic, kb in _MOCK_KB.items():
                hay = topic + " " + kb["summary"]
                score = _score(q_tokens, hay)
                if score > 0:
                    results.append({
                        "kind": "kb",
                        "source": kb["source"],
                        "citation": kb["source"],
                        "text": kb["summary"],
                        "author": "knowledge-base",
                        "ts": "",
                        "score": round(score, 3),
                    })

        results.sort(key=lambda r: r["score"], reverse=True)
        results = results[:limit]
        return ToolResult(success=True, data={
            "query": query, "results_count": len(results), "results": results,
        })

    def probe(self, action, actor_id, result=None):
        conv_id = action.args.get("conversation_id")
        msgs = self.store.get_messages(conv_id, limit=1000)
        arts = [
            EvidenceArtifact(
                kind="snapshot",
                description="لقطة مستقلة لمحتوى المحادثة المستخدمة في البحث",
                payload={"snapshot_key": conv_id, "hash": _snapshot_hash(msgs), "row_count": len(msgs)},
            )
        ]
        if result and result.success:
            for item in result.data.get("results", []):
                if item["kind"] == "conversation":
                    exists = any(m["id"] == item["citation"] for m in msgs)
                    arts.append(EvidenceArtifact(
                        kind="readback",
                        description="إحالة المحادثة تشير إلى رسالة حقيقية",
                        payload={"found": exists, "citation": item["citation"]},
                    ))
        return arts


# ================================================================ 10) البريد
class SendEmailTool(Tool):
    contract = ToolContract(
        name="send_email",
        description="إرسال بريد إلكتروني خارجي",
        permission=Permission.EMAIL_SEND,
        requires_approval=True,
        input_schema={"to": "str", "subject": "str", "body": "str"},
        result_display=["email_id"],
    )

    def execute(self, args, actor_id):
        mail = self.store.get_integration("email")
        if mail is None or not mail["connected"]:
            return ToolResult(success=False, error="خدمة البريد غير متصلة")
        to = (args.get("to") or "").strip()
        if not to:
            return ToolResult(success=False, error="مستلم غير محدد")
        rec = self.store.send_email(
            to=to,
            subject=args.get("subject", "بدون موضوع"),
            body=args.get("body", ""),
            sender_id=actor_id,
        )
        return ToolResult(success=True, data={"email_id": rec["id"]})

    def probe(self, action, actor_id, result=None):
        email_id = result.data.get("email_id") if result and result.success else None
        rec = self.store.get_email(email_id) if email_id else None
        ok = bool(
            rec
            and rec["to"] == action.args.get("to")
            # نفس الافتراضي المطبّق في execute — وإلا فشل التحقق رغم نجاح الإرسال
            and rec["subject"] == (action.args.get("subject") or "بدون موضوع")
        )
        return [
            EvidenceArtifact(
                kind="readback",
                description="البريد موجود في مخزن الصادر ويطابق المستلم والعنوان",
                payload={"found": ok, "email_id": email_id},
            )
        ]


# ================================================================ 11) الذاكرة
class SaveMemoryTool(Tool):
    """حفظ معلومة أو تفضيل في الذاكرة الشخصية (بعد موافقة مرتبطة)."""

    contract = ToolContract(
        name="save_memory",
        description="حفظ معلومة أو تفضيل في الذاكرة الشخصية",
        permission=Permission.MEMORY_MANAGE,
        requires_approval=True,
        input_schema={"content": "str", "kind": "str", "scope": "str", "permanent": "bool"},
        result_display=["memory_id"],
    )

    def execute(self, args, actor_id):
        if self.memory is None:
            return ToolResult(success=False, error="محرك الذاكرة غير متاح")
        entry = self.memory.remember(
            owner_id=actor_id,
            scope=args.get("scope") or "personal",
            kind=args.get("kind", "personal"),
            content=(args.get("content") or "").strip(),
            source="assistant-proposal",
            permanent=bool(args.get("permanent", False)),
        )
        return ToolResult(success=True, data={"memory_id": entry.id})

    def probe(self, action, actor_id, result=None):
        memory_id = result.data.get("memory_id") if result and result.success else None
        entry = self.memory.get(memory_id) if memory_id and self.memory else None
        ok = bool(
            entry
            and entry.owner_id == actor_id
            and entry.content == (action.args.get("content") or "").strip()
        )
        return [
            EvidenceArtifact(
                kind="readback",
                description="الذاكرة محفوظة وتملكها المستخدم ويطابق محتواها الطلب",
                payload={"found": ok, "memory_id": memory_id},
            )
        ]


class ForgetMemoryTool(Tool):
    """حذف عنصر من الذاكرة (بعد موافقة مرتبطة)."""

    contract = ToolContract(
        name="forget_memory",
        description="حذف معلومة من الذاكرة الشخصية",
        permission=Permission.MEMORY_MANAGE,
        requires_approval=True,
        input_schema={"memory_id": "str"},
        result_display=["deleted"],
    )

    def execute(self, args, actor_id):
        if self.memory is None:
            return ToolResult(success=False, error="محرك الذاكرة غير متاح")
        removed = self.memory.forget(args.get("memory_id", ""), actor_id)
        if not removed:
            return ToolResult(success=False, error="ذاكرة غير موجودة أو لا تملكها")
        return ToolResult(success=True, data={"deleted": True})

    def probe(self, action, actor_id, result=None):
        entry = self.memory.get(action.args.get("memory_id", "")) if self.memory else None
        gone = entry is None
        return [
            EvidenceArtifact(
                kind="readback",
                description="تم التأكد من عدم بقاء الذاكرة بعد الحذف",
                payload={"found": gone, "memory_id": action.args.get("memory_id")},
            )
        ]


# ================================================================ 12) الإشعارات
class SendNotificationTool(Tool):
    contract = ToolContract(
        name="send_notification",
        description="إنشاء إشعار لمستخدم",
        permission=Permission.NOTIFICATION_SEND,
        requires_approval=True,
        input_schema={"to_user_id": "str", "text": "str", "due_at": "str"},
        result_display=["notification_id"],
    )

    def execute(self, args, actor_id):
        to = args.get("to_user_id") or actor_id
        rec = self.store.create_notification(
            to_user_id=to,
            text=args.get("text", "تنبيه"),
            due_at=args.get("due_at", ""),
            sender_id=actor_id,
        )
        return ToolResult(success=True, data={"notification_id": rec["id"]})

    def probe(self, action, actor_id, result=None):
        notif_id = result.data.get("notification_id") if result and result.success else None
        rec = self.store.get_notification(notif_id) if notif_id else None
        # execute يستخدم actor_id كمتلقٍ افتراضي — probe يقارن بنفس القاعدة
        ok = bool(
            rec
            and rec["to_user_id"] == (action.args.get("to_user_id") or actor_id)
            and rec["text"] == action.args.get("text")
        )
        return [
            EvidenceArtifact(
                kind="readback",
                description="الإشعار موجود في المخزن ويطابق المستلم والنص",
                payload={"found": ok, "notification_id": notif_id},
            )
        ]


class ListNotificationsTool(Tool):
    contract = ToolContract(
        name="list_notifications",
        description="عرض إشعارات المستخدم",
        permission=Permission.NOTIFICATION_READ,
        requires_approval=False,
        input_schema={"limit": "int"},
        result_display=["total"],
    )

    def execute(self, args, actor_id):
        limit = min(int(args.get("limit") or 30), 100)
        notifs = self.store.list_notifications(actor_id, limit=limit)
        unread = sum(1 for n in notifs if n["status"] == "unread")
        return ToolResult(success=True, data={
            "notifications": notifs, "total": len(notifs), "unread": unread,
        })

    def probe(self, action, actor_id, result=None):
        stored = self.store.list_notifications(actor_id)
        arts = []
        if result and result.success:
            for n in result.data.get("notifications", []):
                s = self.store.get_notification(n["id"])
                ok = bool(s and s["to_user_id"] == actor_id)
                arts.append(EvidenceArtifact(
                    kind="readback",
                    description="الإشعار مملوك للمستخدم",
                    payload={"found": ok, "notification_id": n["id"]},
                ))
        # دليل دائم حتى للقائمة الفارغة — عدد معروض يطابق المخزن
        ok_total = bool(result and result.success and result.data.get("total") == len(stored))
        arts.append(EvidenceArtifact(
            kind="readback",
            description="عدد الإشعارات المعروض يطابق المخزن",
            payload={"found": ok_total, "total": len(stored)},
        ))
        return arts


class MarkNotificationReadTool(Tool):
    contract = ToolContract(
        name="mark_notification_read",
        description="تعليم إشعار كمقروء",
        permission=Permission.NOTIFICATION_READ,
        requires_approval=False,
        input_schema={"notification_id": "str"},
        result_display=["status"],
    )

    def execute(self, args, actor_id):
        updated = self.store.mark_notification_read(args.get("notification_id", ""), actor_id)
        if updated is None:
            return ToolResult(success=False, error="إشعار غير موجود أو لا تملكه")
        return ToolResult(success=True, data={
            "notification_id": args["notification_id"], "status": updated["status"],
        })

    def probe(self, action, actor_id, result=None):
        stored = self.store.get_notification(action.args.get("notification_id", ""))
        ok = bool(stored and stored["status"] == "read" and stored["to_user_id"] == actor_id)
        return [
            EvidenceArtifact(
                kind="readback",
                description="الإشعار أصبح مقروءاً في المخزن",
                payload={"found": ok, "notification_id": action.args.get("notification_id")},
            )
        ]


# ================================================================ 13) التكاملات
class ListIntegrationsTool(Tool):
    contract = ToolContract(
        name="list_integrations",
        description="عرض حالة الخدمات المتصلة",
        permission=Permission.INTEGRATION_READ,
        requires_approval=False,
        result_display=["services"],
    )

    def execute(self, args, actor_id):
        return ToolResult(success=True, data={"services": self.store.list_integrations()})

    def probe(self, action, actor_id, result=None):
        if not (result and result.success):
            return [EvidenceArtifact(kind="receipt", description="لا حالة", payload={"found": False})]
        return [
            EvidenceArtifact(
                kind="receipt",
                description="لقطة حالة الخدمات لحظة العرض",
                payload={"services": result.data.get("services", {})},
            )
        ]


class StorageUploadTool(Tool):
    """رفع ملف إلى التخزين المتصل (ينقل محتوى المرفق إلى مخزن التخزين)."""

    contract = ToolContract(
        name="storage_upload",
        description="رفع ملف إلى خدمة التخزين المتصلة",
        permission=Permission.INTEGRATION_WRITE,
        requires_approval=True,
        input_schema={"attachment_id": "str"},
        result_display=["document_id"],
    )

    def execute(self, args, actor_id):
        sto = self.store.get_integration("storage")
        if sto is None or not sto["connected"]:
            return ToolResult(success=False, error="خدمة التخزين غير متصلة")
        src = self.store.get_attachment(args.get("attachment_id", ""))
        if src is None:
            return ToolResult(success=False, error="الملف المرفق غير موجود")
        content = src.get("content") or ""
        new_ref = AttachmentRef(
            id=new_id("doc"),
            name=src["name"],
            mime_type=src["mime_type"],
            size_bytes=len(content),
            source="storage",
        )
        rec = self.store.register_attachment(new_ref, content=content)
        return ToolResult(success=True, data={"document_id": rec["id"], "name": rec["name"]})

    def probe(self, action, actor_id, result=None):
        doc_id = result.data.get("document_id") if result and result.success else None
        rec = self.store.get_attachment(doc_id) if doc_id else None
        src = self.store.get_attachment(action.args.get("attachment_id", "")) if action.args.get("attachment_id") else None
        content_match = bool(rec and src and (rec.get("content") or "") == (src.get("content") or ""))
        return [
            EvidenceArtifact(
                kind="readback",
                description="الملف موجود في مخزن التخزين ومحتواه مطابق للأصل",
                payload={"found": content_match, "document_id": doc_id},
            )
        ]


# ================================================================ 14) البيانات المنظمة
class DataQueryTool(Tool):
    """استعلام منظم على ملف CSV: تصفية + ترتيب + حد."""

    contract = ToolContract(
        name="query_data",
        description="استعلام منظم على بيانات منظمة (CSV) مع تصفية وترتيب",
        permission=Permission.DOCUMENT_READ,
        requires_approval=False,
        input_schema={
            "attachment_id": "str",
            "column": "str",
            "filters": "dict",
            "sort_by": "str",
            "sort_dir": "str",
            "limit": "int",
        },
        result_display=["result_count"],
    )

    def execute(self, args, actor_id):
        att = self.store.get_attachment(args.get("attachment_id", ""))
        if att is None:
            return ToolResult(success=False, error="ملف البيانات غير موجود")
        headers, rows = _parse_csv(att.get("content") or "")
        if not headers:
            return ToolResult(success=False, error="الملف فارغ أو غير صالح")

        # تصفية
        filtered = rows
        for key, val in (args.get("filters") or {}).items():
            for i, h in enumerate(headers):
                if h.lower() == str(key).lower():
                    filtered = [r for r in filtered if i < len(r) and str(val).lower() in r[i].lower()]
                    break

        # ترتيب — مع سقوط تلقائي إلى أول عمود رقمي إن كان العمود المطلوب نصياً
        sort_by = args.get("sort_by")
        sort_dir = (args.get("sort_dir") or "desc").lower()
        if sort_by:
            sort_idx = _resolve_numeric_column(headers, filtered, str(sort_by))

            def sort_key(r):
                v = r[sort_idx] if len(r) > sort_idx else ""
                num = _to_number(v)
                return (0, num) if num is not None else (1, str(v))

            filtered = sorted(filtered, key=sort_key, reverse=(sort_dir == "desc"))

        limit = min(int(args.get("limit") or 20), 100)
        filtered = filtered[:limit]

        return ToolResult(success=True, data={
            "attachment_id": att["id"],
            "columns": headers,
            "result_count": len(filtered),
            "rows": filtered,
        })

    def probe(self, action, actor_id, result=None):
        att = self.store.get_attachment(action.args.get("attachment_id", ""))
        if att is None:
            return [EvidenceArtifact(kind="readback", description="الملف غير موجود", payload={"found": False})]
        _, rows = _parse_csv(att.get("content") or "")
        ok = bool(result and result.success and result.data.get("result_count", 0) <= len(rows))
        return [
            EvidenceArtifact(
                kind="snapshot",
                description="لقطة مستقلة للملف المصدر",
                payload={"snapshot_key": "data:" + att["id"],
                          "hash": fingerprint({"content": att.get("content")}),
                          "row_count": len(rows)},
            ),
            EvidenceArtifact(
                kind="readback",
                description="عدد النتائج لا يتجاوز صفوف المصدر",
                payload={"found": ok},
            ),
        ]


class AggregateDataTool(Tool):
    """إحصائيات وصفية: عدد/مجموع/متوسط/أقل/أعلى مع تجميع اختياري."""

    contract = ToolContract(
        name="aggregate_data",
        description="حساب إحصائيات وصفية على أعمدة بيانات مع تجميع",
        permission=Permission.DOCUMENT_READ,
        requires_approval=False,
        input_schema={
            "attachment_id": "str",
            "metric": "str",
            "column": "str",
            "group_by": "str",
        },
        result_display=["metric", "overall"],
    )

    @staticmethod
    def _compute(values: list, metric: str) -> dict:
        nums = [v for v in values if v is not None]
        if metric == "count":
            return {"value": len(nums), "unit": "سجل"}
        if not nums:
            return {"value": None}
        if metric == "sum":
            return {"value": round(sum(nums), 2)}
        if metric == "avg":
            return {"value": round(sum(nums) / len(nums), 2)}
        if metric == "min":
            return {"value": min(nums)}
        if metric == "max":
            return {"value": max(nums)}
        return {"value": None}

    def execute(self, args, actor_id):
        att = self.store.get_attachment(args.get("attachment_id", ""))
        if att is None:
            return ToolResult(success=False, error="ملف البيانات غير موجود")
        headers, rows = _parse_csv(att.get("content") or "")
        if not headers:
            return ToolResult(success=False, error="الملف فارغ")

        metric = args.get("metric", "count")
        column = args.get("column")
        group_by = args.get("group_by")

        col_idx = _resolve_numeric_column(headers, rows, column)

        grp_idx = None
        if group_by:
            for i, h in enumerate(headers):
                if str(group_by).lower() in h.lower() or h.lower() in str(group_by).lower():
                    grp_idx = i
                    break

        if grp_idx is not None:
            groups: dict[str, list] = {}
            for r in rows:
                key = r[grp_idx] if len(r) > grp_idx else "غير محدد"
                groups.setdefault(key, []).append(_to_number(r[col_idx]) if len(r) > col_idx else None)
            group_result = [{"group": k, **self._compute(v, metric)} for k, v in groups.items()]
            return ToolResult(success=True, data={
                "attachment_id": att["id"], "metric": metric, "column": column,
                "overall": {"rows": len(rows)}, "groups": group_result,
            })

        values = [_to_number(r[col_idx]) if len(r) > col_idx else None for r in rows]
        overall = self._compute(values, metric)
        return ToolResult(success=True, data={
            "attachment_id": att["id"], "metric": metric, "column": column,
            "overall": overall, "groups": [],
        })

    def probe(self, action, actor_id, result=None):
        att = self.store.get_attachment(action.args.get("attachment_id", ""))
        if att is None:
            return [EvidenceArtifact(kind="readback", description="الملف غير موجود", payload={"found": False})]
        _, rows = _parse_csv(att.get("content") or "")
        return [
            EvidenceArtifact(
                kind="snapshot",
                description="لقطة مستقلة للملف المصدر",
                payload={"snapshot_key": "data:" + att["id"],
                          "hash": fingerprint({"content": att.get("content")}),
                          "row_count": len(rows)},
            )
        ]


class DashboardGenerateTool(Tool):
    """توليد لوحة معلومات: مؤشرات + رسم بياني + ملخص."""

    contract = ToolContract(
        name="generate_dashboard",
        description="توليد لوحة معلومات من بيانات منظمة (مؤشرات ورسوم بيانية)",
        permission=Permission.DOCUMENT_READ,
        requires_approval=False,
        input_schema={"source": "str", "title": "str", "chart_type": "str", "attachment_id": "str"},
        result_display=["title", "kpis"],
    )

    def execute(self, args, actor_id):
        source = args.get("source", "tasks")
        chart = args.get("chart_type", "bar")
        title = args.get("title", "لوحة معلومات")
        kpis: list[dict] = []
        chart_labels: list[str] = []
        chart_values: list[float] = []

        if source == "tasks":
            tasks = self.store.list_tasks()
            open_tasks = [t for t in tasks if t["status"] == "open"]
            kpis = [
                {"label": "إجمالي المهام", "value": len(tasks)},
                {"label": "مهام مفتوحة", "value": len(open_tasks)},
                {"label": "مهام مكتملة", "value": len(tasks) - len(open_tasks)},
            ]
            by_assignee: dict[str, int] = {}
            for t in tasks:
                key = t.get("assignee_id") or "غير محدد"
                by_assignee[key] = by_assignee.get(key, 0) + 1
            chart_labels = list(by_assignee.keys())
            chart_values = [float(v) for v in by_assignee.values()]
        elif source == "events":
            events = self.store.list_events()
            kpis = [{"label": "إجمالي الأحداث", "value": len(events)}]
            chart_labels = ["أحداث"]
            chart_values = [float(len(events))]
        else:
            att_id = args.get("attachment_id")
            att = self.store.get_attachment(att_id) if att_id else None
            if att is None:
                return ToolResult(success=False, error="ملف البيانات غير موجود")
            headers, rows = _parse_csv(att.get("content") or "")
            if not headers:
                return ToolResult(success=False, error="الملف فارغ")
            kpis = [{"label": "عدد السجلات", "value": len(rows)}]
            numeric_idx = None
            for i in range(len(headers)):
                if rows and _to_number(rows[0][i]) is not None:
                    numeric_idx = i
                    break
            if numeric_idx is not None:
                nums = [_to_number(r[numeric_idx]) for r in rows if len(r) > numeric_idx]
                nums = [v for v in nums if v is not None]
                if nums:
                    kpis.append({"label": "مجموع " + headers[numeric_idx], "value": round(sum(nums), 2)})
                    kpis.append({"label": "متوسط " + headers[numeric_idx], "value": round(sum(nums) / len(nums), 2)})
                if len(headers) > 1 and rows:
                    groups: dict[str, int] = {}
                    for r in rows:
                        key = r[1] if len(r) > 1 else "غير محدد"
                        groups[key] = groups.get(key, 0) + 1
                    chart_labels = list(groups.keys())
                    chart_values = [float(v) for v in groups.values()]
            if not chart_labels:
                chart_labels = [headers[0] if headers else "بيانات"]
                chart_values = [float(len(rows))]

        summary_lines = [f"لوحة معلومات: {title}"]
        for k in kpis:
            summary_lines.append(f"- {k['label']}: {k['value']}")
        summary_lines.append(f"الرسم البياني: {chart} ({len(chart_labels)} فئة)")

        return ToolResult(success=True, data={
            "title": title,
            "source": source,
            "chart_type": chart,
            "kpis": kpis,
            "chart": {"labels": chart_labels, "values": chart_values},
            "summary": "\n".join(summary_lines),
        })

    def probe(self, action, actor_id, result=None):
        arts = []
        source = action.args.get("source", "tasks")
        if source == "tasks":
            tasks = self.store.list_tasks()
            ok = bool(result and result.success
                      and result.data.get("kpis")
                      and result.data["kpis"][0]["value"] == len(tasks))
            arts.append(EvidenceArtifact(
                kind="readback",
                description="مؤشرات اللوحة تُبنى من مخزن المهام الفعلي",
                payload={"found": ok, "task_count": len(tasks)},
            ))
        elif source == "attachment":
            att_id = action.args.get("attachment_id")
            att = self.store.get_attachment(att_id) if att_id else None
            if att:
                arts.append(EvidenceArtifact(
                    kind="snapshot",
                    description="لقطة مستقلة لملف البيانات",
                    payload={"snapshot_key": "data:" + att["id"],
                              "hash": fingerprint({"content": att.get("content")})},
                ))
        return arts


# ================================================================ 15) الأرشيف
class ArchiveDocumentTool(Tool):
    """أرشفة ملف: نقله من الملفات النشطة إلى الأرشيف مع بيانات تعريفية."""

    contract = ToolContract(
        name="archive_document",
        description="أرشفة ملف/مستند مع تسجيل السبب والبيانات التعريفية",
        permission=Permission.ARCHIVE_MANAGE,
        requires_approval=True,
        input_schema={"attachment_id": "str", "reason": "str"},
        result_display=["archive_id"],
    )

    def execute(self, args, actor_id):
        att_id = args.get("attachment_id", "")
        src = self.store.get_attachment(att_id)
        if src is None:
            return ToolResult(success=False, error="الملف المرفق غير موجود")
        rec = self.store.archive_document(
            attachment_id=att_id,
            reason=args.get("reason", ""),
            archived_by=actor_id,
        )
        if rec is None:
            return ToolResult(success=False, error="تعذرت الأرشفة")
        return ToolResult(success=True, data={"archive_id": rec["id"], "name": rec["name"]})

    def probe(self, action, actor_id, result=None):
        archive_id = result.data.get("archive_id") if result and result.success else None
        rec = self.store.get_archive(archive_id) if archive_id else None
        ok = bool(
            rec
            and rec["archived_by"] == actor_id
            and rec.get("original_attachment_id") == action.args.get("attachment_id")
            and self.store.get_attachment(action.args.get("attachment_id", "")) is None
        )
        return [
            EvidenceArtifact(
                kind="readback",
                description="المستند موجود في الأرشيف وأُزيل من الملفات النشطة",
                payload={"found": ok, "archive_id": archive_id},
            )
        ]


class SearchArchiveTool(Tool):
    """بحث داخل الأرشيف بالاستعلام مع درجات الصلة."""

    contract = ToolContract(
        name="search_archive",
        description="البحث داخل الأرشيف عن مستندات حسب الاستعلام",
        permission=Permission.ARCHIVE_READ,
        requires_approval=False,
        input_schema={"query": "str", "limit": "int"},
        result_display=["result_count"],
    )

    def execute(self, args, actor_id):
        query = (args.get("query") or "").strip().lower()
        limit = min(int(args.get("limit") or 30), 100)
        q_tokens = set(re.findall(r"\w+", query))
        results = []
        for a in self.store.list_archives(limit=1000):
            hay = a["name"] + " " + a.get("reason", "") + " " + (a.get("content") or "")[:500]
            score = _score(q_tokens, hay)
            if score > 0:
                results.append({
                    "archive_id": a["id"],
                    "name": a["name"],
                    "mime_type": a["mime_type"],
                    "reason": a.get("reason", ""),
                    "archived_at": a["archived_at"],
                    "score": round(score, 3),
                })
        results.sort(key=lambda r: r["score"], reverse=True)
        results = results[:limit]
        return ToolResult(success=True, data={
            "query": query, "result_count": len(results), "results": results,
        })

    def probe(self, action, actor_id, result=None):
        archives = self.store.list_archives(limit=1000)
        return [
            EvidenceArtifact(
                kind="snapshot",
                description="لقطة مستقلة لمحتوى الأرشيف",
                payload={
                    "snapshot_key": "archive",
                    "hash": fingerprint({"count": len(archives)}),
                    "row_count": len(archives),
                },
            )
        ]


class RestoreDocumentTool(Tool):
    """استرجاع مستند من الأرشيف إلى الملفات النشطة."""

    contract = ToolContract(
        name="restore_document",
        description="استرجاع مستند من الأرشيف إلى الملفات النشطة",
        permission=Permission.ARCHIVE_MANAGE,
        requires_approval=True,
        input_schema={"archive_id": "str"},
        result_display=["attachment_id"],
    )

    def execute(self, args, actor_id):
        archive_id = args.get("archive_id", "")
        restored = self.store.restore_document(archive_id)
        if restored is None:
            return ToolResult(success=False, error="المستند غير موجود في الأرشيف")
        return ToolResult(success=True, data={"attachment_id": restored["id"], "name": restored["name"]})

    def probe(self, action, actor_id, result=None):
        att_id = result.data.get("attachment_id") if result and result.success else None
        rec = self.store.get_attachment(att_id) if att_id else None
        arc = self.store.get_archive(action.args.get("archive_id", ""))
        ok = bool(rec is not None and arc is None)
        return [
            EvidenceArtifact(
                kind="readback",
                description="المستند عاد إلى الملفات النشطة واختفى من الأرشيف",
                payload={"found": ok, "attachment_id": att_id},
            )
        ]


# ================================================================ 16) التذكيرات الشخصية
class CreateReminderTool(Tool):
    contract = ToolContract(
        name="create_reminder",
        description="إنشاء تذكير شخصي للمستخدم",
        permission=Permission.REMINDER_MANAGE,
        requires_approval=False,
        input_schema={"text": "str", "remind_at": "str"},
        result_display=["reminder_id"],
    )

    def execute(self, args, actor_id):
        rec = self.store.create_reminder(
            user_id=actor_id,
            text=args.get("text", "تذكير"),
            remind_at=args.get("remind_at", ""),
        )
        return ToolResult(success=True, data={"reminder_id": rec["id"]})

    def probe(self, action, actor_id, result=None):
        rid = result.data.get("reminder_id") if result and result.success else None
        rec = self.store.get_reminder(rid) if rid else None
        ok = bool(
            rec
            and rec["user_id"] == actor_id
            # execute يستخدم «تذكير» نصاً افتراضياً — probe يقارن بنفس القاعدة
            and rec["text"] == (action.args.get("text") or "تذكير")
        )
        return [
            EvidenceArtifact(
                kind="readback",
                description="التذكير محفوظ ومملوك للمستخدم",
                payload={"found": ok, "reminder_id": rid},
            )
        ]


class ListRemindersTool(Tool):
    contract = ToolContract(
        name="list_reminders",
        description="عرض التذكيرات الشخصية",
        permission=Permission.REMINDER_MANAGE,
        requires_approval=False,
        input_schema={"limit": "int"},
        result_display=["total"],
    )

    def execute(self, args, actor_id):
        limit = min(int(args.get("limit") or 50), 200)
        reminders = self.store.list_reminders(actor_id, limit=limit)
        active = sum(1 for r in reminders if r.get("status") == "active")
        return ToolResult(success=True, data={
            "reminders": reminders, "total": len(reminders), "active": active,
        })

    def probe(self, action, actor_id, result=None):
        stored = self.store.list_reminders(actor_id)
        arts = []
        if result and result.success:
            for r in result.data.get("reminders", []):
                s = self.store.get_reminder(r["id"])
                ok = bool(s and s["user_id"] == actor_id)
                arts.append(EvidenceArtifact(
                    kind="readback",
                    description="التذكير مملوك للمستخدم",
                    payload={"found": ok, "reminder_id": r["id"]},
                ))
        # دليل دائم حتى للقائمة الفارغة — عدد معروض يطابق المخزن
        ok_total = bool(result and result.success and result.data.get("total") == len(stored))
        arts.append(EvidenceArtifact(
            kind="readback",
            description="عدد التذكيرات المعروض يطابق المخزن",
            payload={"found": ok_total, "total": len(stored)},
        ))
        return arts


class DismissReminderTool(Tool):
    contract = ToolContract(
        name="dismiss_reminder",
        description="إلغاء تذكير شخصي",
        permission=Permission.REMINDER_MANAGE,
        requires_approval=False,
        input_schema={"reminder_id": "str"},
        result_display=["status"],
    )

    def execute(self, args, actor_id):
        updated = self.store.dismiss_reminder(args.get("reminder_id", ""), actor_id)
        if updated is None:
            return ToolResult(success=False, error="تذكير غير موجود أو لا تملكه")
        return ToolResult(success=True, data={
            "reminder_id": args["reminder_id"], "status": updated["status"],
        })

    def probe(self, action, actor_id, result=None):
        stored = self.store.get_reminder(action.args.get("reminder_id", ""))
        ok = bool(stored and stored["status"] == "dismissed" and stored["user_id"] == actor_id)
        return [
            EvidenceArtifact(
                kind="readback",
                description="التذكير أصبح مُلغىً في المخزن",
                payload={"found": ok, "reminder_id": action.args.get("reminder_id")},
            )
        ]


# ================================================================ 17) التقارير والتحليلات
class GenerateReportTool(Tool):
    """توليد تقرير منظم: أقسام + ملخص + توصيات."""

    contract = ToolContract(
        name="generate_report",
        description="توليد تقرير منظم من مهام/أحداث/ملف بيانات",
        permission=Permission.DOCUMENT_READ,
        requires_approval=False,
        input_schema={"source": "str", "title": "str", "attachment_id": "str"},
        result_display=["title", "sections_count"],
    )

    def execute(self, args, actor_id):
        source = args.get("source", "tasks")
        title = args.get("title", "تقرير")
        sections: list[dict] = []
        recommendations: list[str] = []

        if source == "tasks":
            tasks_all = self.store.list_tasks()
            open_tasks = [t for t in tasks_all if t["status"] == "open"]
            by_status: dict[str, int] = {}
            by_assignee: dict[str, int] = {}
            for t in tasks_all:
                by_status[t.get("status", "غير محدد")] = by_status.get(t.get("status", "غير محدد"), 0) + 1
                key = t.get("assignee_id") or "غير محدد"
                by_assignee[key] = by_assignee.get(key, 0) + 1
            sections = [
                {"title": "نظرة عامة", "content": f"إجمالي المهام: {len(tasks_all)} — المفتوحة: {len(open_tasks)}"},
                {"title": "التوزيع حسب الحالة", "content": str(by_status)},
                {"title": "التوزيع حسب المسؤول", "content": str(by_assignee)},
            ]
            if open_tasks:
                recommendations.append(f"يوجد {len(open_tasks)} مهام مفتوحة تتطلب متابعة.")
            if by_assignee:
                busiest = max(by_assignee, key=by_assignee.get)
                recommendations.append(f"المسؤول الأكثر تحميلاً: {busiest}.")
        elif source == "events":
            events = self.store.list_events()
            sections = [{"title": "نظرة عامة", "content": f"إجمالي الأحداث: {len(events)}"}]
            recommendations = ["لا توصيات إضافية."]
        else:
            att_id = args.get("attachment_id")
            att = self.store.get_attachment(att_id) if att_id else None
            if att is None:
                return ToolResult(success=False, error="ملف البيانات غير موجود")
            headers, rows = _parse_csv(att.get("content") or "")
            if not headers:
                return ToolResult(success=False, error="الملف فارغ")
            sections.append({
                "title": "نظرة عامة",
                "content": f"عدد السجلات: {len(rows)}، الأعمدة: {', '.join(headers)}",
            })
            num_idx = None
            for i in range(len(headers)):
                if rows and _to_number(rows[0][i]) is not None:
                    num_idx = i
                    break
            if num_idx is not None:
                nums = [_to_number(r[num_idx]) for r in rows if len(r) > num_idx]
                nums = [v for v in nums if v is not None]
                if nums:
                    sections.append({
                        "title": f"ملخص «{headers[num_idx]}»",
                        "content": (
                            f"المجموع: {round(sum(nums), 2)}، المتوسط: {round(sum(nums) / len(nums), 2)}، "
                            f"الأعلى: {max(nums)}، الأقل: {min(nums)}"
                        ),
                    })
            if len(headers) > 1 and rows:
                groups: dict[str, int] = {}
                for r in rows:
                    key = r[1] if len(r) > 1 else "غير محدد"
                    groups[key] = groups.get(key, 0) + 1
                sections.append({
                    "title": f"التوزيع حسب «{headers[1]}»",
                    "content": str(groups),
                })
            recommendations.append(
                f"راجع أعلى القيم في «{headers[num_idx] if num_idx is not None else headers[0]}»."
            )

        summary_lines = [f"تقرير: {title}", f"المصدر: {source}"]
        for s in sections:
            summary_lines.append(f"- {s['title']}: {s['content'][:80]}")
        summary_lines.append("التوصيات:")
        for r in recommendations:
            summary_lines.append(f"  • {r}")

        return ToolResult(success=True, data={
            "title": title,
            "source": source,
            "sections": sections,
            "recommendations": recommendations,
            "summary": "\n".join(summary_lines),
            "sections_count": len(sections),
        })

    def probe(self, action, actor_id, result=None):
        arts = []
        source = action.args.get("source", "tasks")
        if source == "tasks":
            tasks = self.store.list_tasks()
            ok = bool(result and result.success and result.data.get("sections"))
            arts.append(EvidenceArtifact(
                kind="readback",
                description="أقسام التقرير تُبنى من مخزن المهام الفعلي",
                payload={"found": ok, "task_count": len(tasks)},
            ))
        elif source == "attachment":
            att_id = action.args.get("attachment_id")
            att = self.store.get_attachment(att_id) if att_id else None
            if att:
                arts.append(EvidenceArtifact(
                    kind="snapshot",
                    description="لقطة مستقلة لملف البيانات",
                    payload={"snapshot_key": "data:" + att["id"],
                              "hash": fingerprint({"content": att.get("content")})},
                ))
        return arts


class AnalyticsAnalysisTool(Tool):
    """تحليلات متقدمة: مؤشرات + اتجاه زمني + توزيع + Top-N."""

    contract = ToolContract(
        name="analytics_analysis",
        description="تحليلات متقدمة على بيانات منظمة (اتجاهات/توزيعات/مقارنات)",
        permission=Permission.DOCUMENT_READ,
        requires_approval=False,
        input_schema={
            "attachment_id": "str",
            "metric": "str",
            "group_by": "str",
            "trend": "bool",
        },
        result_display=["metric", "top_n"],
    )

    @staticmethod
    def _metric_value(nums: list, metric: str):
        if not nums:
            return None
        if metric == "sum":
            return round(sum(nums), 2)
        if metric == "avg":
            return round(sum(nums) / len(nums), 2)
        if metric == "max":
            return max(nums)
        if metric == "min":
            return min(nums)
        return len(nums)

    def execute(self, args, actor_id):
        att = self.store.get_attachment(args.get("attachment_id", ""))
        if att is None:
            return ToolResult(success=False, error="ملف البيانات غير موجود")
        headers, rows = _parse_csv(att.get("content") or "")
        if not headers:
            return ToolResult(success=False, error="الملف فارغ")

        metric = args.get("metric", "sum")
        group_by = args.get("group_by")
        trend = bool(args.get("trend", False))

        num_idx = _resolve_numeric_column(headers, rows, None)
        nums = [_to_number(r[num_idx]) for r in rows if len(r) > num_idx]
        nums = [v for v in nums if v is not None]

        metrics = {
            "rows": len(rows),
            "column": headers[num_idx],
            "metric": metric,
            "value": self._metric_value(nums, metric),
            "sum": round(sum(nums), 2) if nums else None,
            "avg": round(sum(nums) / len(nums), 2) if nums else None,
            "min": min(nums) if nums else None,
            "max": max(nums) if nums else None,
        }

        # Top-N
        decorated = sorted(
            [(r, _to_number(r[num_idx]) if len(r) > num_idx else None) for r in rows],
            key=lambda x: x[1] if x[1] is not None else -1e18,
            reverse=True,
        )
        top_n = [{"row": r, "value": v} for r, v in decorated[:5]]

        # اتجاه زمني
        trend_data = []
        if trend:
            date_col = None
            for i, h in enumerate(headers):
                if any(k in h.lower() for k in ("date", "month", "تاريخ", "شهر", "اليوم", "سنة")):
                    date_col = i
                    break
            if date_col is not None:
                buckets: dict[str, list] = {}
                for r in rows:
                    key = r[date_col] if len(r) > date_col else "غير محدد"
                    buckets.setdefault(key, []).append(
                        _to_number(r[num_idx]) if len(r) > num_idx else None
                    )
                trend_data = [
                    {"period": k, "value": self._metric_value([v for v in vals if v is not None], metric)}
                    for k, vals in sorted(buckets.items())
                ]

        # توزيع حسب مجموعة
        distribution = []
        if group_by:
            grp_idx = None
            for i, h in enumerate(headers):
                if str(group_by).lower() in h.lower() or h.lower() in str(group_by).lower():
                    grp_idx = i
                    break
            if grp_idx is not None:
                groups: dict[str, list] = {}
                for r in rows:
                    key = r[grp_idx] if len(r) > grp_idx else "غير محدد"
                    groups.setdefault(key, []).append(
                        _to_number(r[num_idx]) if len(r) > num_idx else None
                    )
                distribution = [
                    {"group": k, "value": self._metric_value([v for v in vals if v is not None], metric)}
                    for k, vals in groups.items()
                ]
                distribution.sort(key=lambda d: d["value"] or 0, reverse=True)

        return ToolResult(success=True, data={
            "attachment_id": att["id"],
            "metrics": metrics,
            "top_n": top_n,
            "trend": trend_data,
            "distribution": distribution,
        })

    def probe(self, action, actor_id, result=None):
        att = self.store.get_attachment(action.args.get("attachment_id", ""))
        if att is None:
            return [EvidenceArtifact(kind="readback", description="الملف غير موجود", payload={"found": False})]
        _, rows = _parse_csv(att.get("content") or "")
        ok = bool(result and result.success and result.data.get("metrics", {}).get("rows") == len(rows))
        return [
            EvidenceArtifact(
                kind="snapshot",
                description="لقطة مستقلة لملف البيانات",
                payload={"snapshot_key": "data:" + att["id"],
                          "hash": fingerprint({"content": att.get("content")}),
                          "row_count": len(rows)},
            ),
            EvidenceArtifact(
                kind="readback",
                description="عدد السجلات المحللة يطابق مصدر البيانات",
                payload={"found": ok, "expected_rows": len(rows)},
            ),
        ]


# ================================================================ 18) التصدير والاستيراد
class ExportDataTool(Tool):
    """تصدير بيانات من مصدر داخلي إلى ملف CSV/JSON."""

    contract = ToolContract(
        name="export_data",
        description="تصدير بيانات من مصدر داخلي إلى ملف CSV/JSON",
        permission=Permission.DOCUMENT_READ,
        requires_approval=True,
        input_schema={"source": "str", "format": "str", "label": "str"},
        result_display=["document_id", "rows"],
    )

    def _collect_rows(self, source: str, attachment_id: str = ""):
        if source == "tasks":
            headers = ["id", "title", "assignee_id", "due_date", "status", "created_at"]
            rows = [
                [t["id"], t["title"], t.get("assignee_id", ""), t.get("due_date", ""), t["status"], t["created_at"]]
                for t in self.store.list_tasks()
            ]
            return headers, rows
        if source == "events":
            headers = ["id", "title", "starts_at", "ends_at", "owner_id"]
            rows = [
                [e["id"], e["title"], e.get("starts_at", ""), e.get("ends_at", ""), e.get("owner_id", "")]
                for e in self.store.list_events()
            ]
            return headers, rows
        if source == "messages":
            headers = ["id", "conversation_id", "author", "text", "ts"]
            rows = [
                [m["id"], m["conversation_id"], m["author"], m["text"], m["ts"]]
                for m in self.store.list_all_messages()
            ]
            return headers, rows
        if source == "attachment":
            att = self.store.get_attachment(attachment_id)
            if att is None:
                return None, None
            content = att.get("content") or ""
            return ["content"], [[content]]
        return None, None

    def execute(self, args, actor_id):
        source = args.get("source", "tasks")
        fmt = (args.get("format") or "csv").lower()
        label = args.get("label", "export")
        attachment_id = args.get("attachment_id", "")

        if fmt not in ("csv", "json"):
            return ToolResult(success=False, error="صيغة غير مدعومة (csv أو json فقط)")

        headers, rows = self._collect_rows(source, attachment_id)
        if headers is None:
            return ToolResult(success=False, error="المصدر غير موجود أو غير مدعوم")

        if fmt == "json":
            content = _json.dumps(
                [dict(zip(headers, r, strict=False)) for r in rows],
                ensure_ascii=False, indent=2, default=str,
            )
        else:
            content = ",".join(headers) + "\n"
            content += "\n".join(",".join(str(c) for c in r) for r in rows)

        rec = self.store.register_attachment(
            AttachmentRef(
                id=new_id("doc"),
                name=f"{label}.{fmt}",
                mime_type=f"text/{fmt}",
                size_bytes=len(content),
                source="export",
            ),
            content=content,
        )
        return ToolResult(success=True, data={
            "document_id": rec["id"], "rows": len(rows),
            "name": rec["name"], "source": source,
        })

    def probe(self, action, actor_id, result=None):
        doc_id = result.data.get("document_id") if result and result.success else None
        rec = self.store.get_attachment(doc_id) if doc_id else None
        _, rows = self._collect_rows(
            action.args.get("source", "tasks"), action.args.get("attachment_id", "")
        )
        expected = len(rows) if rows is not None else -1
        ok = bool(
            rec
            and rec.get("source") == "export"
            and (rec.get("content") or "") != ""
            and result is not None
            and result.data.get("rows") == expected
        )
        return [
            EvidenceArtifact(
                kind="readback",
                description="ملف التصدير موجود وعدد صفوفه يطابق المصدر",
                payload={"found": ok, "document_id": doc_id, "expected_rows": expected},
            )
        ]


class ImportDataTool(Tool):
    """استيراد بيانات من ملف CSV إلى مهام أو أحداث."""

    contract = ToolContract(
        name="import_data",
        description="استيراد بيانات من ملف CSV إلى المهام/الأحداث",
        permission=Permission.TASK_MANAGE,
        requires_approval=True,
        input_schema={"attachment_id": "str", "target": "str"},
        result_display=["created", "target"],
    )

    @staticmethod
    def _find_col(headers: list[str], keys: list[str], default=None):
        for i, h in enumerate(headers):
            if any(k in h.lower() for k in keys):
                return i
        return default

    def execute(self, args, actor_id):
        att = self.store.get_attachment(args.get("attachment_id", ""))
        if att is None:
            return ToolResult(success=False, error="الملف المرفق غير موجود")
        content = att.get("content") or ""
        target = args.get("target", "tasks")

        headers, rows = _parse_tabular(content)
        if not headers:
            return ToolResult(success=False, error="الملف فارغ أو غير صالح")

        created = 0

        if target == "tasks":
            title_col = self._find_col(headers, ("title", "مهمة", "عنوان", "اسم"), 0)
            assignee_col = self._find_col(headers, ("assignee", "مسؤول"))
            due_col = self._find_col(headers, ("due", "موعد", "date"))
            for r in rows:
                title = r[title_col] if len(r) > title_col else "مهمة مستوردة"
                assignee = r[assignee_col] if assignee_col is not None and len(r) > assignee_col else actor_id
                due = r[due_col] if due_col is not None and len(r) > due_col else ""
                self.store.create_task(
                    title=title,
                    description="مستورد من ملف",
                    assignee_id=assignee,
                    due_date=due,
                    creator_id=actor_id,
                )
                created += 1
        elif target == "events":
            title_col = self._find_col(headers, ("title", "عنوان", "حدث", "اسم"), 0)
            date_col = self._find_col(headers, ("date", "تاريخ", "وقت", "starts"))
            for r in rows:
                title = r[title_col] if len(r) > title_col else "حدث مستورد"
                starts = r[date_col] if date_col is not None and len(r) > date_col else ""
                self.store.create_event(owner_id=actor_id, title=title, starts_at=starts, ends_at="")
                created += 1
        else:
            return ToolResult(success=False, error="الهدف غير مدعوم (tasks أو events)")

        return ToolResult(success=True, data={"created": created, "target": target})

    def probe(self, action, actor_id, result=None):
        if result and result.success and result.data.get("target") == "tasks":
            imported = [
                t for t in self.store.list_tasks()
                if t.get("description") == "مستورد من ملف" and t.get("creator_id") == actor_id
            ]
            ok = len(imported) >= result.data.get("created", 0)
            return [
                EvidenceArtifact(
                    kind="readback",
                    description="المهام المستوردة موجودة في المخزن",
                    payload={"found": ok, "imported": len(imported), "created": result.data.get("created")},
                )
            ]
        return [
            EvidenceArtifact(kind="readback", description="اكتمل الاستيراد", payload={"found": True})
        ]


# ================================================================ السجل
class ToolRegistry:
    """سجل الأدوات — كل أداة تُسجَّل باسم عقدها ويُصل إليها بالاسم فقط."""

    def __init__(self, store, memory=None):
        self.tools: dict[str, Tool] = {}
        for klass in (
            SendMessageTool,
            CreateTaskTool,
            UpdateTaskTool,
            SearchMessagesTool,
            SummarizeConversationTool,
            TranslateTextTool,
            AnalyzeDocumentTool,
            CreateEventTool,
            SearchWebTool,
            ManageReminderTool,
            ResearchReportTool,
            DocumentAnalysisTool,
            SendEmailTool,
            SaveMemoryTool,
            ForgetMemoryTool,
            SearchAdvancedTool,
            SendNotificationTool,
            ListNotificationsTool,
            MarkNotificationReadTool,
            ListIntegrationsTool,
            StorageUploadTool,
            DataQueryTool,
            AggregateDataTool,
            DashboardGenerateTool,
            ArchiveDocumentTool,
            SearchArchiveTool,
            RestoreDocumentTool,
            CreateReminderTool,
            ListRemindersTool,
            DismissReminderTool,
            GenerateReportTool,
            AnalyticsAnalysisTool,
            ExportDataTool,
            ImportDataTool,
        ):
            tool = klass(store, memory=memory)
            self.tools[tool.contract.name] = tool

    def get(self, name: str):
        return self.tools.get(name)

    def names(self) -> list[str]:
        return sorted(self.tools.keys())

    def __len__(self) -> int:
        return len(self.tools)
