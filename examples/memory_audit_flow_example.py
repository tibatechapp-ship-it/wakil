"""مثال عملي: تدفق الذاكرة والتدقيق (حفظ/استرجاع/حذف + كشف العبث).

التشغيل:  python examples/memory_audit_flow_example.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.models import ApprovalDecision, AssistantMode, AssistantRequest
from core.runtime import build_runtime


def main():
    orch, deps = build_runtime()

    q = lambda: orch.handle(AssistantRequest(  # noqa: E731
        user_id="user_alice", conversation_id="conv_team",
        message="ماذا تتذكر عني؟", mode=AssistantMode.ASSIST,
    ))

    print("=== (1) ماذا تتذكر عني؟ (فارغة) ===")
    print(q().reply)

    print("\n=== (2) تنفيذ الحفظ بموافقة ===")
    resp = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="في المستقبل أريد كل تقاريري بالعربية", mode=AssistantMode.EXECUTE,
    ))
    appr = resp.pending_approvals[0]
    print("بانتظار موافقة:", appr.action.summary)
    deps["engine"].approve(ApprovalDecision(approval_id=appr.approval_id, decision="approved", decided_by="user_alice"))
    rec = orch.execute_approved(appr.approval_id, "user_alice")
    print(f"الحالة: {rec.status} | تحقق مستقل: {rec.verified.valid if rec.verified else '-'}")

    print("\n=== (3) الاسترجاع بعد الحفظ ===")
    print(q().reply)

    print("\n=== (4) حذف التفضيل بموافقة ===")
    dresp = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="امسح التفضيل عن التقارير", mode=AssistantMode.EXECUTE,
    ))
    appr2 = dresp.pending_approvals[0]
    deps["engine"].approve(ApprovalDecision(approval_id=appr2.approval_id, decision="approved", decided_by="user_alice"))
    rec2 = orch.execute_approved(appr2.approval_id, "user_alice")
    print(f"الحالة: {rec2.status} | المحفوظ بعد الحذف:",
          deps["memory"].recall(owner_id="user_alice", kinds=["preference"]))

    print("\n=== (5) وكيل التدقيق يعرض سجل الأحداث ===")
    audit_resp = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="اعرض سجل التدقيق", mode=AssistantMode.ASSIST,
    ))
    print(audit_resp.reply[:500])

    print("\n=== (6) العبث بالسجل وكشفه ===")
    deps["ledger"].events[0].payload["tampered"] = True
    tamper_resp = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="تحقق من سلامة سجل التدقيق", mode=AssistantMode.ASSIST,
    ))
    tail = tamper_resp.reply.split("\n")
    for line in tail[-4:]:
        print(line)


if __name__ == "__main__":
    main()
