"""بناء بيئة التشغيل الكاملة — نقطة التجميع النهائية للمنظومة.

يبني: المخزن + الذاكرة + سجل التدقيق + السجل + البوابة + المدقق +
المحرك + الموجّه + كل الوكلاء، مع بذرة بيانات للعرض والاختبار.
"""
from __future__ import annotations

from agents.audit import AuditAgent
from agents.analytics import AnalyticsAgent
from agents.archive import ArchiveAgent
from agents.communication import CommunicationAgent
from agents.conversation import ConversationAgent
from agents.dashboard import DashboardAgent
from agents.data import DataAgent
from agents.document import DocumentAgent
from agents.export import ExportAgent
from agents.import_agent import ImportAgent
from agents.integration import IntegrationAgent
from agents.memory import MemoryAgent
from agents.notification import NotificationAgent
from agents.planning import PlanningAgent
from agents.policy import PolicyAgent
from agents.reminder import ReminderAgent
from agents.report import ReportAgent
from agents.research import ResearchAgent
from agents.search import SearchAgent
from agents.task import TaskAgent
from agents.translation import TranslationAgent
from agents.verifier import VerifierAgent
from agents.writing import WritingAgent
from core.engine import ExecutionEngine
from core.ledger import AuditLedger
from core.memory import MemoryEngine
from core.models import Permission, UserIdentity
from core.orchestrator import Orchestrator
from core.policy import PolicyGuard
from core.router import AgentRouter
from agents.report import ReportAgent  # noqa: E402
from execution.store import AppStore
from execution.tools import ToolRegistry
from verification.verifier import IndependentVerifier

ALL_PERMISSIONS = set(Permission)


def build_runtime(seed: bool = True):
    """يبني المنظومة كاملة ويعيد (المنسق، قاموس الاعتماديات)."""
    store = AppStore()
    memory = MemoryEngine()
    ledger = AuditLedger()
    verifier = IndependentVerifier()

    registry = ToolRegistry(store, memory)
    guard = PolicyGuard(registry)

    users: dict[str, UserIdentity] = {
        "user_alice": UserIdentity(
            id="user_alice", name="أليس", permissions=set(ALL_PERMISSIONS),
        ),
        "user_bob": UserIdentity(
            id="user_bob", name="بوب",
            permissions={
                Permission.CONVERSATION_READ,
                Permission.CONVERSATION_WRITE,
                Permission.TASK_MANAGE,
                Permission.INTEGRATION_READ,
                Permission.ARCHIVE_READ,
                Permission.REMINDER_MANAGE,
                Permission.NOTIFICATION_READ,
            },
        ),
        "user_carol": UserIdentity(
            id="user_carol", name="كارول", permissions=set(ALL_PERMISSIONS),
        ),
    }

    engine = ExecutionEngine(registry, guard, verifier, ledger, users)

    agents = {
        "conversation": ConversationAgent(),
        "writing": WritingAgent(),
        "task": TaskAgent(),
        "planning": PlanningAgent(),
        "research": ResearchAgent(),
        "document": DocumentAgent(),
        "search": SearchAgent(),
        "translation": TranslationAgent(),
        "integration": IntegrationAgent(),
        "communication": CommunicationAgent(),
        "notification": NotificationAgent(),
        "reminder": ReminderAgent(),
        "memory": MemoryAgent(),
        "data": DataAgent(),
        "dashboard": DashboardAgent(),
        "report": ReportAgent(),
        "analytics": AnalyticsAgent(),
        "archive": ArchiveAgent(),
        "export": ExportAgent(),
        "import": ImportAgent(),
        "policy": PolicyAgent(),
        "verifier": VerifierAgent(),
        "audit": AuditAgent(),
    }
    router = AgentRouter(agents)
    orchestrator = Orchestrator(agents, engine, router, store, memory)

    if seed:
        _seed(store, ledger)

    deps = {
        "store": store,
        "memory": memory,
        "ledger": ledger,
        "verifier": verifier,
        "guard": guard,
        "engine": engine,
        "registry": registry,
        "router": router,
        "users": users,
        "agents": agents,
    }
    return orchestrator, deps


def _seed(store: AppStore, ledger: AuditLedger) -> None:
    """بذرة عرض: محادثة فريق + ثلاث مهام + حدث إقلاع للسجل."""
    ledger.append("system.boot", "system", {"framework": "wakil", "version": "0.2.0"})

    store.add_message("conv_team", "user_alice", "قررنا إطلاق النسخة التجريبية نهاية الشهر")
    store.add_message("conv_team", "user_bob", "سأجهز صفحة الهبوط قبل موعد الإطلاق")
    store.add_message("conv_team", "user_alice", "نحتاج توثيق المخاطر قبل الإطلاق")

    store.create_task(title="صفحة الهبوط", description="من مسودة الفريق",
                      assignee_id="user_bob", due_date="2026-11-30", creator_id="user_alice")
    store.create_task(title="اختبار جودة", description="اختبار شامل قبل الإطلاق",
                      assignee_id="user_alice", due_date="2026-12-05", creator_id="user_alice")
    store.create_task(title="توثيق المخاطر", description="قائمة مخاطر الإطلاق",
                      assignee_id="user_carol", due_date="2026-12-10", creator_id="user_alice")
