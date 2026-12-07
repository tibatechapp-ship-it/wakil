"""مخزن التطبيق (AppStore) — مصدر الحقيقة الوحيد لكل الكيانات.

مصمم ليُستبدل خلفياً بـ PostgreSQL/Redis دون تغيير واجهة الأدوات.
كل العمليات محمية بقفل (RLock) وآمنة خيطياً.
"""
from __future__ import annotations

import threading

from core.models import AttachmentRef, new_id, utcnow


class AppStore:
    def __init__(self):
        self.lock = threading.RLock()

        # محادثات ورسائل
        self.messages: dict[str, list[dict]] = {}

        # مهام وأحداث
        self.tasks: list[dict] = []
        self.events: list[dict] = []

        # مرفقات + أرشيف
        self.attachments: dict[str, dict] = {}
        self.archives: list[dict] = []

        # بريد
        self.emails: list[dict] = []

        # إشعارات وتذكيرات
        self.notifications: list[dict] = []
        self.reminders: list[dict] = []

        # تكاملات
        self.integrations: dict[str, dict] = {
            "calendar": {"name": "التقويم", "connected": True},
            "email": {"name": "البريد", "connected": True},
            "storage": {"name": "التخزين", "connected": False},
            "web": {"name": "البحث الخارجي", "connected": True},
        }

    # ================================================================ رسائل
    def add_message(self, conversation_id: str, author: str, text: str) -> dict:
        with self.lock:
            msg = {
                "id": new_id("msg"),
                "conversation_id": conversation_id,
                "author": author,
                "text": text,
                "ts": utcnow().isoformat(),
            }
            self.messages.setdefault(conversation_id, []).append(msg)
            return msg

    def get_messages(self, conversation_id: str, limit: int | None = None) -> list[dict]:
        with self.lock:
            msgs = [dict(m) for m in self.messages.get(conversation_id, [])]
            return msgs[-limit:] if limit else msgs

    def list_all_messages(self) -> list[dict]:
        """كل الرسائل عبر المحادثات (قراءة محمية — للتصدير والبحث العام)."""
        with self.lock:
            return [dict(m) for msgs in self.messages.values() for m in msgs]

    # ================================================================ مهام
    def create_task(self, *, title: str, description: str = "", assignee_id: str = "",
                    due_date: str = "", creator_id: str = "") -> dict:
        with self.lock:
            task = {
                "id": new_id("task"),
                "title": title,
                "description": description,
                "assignee_id": assignee_id,
                "due_date": due_date,
                "status": "open",
                "creator_id": creator_id,
                "created_at": utcnow().isoformat(),
            }
            self.tasks.append(task)
            return dict(task)

    def get_task(self, task_id: str) -> dict | None:
        with self.lock:
            for t in self.tasks:
                if t["id"] == task_id:
                    return dict(t)
            return None

    def list_tasks(self) -> list[dict]:
        with self.lock:
            return [dict(t) for t in self.tasks]

    def update_task(self, task_id: str, *, status: str | None = None,
                    title: str | None = None, due_date: str | None = None) -> dict | None:
        with self.lock:
            for t in self.tasks:
                if t["id"] == task_id:
                    if status is not None:
                        t["status"] = status
                    if title is not None:
                        t["title"] = title
                    if due_date is not None:
                        t["due_date"] = due_date
                    return dict(t)
            return None

    # ================================================================ أحداث
    def create_event(self, *, owner_id: str, title: str, starts_at: str, ends_at: str = "") -> dict:
        with self.lock:
            ev = {
                "id": new_id("event"),
                "title": title,
                "starts_at": starts_at,
                "ends_at": ends_at,
                "owner_id": owner_id,
                "status": "scheduled",
                "created_at": utcnow().isoformat(),
            }
            self.events.append(ev)
            return dict(ev)

    def get_event(self, event_id: str) -> dict | None:
        with self.lock:
            for e in self.events:
                if e["id"] == event_id:
                    return dict(e)
            return None

    def list_events(self) -> list[dict]:
        with self.lock:
            return [dict(e) for e in self.events]

    # ================================================================ مرفقات
    def register_attachment(self, ref: AttachmentRef, content: str | None = None) -> dict:
        """تسجيل مرفق — يُنشئه إن لم يوجد، ويحدّث المحتوى إن قُدّم صراحةً."""
        with self.lock:
            existing = self.attachments.get(ref.id)
            if existing is None:
                record = {
                    "id": ref.id,
                    "name": ref.name,
                    "mime_type": ref.mime_type,
                    "size_bytes": ref.size_bytes,
                    "source": ref.source,
                    "content": content or "",
                }
                self.attachments[ref.id] = record
            else:
                if content is not None:
                    existing["content"] = content
                record = existing
            return dict(record)

    def get_attachment(self, attachment_id: str) -> dict | None:
        with self.lock:
            rec = self.attachments.get(attachment_id)
            return dict(rec) if rec else None

    def list_attachments(self) -> list[dict]:
        """كل المرفقات النشطة (قراءة محمية — للبحث العام والتصدير)."""
        with self.lock:
            return [dict(a) for a in self.attachments.values()]

    # ================================================================ أرشيف
    def archive_document(self, *, attachment_id: str, reason: str = "", archived_by: str = "") -> dict | None:
        with self.lock:
            src = self.attachments.get(attachment_id)
            if src is None:
                return None
            content = src.get("content") or ""
            rec = {
                "id": new_id("arc"),
                "original_attachment_id": attachment_id,
                "name": src["name"],
                "mime_type": src["mime_type"],
                "content": content,
                "size_bytes": len(content),
                "reason": reason,
                "archived_by": archived_by,
                "archived_at": utcnow().isoformat(),
            }
            self.archives.append(rec)
            del self.attachments[attachment_id]
            return dict(rec)

    def get_archive(self, archive_id: str) -> dict | None:
        with self.lock:
            for a in self.archives:
                if a["id"] == archive_id:
                    return dict(a)
            return None

    def list_archives(self, limit: int = 100) -> list[dict]:
        with self.lock:
            arr = sorted(self.archives, key=lambda a: a["archived_at"], reverse=True)
            return [dict(a) for a in arr[:limit]]

    def restore_document(self, archive_id: str) -> dict | None:
        with self.lock:
            for i, a in enumerate(self.archives):
                if a["id"] == archive_id:
                    ref = AttachmentRef(
                        id=new_id("doc"),
                        name=a["name"],
                        mime_type=a["mime_type"],
                        size_bytes=a["size_bytes"],
                        source="archive-restored",
                    )
                    rec = self.register_attachment(ref, content=a["content"])
                    del self.archives[i]
                    return rec
            return None

    # ================================================================ بريد
    def send_email(self, *, to: str, subject: str, body: str, sender_id: str) -> dict:
        with self.lock:
            rec = {
                "id": new_id("email"),
                "to": to,
                "subject": subject,
                "body": body,
                "sender_id": sender_id,
                "sent_at": utcnow().isoformat(),
                "status": "sent",
            }
            self.emails.append(rec)
            return dict(rec)

    def get_email(self, email_id: str) -> dict | None:
        with self.lock:
            for e in self.emails:
                if e["id"] == email_id:
                    return dict(e)
            return None

    def list_emails(self, sender_id: str | None = None) -> list[dict]:
        with self.lock:
            return [dict(e) for e in self.emails if not sender_id or e["sender_id"] == sender_id]

    # ================================================================ تكاملات
    def get_integration(self, service: str) -> dict | None:
        with self.lock:
            info = self.integrations.get(service)
            return dict(info) if info else None

    def list_integrations(self) -> dict:
        with self.lock:
            return {k: dict(v) for k, v in self.integrations.items()}

    # ================================================================ إشعارات
    def create_notification(self, *, to_user_id: str, text: str, due_at: str = "", sender_id: str = "") -> dict:
        with self.lock:
            n = {
                "id": new_id("notification"),
                "to_user_id": to_user_id,
                "text": text,
                "due_at": due_at,
                "sender_id": sender_id,
                "status": "unread",
                "created_at": utcnow().isoformat(),
            }
            self.notifications.append(n)
            return dict(n)

    def get_notification(self, notification_id: str) -> dict | None:
        with self.lock:
            for n in self.notifications:
                if n["id"] == notification_id:
                    return dict(n)
            return None

    def list_notifications(self, user_id: str, unread_only: bool = False, limit: int = 50) -> list[dict]:
        with self.lock:
            out = [dict(n) for n in self.notifications if n["to_user_id"] == user_id]
            if unread_only:
                out = [n for n in out if n["status"] == "unread"]
            out.sort(key=lambda n: n["created_at"], reverse=True)
            return out[:limit]

    def mark_notification_read(self, notification_id: str, user_id: str) -> dict | None:
        with self.lock:
            for n in self.notifications:
                if n["id"] == notification_id and n["to_user_id"] == user_id:
                    n["status"] = "read"
                    return dict(n)
            return None

    # ================================================================ تذكيرات
    def create_reminder(self, *, user_id: str, text: str, remind_at: str = "") -> dict:
        with self.lock:
            r = {
                "id": new_id("rem"),
                "user_id": user_id,
                "text": text,
                "remind_at": remind_at,
                "status": "active",
                "created_at": utcnow().isoformat(),
            }
            self.reminders.append(r)
            return dict(r)

    def get_reminder(self, reminder_id: str) -> dict | None:
        with self.lock:
            for r in self.reminders:
                if r["id"] == reminder_id:
                    return dict(r)
            return None

    def list_reminders(self, user_id: str, active_only: bool = False, limit: int = 100) -> list[dict]:
        with self.lock:
            out = [
                dict(r) for r in self.reminders
                if r["user_id"] == user_id
                and (not active_only or r.get("status", "active") == "active")
            ]
            out.sort(key=lambda r: r["created_at"], reverse=True)
            return out[:limit]

    def dismiss_reminder(self, reminder_id: str, user_id: str) -> dict | None:
        with self.lock:
            for r in self.reminders:
                if r["id"] == reminder_id and r["user_id"] == user_id:
                    r["status"] = "dismissed"
                    return dict(r)
            return None
