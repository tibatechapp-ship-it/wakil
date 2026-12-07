"""مثال عملي: تدفق التصدير والاستيراد.

التشغيل:  python examples/export_import_flow_example.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.models import ApprovalDecision, AssistantMode, AssistantRequest, AttachmentRef
from core.runtime import build_runtime

IMPORT_CSV = (
    "المهمة,المسؤول,الموعد\n"
    "صفحة الهبوط الجديدة,بوب,2026-11-30\n"
    "مراجعة أمنية,أليس,2026-12-05\n"
)


def main():
    orch, deps = build_runtime()

    # (1) استيراد مهام من CSV (موافقة مرتبطة)
    print("=== (1) استيراد مهام من CSV ===")
    att = AttachmentRef(id="doc_imp", name="مهام_جديدة.csv", mime_type="text/csv", size_bytes=len(IMPORT_CSV))
    deps["store"].register_attachment(att, content=IMPORT_CSV)
    r1 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="استورد المهام من الملف المرفق", mode=AssistantMode.EXECUTE, attachments=[att],
    ))
    appr1 = r1.pending_approvals[0]
    print("بانتظار موافقة:", appr1.action.summary)
    deps["engine"].approve(ApprovalDecision(approval_id=appr1.approval_id, decision="approved", decided_by="user_alice"))
    rec1 = orch.execute_approved(appr1.approval_id, "user_alice")
    print(f"الحالة: {rec1.status} | تحقق مستقل: {rec1.verified.valid if rec1.verified else '-'}")
    print("السجلات المنشأة:", rec1.tool_result.data["created"])

    # (2) تصدير المهام إلى JSON (موافقة مرتبطة)
    print("\n=== (2) تصدير المهام إلى JSON ===")
    r2 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="صدّر المهام إلى ملف json", mode=AssistantMode.EXECUTE,
    ))
    appr2 = r2.pending_approvals[0]
    deps["engine"].approve(ApprovalDecision(approval_id=appr2.approval_id, decision="approved", decided_by="user_alice"))
    rec2 = orch.execute_approved(appr2.approval_id, "user_alice")
    exported = deps["store"].get_attachment(rec2.tool_result.data["document_id"])
    print(f"الحالة: {rec2.status} | الملف: {exported['name']} | الصفوف: {rec2.tool_result.data['rows']}")
    print("أول 120 حرف:", (exported["content"] or "")[:120].replace("\n", " "))

    # (3) تصدير إلى CSV
    print("\n=== (3) تصدير المهام إلى CSV ===")
    r3 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="صدّر المهام إلى ملف csv", mode=AssistantMode.EXECUTE,
    ))
    appr3 = r3.pending_approvals[0]
    deps["engine"].approve(ApprovalDecision(approval_id=appr3.approval_id, decision="approved", decided_by="user_alice"))
    rec3 = orch.execute_approved(appr3.approval_id, "user_alice")
    exported3 = deps["store"].get_attachment(rec3.tool_result.data["document_id"])
    print(f"الحالة: {rec3.status} | السطر الأول: {(exported3['content'] or '').splitlines()[0]}")

    # (4) رفض بوب التصدير
    print("\n=== (4) بوب يحاول التصدير ===")
    r4 = orch.handle(AssistantRequest(
        user_id="user_bob", conversation_id="conv_team",
        message="صدّر المهام إلى ملف csv", mode=AssistantMode.EXECUTE,
    ))
    rec4 = r4.executions[0]
    print(f"الحالة: {rec4.status} | السبب: {rec4.tool_result.error if rec4.tool_result else ''}")

    ok, _problems = deps["ledger"].verify_integrity()
    print(f"\n=== سجل التدقيق: سليم = {ok} ===")


if __name__ == "__main__":
    main()
