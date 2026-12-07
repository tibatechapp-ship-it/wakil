"""مثال عملي: تدفق التكاملات والترجمة المتقدمة.

التشغيل:  python examples/translation_integration_flow_example.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.models import ApprovalDecision, AssistantMode, AssistantRequest, AttachmentRef
from core.runtime import build_runtime


def main():
    orch, deps = build_runtime()

    # (1) ترجمة عربية → فرنسية
    print("=== (1) ترجمة: عربية → فرنسية ===")
    tr_req = AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="ترجم العبارة التالية إلى الفرنسية: قررنا إطلاق النسخة التجريبية نهاية الشهر",
        mode=AssistantMode.EXECUTE,
    )
    tr_resp = orch.handle(tr_req)
    tr_rec = tr_resp.executions[0]
    print(f"الحالة: {tr_rec.status} | تحقق مستقل: {tr_rec.verified.valid if tr_rec.verified else '-'}")
    print("الترجمة:", tr_rec.tool_result.data["translated"])

    # (2) عرض حالة التكاملات
    print("\n=== (2) حالة التكاملات ===")
    st_resp = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="اعرض حالة التكاملات", mode=AssistantMode.EXECUTE,
    ))
    for svc, info in st_resp.executions[-1].tool_result.data["services"].items():
        print(f"- {svc}: {'متصل' if info['connected'] else 'غير متصل'}")

    # (3) بريد بالمحتوى المترجم (موافقة + تحقق)
    print("\n=== (3) إرسال بريد بالمحتوى المترجم ===")
    fr_text = tr_rec.tool_result.data["translated"]
    mail_resp = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message=f"أرسل بريداً إلى شركاء@example.com بعنوان Lancement bêta بمحتوى {fr_text}",
        mode=AssistantMode.EXECUTE,
    ))
    appr = mail_resp.pending_approvals[0]
    print("بانتظار موافقة:", appr.action.summary)
    deps["engine"].approve(ApprovalDecision(approval_id=appr.approval_id, decision="approved", decided_by="user_alice"))
    mail_rec = orch.execute_approved(appr.approval_id, "user_alice")
    print(f"الحالة: {mail_rec.status} | تحقق مستقل: {mail_rec.verified.valid if mail_rec.verified else '-'}")
    email = deps["store"].get_email(mail_rec.tool_result.data["email_id"])
    print(f"البريد: إلى {email['to']} | الموضوع: {email['subject']}")

    # (4) حدث تقويم بعنوان مترجم (موافقة + تحقق)
    print("\n=== (4) حدث تقويم بعنوان مترجم ===")
    ev_resp = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="أنشئ حدثاً: Lancement de la version bêta يوم الاثنين",
        mode=AssistantMode.EXECUTE,
    ))
    appr2 = ev_resp.pending_approvals[0]
    deps["engine"].approve(ApprovalDecision(approval_id=appr2.approval_id, decision="approved", decided_by="user_alice"))
    ev_rec = orch.execute_approved(appr2.approval_id, "user_alice")
    ev = deps["store"].get_event(ev_rec.tool_result.data["event_id"])
    print(f"الحدث: {ev['title']} — {ev['starts_at']}")

    # (5) بوابة صحة الخدمة: تعطيل التقويم → لا يُقترح إجراء
    print("\n=== (5) تعطيل التقويم → لا يُقترح إجراء ===")
    deps["store"].integrations["calendar"]["connected"] = False
    off_resp = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="أنشئ حدثاً: اجتماع", mode=AssistantMode.PREPARE,
    ))
    print("الرد:", off_resp.reply)
    print("إجراءات مقترحة:", len(off_resp.proposed_actions))
    deps["store"].integrations["calendar"]["connected"] = True

    ok, problems = deps["ledger"].verify_integrity()
    print(f"\n=== سجل التدقيق: سليم = {ok} ===")


if __name__ == "__main__":
    main()
