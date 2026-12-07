"""مثال عملي: تدفق الاتصالات والإشعارات والتذكيرات.

التشغيل:  python examples/communication_notification_flow_example.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.models import ApprovalDecision, AssistantMode, AssistantRequest
from core.runtime import build_runtime


def main():
    orch, deps = build_runtime()

    # (1) اتصال داخلي: رسالة متابعة إلى بوب (موافقة مرتبطة)
    print("=== (1) اتصال داخلي: أليس → بوب (متابعة) ===")
    com_resp = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="راسل بوب: متابعة بخصوص اجتماع الغد، يرجى تأكيد الحضور",
        mode=AssistantMode.EXECUTE,
    ))
    appr = com_resp.pending_approvals[0]
    print("بانتظار موافقة:", appr.action.summary)
    print("المسودة:", com_resp.reply.split("\n")[1][:80])
    deps["engine"].approve(ApprovalDecision(approval_id=appr.approval_id, decision="approved", decided_by="user_alice"))
    com_rec = orch.execute_approved(appr.approval_id, "user_alice")
    print(f"الحالة: {com_rec.status} | تحقق مستقل: {com_rec.verified.valid if com_rec.verified else '-'}")

    # (2) تذكير شخصي (بلا موافقة — يخص المستخدم نفسه)
    print("\n=== (2) تذكير شخصي ===")
    r1 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="ذكّرني بمراجعة الخطة قبل الاجتماع", mode=AssistantMode.EXECUTE,
    ))
    rec1 = r1.executions[-1]
    print(f"الحالة: {rec1.status} | التذكير: {deps['store'].get_reminder(rec1.tool_result.data['reminder_id'])['text']}")

    # (3) إشعار إلى بوب (موافقة مرتبطة — إشعار بيني)
    print("\n=== (3) إشعار إلى بوب ===")
    r2 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="نبه بوب بأن اجتماع الغد أُلغي", mode=AssistantMode.EXECUTE,
    ))
    appr2 = r2.pending_approvals[0]
    print("بانتظار موافقة:", appr2.action.summary)
    deps["engine"].approve(ApprovalDecision(approval_id=appr2.approval_id, decision="approved", decided_by="user_alice"))
    rec2 = orch.execute_approved(appr2.approval_id, "user_alice")
    notif = deps["store"].get_notification(rec2.tool_result.data["notification_id"])
    print(f"الحالة: {rec2.status} | الإشعار: {notif['text']} (المستلم: {notif['to_user_id']})")

    # (4) إشعارات بوب
    print("\n=== (4) إشعارات بوب ===")
    r3 = orch.handle(AssistantRequest(
        user_id="user_bob", conversation_id="conv_team",
        message="اعرض إشعاراتي", mode=AssistantMode.EXECUTE,
    ))
    rec3 = r3.executions[-1]
    for n in rec3.tool_result.data["notifications"]:
        print(f" - [{n['status']}] {n['text']} (من {n['sender_id']})")

    # (5) بوب يحاول إرسال إشعار (بلا صلاحية notification.send)
    print("\n=== (5) بوب يحاول إرسال إشعار ===")
    r4 = orch.handle(AssistantRequest(
        user_id="user_bob", conversation_id="conv_team",
        message="نبه أليس بشأن الاجتماع", mode=AssistantMode.EXECUTE,
    ))
    rec4 = r4.executions[0]
    print(f"الحالة: {rec4.status} | السبب: {rec4.tool_result.error if rec4.tool_result else ''}")

    ok, _problems = deps["ledger"].verify_integrity()
    print(f"\n=== سجل التدقيق: سليم = {ok} ===")


if __name__ == "__main__":
    main()
