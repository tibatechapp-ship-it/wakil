"""النماذج الأساسية لإطار Wakil — كل الكيانات المشتركة بين الطبقات.

تصميم الاعتمادية: صفر اعتماديات خارجية (stdlib فقط) — dataclasses + enums.
"""
from __future__ import annotations

import enum
import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional


# ---------------------------------------------------------------- أدوات عامة
def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def fingerprint(obj: Any) -> str:
    """بصمة SHA-256 ثابتة لأي كائن JSON-izable (للتحقق المستقل)."""
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


# ---------------------------------------------------------------- الصلاحيات
class Permission(str, enum.Enum):
    CONVERSATION_READ = "conversation.read"
    CONVERSATION_WRITE = "conversation.write"
    TASK_MANAGE = "task.manage"
    MEMORY_MANAGE = "memory.manage"
    CALENDAR_WRITE = "calendar.write"
    WEB_SEARCH = "web.search"
    DOCUMENT_READ = "document.read"
    EMAIL_SEND = "email.send"
    NOTIFICATION_SEND = "notification.send"
    NOTIFICATION_READ = "notification.read"
    INTEGRATION_READ = "integration.read"
    INTEGRATION_WRITE = "integration.write"
    ARCHIVE_MANAGE = "archive.manage"
    ARCHIVE_READ = "archive.read"
    REMINDER_MANAGE = "reminder.manage"


# ---------------------------------------------------------------- الأنماط
class AssistantMode(str, enum.Enum):
    ASSIST = "assist"      # تقريري: ردّ فقط، لا تنفيذ
    PREPARE = "prepare"    # تحضيري: عرض الإجراءات المقترحة دون تنفيذ
    EXECUTE = "execute"    # تنفيذي: التنفيذ الفوري أو طلب الموافقة


@dataclass
class AttachmentRef:
    id: str
    name: str
    mime_type: str = "text/plain"
    size_bytes: int = 0
    source: str = "upload"


@dataclass
class AssistantRequest:
    user_id: str
    conversation_id: str
    message: str
    mode: AssistantMode = AssistantMode.ASSIST
    attachments: list[AttachmentRef] = field(default_factory=list)


@dataclass
class ContextPackage:
    """ما يراه الوكيل من السياق عند استدعائه."""
    request: AssistantRequest

    @property
    def message(self) -> str:
        return self.request.message


@dataclass
class UserIdentity:
    id: str
    name: str
    permissions: set = field(default_factory=set)

    def has(self, perm: Optional[Permission]) -> bool:
        return perm is None or perm in self.permissions


@dataclass
class ProposedAction:
    """إجراء مقترح من وكيل — يمر عبر بوابة السياسات قبل أي تنفيذ."""
    tool: str
    args: dict = field(default_factory=dict)
    summary: str = ""
    requires_approval: bool = False
    approval_reason: str = ""


@dataclass
class AgentOutput:
    agent: str
    reply_text: str = ""
    proposed_actions: list[ProposedAction] = field(default_factory=list)


# ---------------------------------------------------------------- العقود والنتائج
@dataclass
class ToolContract:
    name: str
    description: str
    permission: Optional[Permission] = None
    requires_approval: bool = False
    input_schema: dict = field(default_factory=dict)
    result_display: list[str] = field(default_factory=list)


@dataclass
class EvidenceArtifact:
    """دليل مستقل ينتجه الـ probe ليُحكم عليه من المدقق."""
    kind: str                    # snapshot | readback | receipt | document_identity
    description: str
    payload: dict = field(default_factory=dict)


@dataclass
class ToolResult:
    success: bool
    data: dict = field(default_factory=dict)
    error: Optional[str] = None
    evidence: list[EvidenceArtifact] = field(default_factory=list)


@dataclass
class VerificationVerdict:
    valid: bool
    checks: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    status: str = "pending"


@dataclass
class ExecutionRecord:
    job_id: str
    user_id: str
    action: ProposedAction
    status: str                    # verified | rejected | failed
    tool_result: Optional[ToolResult] = None
    verified: Optional[VerificationVerdict] = None
    approval_id: Optional[str] = None
    created_at: datetime = field(default_factory=utcnow)


@dataclass
class ApprovalRequest:
    approval_id: str
    action: ProposedAction
    user_id: str
    created_at: datetime = field(default_factory=utcnow)
    decision: Optional[str] = None


@dataclass
class ApprovalDecision:
    approval_id: str
    decision: str                  # approved | rejected
    decided_by: str
    note: str = ""


@dataclass
class AssistantResponse:
    reply: str
    agent: str = ""
    proposed_actions: list[ProposedAction] = field(default_factory=list)
    pending_approvals: list[ApprovalRequest] = field(default_factory=list)
    executions: list[ExecutionRecord] = field(default_factory=list)


# ---------------------------------------------------------------- الذاكرة
@dataclass
class MemoryEntry:
    id: str
    owner_id: str
    scope: str
    kind: str                      # personal | preference | task
    content: str
    source: str = "user"
    permanent: bool = False
    created_at: datetime = field(default_factory=utcnow)


# ---------------------------------------------------------------- سجل التدقيق
@dataclass
class LedgerEvent:
    seq: int
    kind: str
    actor: str
    payload: dict
    ts: str
    prev_hash: str
    hash: str


# ---------------------------------------------------------------- بيئة الوكيل
@dataclass
class AgentRuntime:
    """ما يُمرَّر لكل وكيل عند التشغيل — واجهة موحّدة للطبقات التحتية."""
    engine: Any = None
    guard: Any = None
    verifier: Any = None
    ledger: Any = None
    store: Any = None
    memory: Any = None
    router: Any = None
