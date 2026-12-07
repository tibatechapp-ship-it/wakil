"""مثال عملي: تدفق البحث السريع والمتقدم والأرشفة.

التشغيل:  python examples/search_archive_flow_example.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.models import ApprovalDecision, AssistantMode, AssistantRequest, AttachmentRef
from core.runtime import build_runtime

DOC_CSV = "المهمة,المسؤول\nتوثيق المخاطر,كارول\nصفحة الهبوط,بوب\n"


def main():
    orch, deps = build_runtime()

    # (1) بحث سريع في المحادثة
    print("=== (1) بحث سريع في المحادثة ===")
    r1 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="ابحث في المحادثة عن الإطلاق", mode=AssistantMode.EXECUTE,
    ))
    rec1 = r1.executions[0]
    print(f"الحالة: {rec1.status} | النتائج: {rec1.tool_result.data['match_count']}")
    for m in rec1.tool_result.data["matches"][:2]:
        print(" -", m["author"], ":", m["text"][:60])

    # (2) بحث متقدم متعدد المصادر
    print("\n=== (2) بحث متقدم (محادثة + ملفات + قاعدة معرفة) ===")
    att0 = AttachmentRef(id="doc_plan", name="خطة_الإطلاق.csv", mime_type="text/csv", size_bytes=len(DOC_CSV))
    deps["store"].register_attachment(att0, content=DOC_CSV)
    r2 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="ابحث متقدم عن الإطلاق في المحادثة والملفات وقاعدة المعرفة من بوب",
        mode=AssistantMode.EXECUTE, attachments=[att0],
    ))
    rec2 = r2.executions[-1]
    print(f"الحالة: {rec2.status} | النتائج: {rec2.tool_result.data['results_count']}")
    for item in rec2.tool_result.data["results"][:4]:
        print(f" - [{item['score']}] ({item['kind']}) {item['text'][:55]}")

    # (3) أرشفة ملف (موافقة مرتبطة)
    print("\n=== (3) أرشفة الملف المرفق ===")
    att = AttachmentRef(id="doc_to_archive", name="تقرير_المخاطر.csv", mime_type="text/csv", size_bytes=len(DOC_CSV))
    deps["store"].register_attachment(att, content=DOC_CSV)
    r3 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="أرشف الملف المرفق مع ملاحظة: أرشيف الربع الرابع",
        mode=AssistantMode.EXECUTE, attachments=[att],
    ))
    appr = r3.pending_approvals[0]
    print("بانتظار موافقة:", appr.action.summary)
    deps["engine"].approve(ApprovalDecision(approval_id=appr.approval_id, decision="approved", decided_by="user_alice"))
    rec3 = orch.execute_approved(appr.approval_id, "user_alice")
    print(f"الحالة: {rec3.status} | المعرف في الأرشيف: {rec3.tool_result.data['archive_id']}")

    # (4) البحث في الأرشيف
    print("\n=== (4) البحث في الأرشيف عن «المخاطر» ===")
    r4 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="ابحث في الأرشيف عن المخاطر", mode=AssistantMode.EXECUTE,
    ))
    rec4 = r4.executions[0]
    print(f"الحالة: {rec4.status} | النتائج: {rec4.tool_result.data['result_count']}")
    for item in rec4.tool_result.data["results"][:3]:
        print(f" - [{item['score']}] {item['name']} — السبب: {item['reason']}")

    # (5) استرجاع الملف (موافقة مرتبطة)
    print("\n=== (5) استرجاع الملف من الأرشيف ===")
    archive_id = rec4.tool_result.data["results"][0]["archive_id"]
    r5 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message=f"استرجع {archive_id} من الأرشيف", mode=AssistantMode.EXECUTE,
    ))
    appr5 = r5.pending_approvals[0]
    deps["engine"].approve(ApprovalDecision(approval_id=appr5.approval_id, decision="approved", decided_by="user_alice"))
    rec5 = orch.execute_approved(appr5.approval_id, "user_alice")
    print(f"الحالة: {rec5.status} | الملف المستعاد: {rec5.tool_result.data['name']}")

    ok, _problems = deps["ledger"].verify_integrity()
    print(f"\n=== سجل التدقيق: سليم = {ok} ===")


if __name__ == "__main__":
    main()
