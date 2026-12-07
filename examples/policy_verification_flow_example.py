"""مثال عملي: تدفق السياسات والتحقق (شفافية كاملة للقرارات).

التشغيل:  python examples/policy_verification_flow_example.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.models import ApprovalDecision, AssistantMode, AssistantRequest
from core.runtime import build_runtime


def main():
    orch, deps = build_runtime()

    # (1) تنفيذ مصرح: أليس ترسل بريداً (موافقة + تحقق مستقل)
    print("=== (1) تنفيذ مصرح: إرسال بريد من أليس ===")
    resp = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="أرسل بريداً إلى بوب بعنوان تحديث بمحتوى نص الاختبار",
        mode=AssistantMode.EXECUTE,
    ))
    appr = resp.pending_approvals[0]
    deps["engine"].approve(ApprovalDecision(approval_id=appr.approval_id, decision="approved", decided_by="user_alice"))
    rec = orch.execute_approved(appr.approval_id, "user_alice")
    print(f"الحالة: {rec.status} | تحقق مستقل: {rec.verified.valid if rec.verified else '-'}")

    # (2) محاولة غير مصرح بها: بوب يحاول إرسال بريد
    print("\n=== (2) محاولة غير مصرح بها: بريد من بوب ===")
    resp_bob = orch.handle(AssistantRequest(
        user_id="user_bob", conversation_id="conv_team",
        message="أرسل بريداً إلى أليس بعنوان اختبار",
        mode=AssistantMode.EXECUTE,
    ))
    rec_bob = resp_bob.executions[0]
    print(f"الحالة: {rec_bob.status} | السبب: {rec_bob.tool_result.error if rec_bob.tool_result else ''}")

    # (3) وكيل السياسات: شرح سبب الرفض
    print("\n=== (3) وكيل السياسات: لماذا رُفض بريد بوب؟ ===")
    why = orch.handle(AssistantRequest(
        user_id="user_bob", conversation_id="conv_team",
        message="لماذا لا أستطيع إرسال بريد؟", mode=AssistantMode.ASSIST,
    ))
    print(why.reply)

    # (4) وكيل المدقق: تقرير التحقق لأليس
    print("\n=== (4) وكيل المدقق: تقرير التحقق لأليس ===")
    v_resp = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="اعرض تقرير التحقق لإجراءاتي", mode=AssistantMode.ASSIST,
    ))
    print(v_resp.reply[:600])

    ok, _problems = deps["ledger"].verify_integrity()
    print(f"\n=== سجل التدقيق: سليم = {ok} ===")


if __name__ == "__main__":
    main()
