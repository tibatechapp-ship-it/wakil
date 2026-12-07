"""مثال عملي: تدفق البحث والتحليل (مستندات + بحث عميق + ربط بالمهام).

التشغيل:  python examples/research_document_flow_example.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.models import ApprovalDecision, AssistantMode, AssistantRequest, AttachmentRef
from core.runtime import build_runtime


def main():
    orch, deps = build_runtime()
    store = deps["store"]

    csv_content = (
        "المهمة,المسؤول,الموعد\n"
        "صفحة الهبوط,بوب,2026-11-30\n"
        "اختبار جودة,أليس,2026-12-05\n"
        "توثيق المخاطر,كارول,2026-12-10\n"
    )
    store.register_attachment(
        AttachmentRef(id="doc_tasks", name="مهام_الفريق.csv", mime_type="text/csv", size_bytes=len(csv_content)),
        content=csv_content,
    )

    # (1) وكيل المستندات: استخراج الجدول
    doc_req = AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="استخرج بيانات الجدول من الملف المرفق",
        mode=AssistantMode.EXECUTE,
        attachments=[AttachmentRef(id="doc_tasks", name="مهام_الفريق.csv", mime_type="text/csv", size_bytes=len(csv_content))],
    )
    doc_resp = orch.handle(doc_req)
    rec = doc_resp.executions[0]
    print("=== (1) تحليل المستند (استخراج جدول) ===")
    print(f"الحالة: {rec.status} | تحقق مستقل: {rec.verified.valid if rec.verified else '-'}")
    table = rec.tool_result.data["table"]
    print("الأعمدة:", table["columns"])
    for row in table["rows"]:
        print("صف:", row)

    # (2) وكيل البحث: تقرير عن التضخم في اليمن
    research_req = AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="ابحث عن التضخم في اليمن وأعدد تقريراً بالمصادر",
        mode=AssistantMode.EXECUTE,
    )
    research_resp = orch.handle(research_req)
    print("\n=== (2) طلب البحث ===")
    appr = research_resp.pending_approvals[0]
    print("بانتظار موافقة:", appr.action.summary)

    deps["engine"].approve(ApprovalDecision(approval_id=appr.approval_id, decision="approved", decided_by="user_alice"))
    record = orch.execute_approved(appr.approval_id, "user_alice")
    print(f"الحالة: {record.status} | تحقق مستقل: {record.verified.valid if record.verified else '-'}")
    if record.verified:
        print("فحوصات التحقق:", "; ".join(record.verified.checks[:3]))

    report = record.tool_result.data
    print("\nالتقرير البحثي:")
    for sec in report["sections"]:
        print(f"- [ثقة {sec['confidence']}] ({sec['source']} | {sec['citation']}) {sec['claim'][:70]}")
    if report["uncertain_items"]:
        print("\nعناصر غير مؤكدة (تحتاج حسم):")
        for item in report["uncertain_items"]:
            print(f"  * {item['claim'][:70]}")

    # (3) الربط: استخراج مهام من نتائج التحليل
    print("\n=== (3) ربط التحليل بالمهام ===")
    task_req = AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="أنشئ مهمة: توثيق المخاطر — المسؤول كارول — قبل نهاية الشهر",
        mode=AssistantMode.PREPARE,
    )
    task_resp = orch.handle(task_req)
    print(task_resp.reply[:200])
    for a in task_resp.proposed_actions:
        print(" -", a.tool, dict(list(a.args.items())[:2]))

    # (4) سلامة سجل التدقيق
    ok, _problems = deps["ledger"].verify_integrity()
    print(f"\n=== سجل التدقيق: سليم = {ok} ===")


if __name__ == "__main__":
    main()
