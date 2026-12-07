"""Audit Agent — نافذة قراءة فقط فوق سجل التدقيق (تقريري، محمية بصلاحية).

يتطلب صلاحية audit.read، ويعرض آخر الأحداث مع ملخص حسب النوع، يفلتر حسب
الأداة أو job_id، ويفحص سلامة السلسلة التشفيرية ونقاط الارتكاز الموقّعة.
محتوى أحداث المستخدمين الآخرين يُحجب — السجل للتدقيق لا للتسريب."""
from __future__ import annotations

import json
import re

from agents.base import Agent, AgentRuntime
from core.models import AgentOutput, ContextPackage, Permission, UserIdentity

TOOL_FILTERS = (
    "send_message", "create_task", "update_task", "search_messages",
    "summarize_conversation", "translate_text", "analyze_document",
    "create_event", "search_web", "manage_reminder", "research_report",
    "document_analysis", "send_email", "save_memory", "forget_memory",
    "search_advanced", "send_notification", "list_notifications",
    "mark_notification_read", "list_integrations", "storage_upload",
    "query_data", "aggregate_data", "generate_dashboard",
    "archive_document", "search_archive", "restore_document",
    "create_reminder", "list_reminders", "dismiss_reminder",
    "generate_report", "analytics_analysis", "export_data", "import_data",
)


class AuditAgent(Agent):
    name = "audit"
    description = "فحص سجل التدقيق وعرض العمليات وسلامة السلسلة"

    def run(self, package: ContextPackage, user: UserIdentity, rt: AgentRuntime) -> AgentOutput:
        # بوابة الصلاحية: السجل يحمل محتوى الجميع — العرض محمي بـ audit.read
        if not user.has(Permission.AUDIT_READ):
            return AgentOutput(
                agent=self.name,
                reply_text=(
                    "عرض سجل التدقيق يتطلب صلاحية audit.read وغير متاح لحسابك. "
                    "يمكنك الاطلاع على نتائج تنفيذك عبر وكيل التحقق (verifier)."
                ),
            )

        msg = package.request.message.lower()
        events = rt.ledger.events

        filters = [k for k in TOOL_FILTERS if k in msg]
        job_match = re.search(r"job_[a-f0-9]+", msg)
        job_id = job_match.group(0) if job_match else None

        filtered = [
            e for e in events
            if (not filters or any(f in str(e.payload) for f in filters))
            and (not job_id or job_id in str(e.payload))
        ]
        shown = (filtered or events)[-20:]

        lines = [f"سجل التدقيق — آخر {len(shown)} حدثاً:"]
        for e in reversed(shown):
            # حجب محتوى أحداث المستخدمين الآخرين — أحداث النظام والتحقق علنية
            if e.actor == user.id or e.actor in ("system", "verifier"):
                payload_preview = json.dumps(e.payload, ensure_ascii=False, default=str)[:110]
            else:
                payload_preview = "(محجوب — حدث مستخدم آخر)"
            lines.append(f"#{e.seq} [{e.kind}] ({e.actor}) {payload_preview}")

        counts: dict[str, int] = {}
        for e in events:
            counts[e.kind] = counts.get(e.kind, 0) + 1
        lines.append("\nملخص الأنواع:")
        for kind, n in sorted(counts.items()):
            lines.append(f"- {kind}: {n}")

        show_integrity = any(k in msg for k in (
            "سلامة", "سليم", "العبث", "integrity", "التحقق من السجل", "سجل التدقيق",
        ))
        if show_integrity or len(events) <= 30:
            ok, problems = rt.ledger.verify_integrity()
            lines.append(f"\nسلامة السجل: {'سليم ✓' if ok else 'مختل ✗'}")
            if problems:
                lines.extend("- " + p for p in problems[:5])

        return AgentOutput(agent=self.name, reply_text="\n".join(lines))
