"""الاختبارات الشاملة من طرف إلى طرف — دورة الحياة الكاملة لكل وكيل.

كل اختبار يتحقق من: التوجيه الصحيح → السياسات → التنفيذ → التحقق المستقل → المخزن.
"""

from core.models import (
    ApprovalDecision,
    AssistantMode,
    AssistantRequest,
    AttachmentRef,
    ProposedAction,
)


def _execute(orch, deps, user_id, message, attachments=None, conversation_id="conv_team"):
    req = AssistantRequest(
        user_id=user_id,
        conversation_id=conversation_id,
        message=message,
        mode=AssistantMode.EXECUTE,
        attachments=attachments or [],
    )
    return orch.handle(req)


def _approve_and_execute(orch, deps, resp, user_id):
    appr = resp.pending_approvals[0]
    deps["engine"].approve(ApprovalDecision(
        approval_id=appr.approval_id, decision="approved", decided_by=user_id,
    ))
    return orch.execute_approved(appr.approval_id, user_id), appr


# ================================================================ النواة
def test_build_runtime_has_all_agents_and_tools(rt):
    _orch, deps = rt
    assert len(deps["agents"]) == 23
    assert len(deps["registry"]) == 34


def test_ledger_integrity_from_boot(rt):
    _, deps = rt
    ok, problems = deps["ledger"].verify_integrity()
    assert ok and not problems


def test_send_message_with_approval_flow(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "أرسل رسالة إلى الفريق: مرحبا")
    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    assert rec.verified.valid
    msgs = deps["store"].get_messages("conv_team")
    assert any("مرحبا" in m["text"] for m in msgs)


# ================================================================ المستندات
def test_document_agent_extracts_csv_table(rt):
    orch, deps = rt
    csv_content = "المهمة,المسؤول,الموعد\nصفحة الهبوط,بوب,2026-11-30\n"
    ref = AttachmentRef(id="doc_fixture", name="t.csv", mime_type="text/csv", size_bytes=len(csv_content))
    deps["store"].register_attachment(ref, content=csv_content)

    resp = _execute(orch, deps, "user_alice", "استخرج الجدول من الملف المرفق", [ref])
    assert resp.executions and resp.executions[-1].status == "verified"
    table = resp.executions[-1].tool_result.data["table"]
    assert table["rows"][0][0] == "صفحة الهبوط"


def test_verifier_detects_document_tampering(rt):
    _orch, deps = rt
    from execution.tools import DocumentAnalysisTool

    content = "المهمة,المسؤول\nتوثيق,كارول\n"
    ref = AttachmentRef(id="doc_tamper", name="t.csv", mime_type="text/csv", size_bytes=len(content))
    deps["store"].register_attachment(ref, content=content)

    tool = DocumentAnalysisTool(deps["store"])
    result = tool.execute({"document_ids": ["doc_tamper"], "operation": "extract"}, "user_alice")
    # عبث بالمحتوى بعد التنفيذ وقبل التحقق
    deps["store"].register_attachment(ref, content="المهمة,المسؤول\nعُدل,المحتوى\n")

    action = ProposedAction(tool="document_analysis",
                            args={"document_ids": ["doc_tamper"], "operation": "extract"})
    verdict = deps["verifier"].verify(action, result, tool.probe(action, "user_alice", result), tool.contract)
    assert not verdict.valid
    assert any("غير مطابقة" in r for r in verdict.reasons)


# ================================================================ البحث
def test_search_agent_quick_conversation_search(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "ابحث في المحادثة عن الإطلاق")
    rec = resp.executions[-1]
    assert rec.status == "verified"
    assert rec.tool_result.data["match_count"] >= 1


def test_search_agent_advanced_multi_source_with_author_filter(rt):
    orch, deps = rt
    csv_content = "المهمة,المسؤول\nصفحة الهبوط,بوب\nتوثيق المخاطر,كارول\n"
    ref = AttachmentRef(id="doc_plan", name="خطة_الإطلاق.csv", mime_type="text/csv", size_bytes=len(csv_content))
    deps["store"].register_attachment(ref, content=csv_content)

    resp = _execute(orch, deps, "user_alice",
                    "ابحث متقدم عن الإطلاق في المحادثة والملفات وقاعدة المعرفة من بوب", [ref])
    rec = resp.executions[-1]
    assert rec.status == "verified"
    assert rec.tool_result.data["results_count"] >= 1
    kinds = {r["kind"] for r in rec.tool_result.data["results"]}
    assert "conversation" in kinds
    for r in rec.tool_result.data["results"]:
        if r["kind"] == "conversation":
            assert r["author"] == "user_bob"


def test_search_agent_external_web_needs_approval(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "ابحث في الإنترنت عن التضخم")
    assert resp.pending_approvals
    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    assert rec.verified.valid


# ================================================================ البحث العميق
def test_research_agent_report_with_approval_and_evidence(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "ابحث عن التضخم في اليمن وأعدد تقريراً")
    assert resp.pending_approvals
    appr = resp.pending_approvals[0]
    assert appr.action.tool == "research_report"

    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    assert rec.verified.valid
    assert rec.tool_result.data["sections"]
    assert any(s["kind"] == "external" for s in rec.tool_result.data["sections"])


def test_research_agent_compare_mode_report(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "قارن بين المصادر حول التضخم في اليمن")
    assert resp.pending_approvals
    assert resp.pending_approvals[0].action.args.get("mode") == "compare"

    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    kinds = {s["kind"] for s in rec.tool_result.data["sections"]}
    assert "comparison" in kinds


# ================================================================ الترجمة
def test_translation_agent_executes_and_displays(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "ترجم مرحبا بالعالم إلى الإنجليزية")
    rec = resp.executions[-1]
    assert rec.status == "verified"
    assert rec.tool_result.data["translated"] == "hello world"
    assert "hello world" in (resp.reply or "")


def test_translation_french_demo_phrase(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice",
                    "ترجم العبارة التالية إلى الفرنسية: قررنا إطلاق النسخة التجريبية نهاية الشهر")
    rec = resp.executions[-1]
    assert rec.status == "verified"
    assert "Nous avons décidé" in rec.tool_result.data["translated"]


# ================================================================ التكاملات
def test_integration_agent_create_event_with_approval(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "أنشئ حدثاً: اجتماع التخطيط يوم الاثنين")
    assert resp.pending_approvals
    assert resp.pending_approvals[0].action.tool == "create_event"

    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    assert rec.verified.valid
    assert deps["store"].get_event(rec.tool_result.data["event_id"]) is not None


def test_calendar_gated_when_disconnected(rt):
    orch, deps = rt
    deps["store"].integrations["calendar"]["connected"] = False
    try:
        from core.models import AssistantMode, AssistantRequest
        req = AssistantRequest(
            user_id="user_alice", conversation_id="conv_team",
            message="أنشئ حدثاً: اجتماع", mode=AssistantMode.PREPARE,
        )
        resp = orch.handle(req)
        assert not resp.proposed_actions
        assert "غير متصلة" in (resp.reply or "")
    finally:
        deps["store"].integrations["calendar"]["connected"] = True


def test_integration_send_email_with_approval(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice",
                    "أرسل بريداً إلى بوب بعنوان تحديث المشروع بمحتوى اطلع على الخطة الجديدة")
    assert resp.pending_approvals
    assert resp.pending_approvals[0].action.tool == "send_email"

    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    email = deps["store"].get_email(rec.tool_result.data["email_id"])
    assert email["to"] == "bob@example.com"


def test_integration_send_email_denied_without_permission(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_bob", "أرسل بريداً إلى أليس بعنوان اختبار")
    assert resp.executions
    rec = resp.executions[-1]
    assert rec.status == "rejected"
    assert "email.send" in (rec.tool_result.error if rec.tool_result else "")


def test_integration_status_listing_tool(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "اعرض حالة التكاملات")
    rec = resp.executions[-1]
    assert rec.status == "verified"
    services = rec.tool_result.data["services"]
    assert "calendar" in services and "email" in services


def test_storage_upload_with_approval_and_verification(rt):
    orch, deps = rt
    csv = "المهمة,المسؤول\nX,Y\n"
    att = AttachmentRef(id="doc_up_test", name="t.csv", mime_type="text/csv", size_bytes=len(csv))
    deps["store"].register_attachment(att, content=csv)
    deps["store"].integrations["storage"]["connected"] = True

    resp = _execute(orch, deps, "user_alice", "ارفع الملف إلى التخزين", [att])
    assert resp.pending_approvals
    assert resp.pending_approvals[0].action.tool == "storage_upload"

    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    assert rec.verified.valid


def test_storage_upload_denied_without_permission(rt):
    orch, deps = rt
    csv = "a,b\n"
    att = AttachmentRef(id="doc_up_bob", name="t.csv", mime_type="text/csv", size_bytes=len(csv))
    deps["store"].register_attachment(att, content=csv)
    deps["store"].integrations["storage"]["connected"] = True

    resp = _execute(orch, deps, "user_bob", "ارفع الملف إلى التخزين", [att])
    rec = resp.executions[-1]
    assert rec.status == "rejected"
    assert "integration.write" in (rec.tool_result.error if rec.tool_result else "")


# ================================================================ السياسات والتحقق والتدقيق
def test_policy_agent_explains_denial_for_bob_email(rt):
    orch, _deps = rt
    from core.models import AssistantMode, AssistantRequest
    req = AssistantRequest(
        user_id="user_bob", conversation_id="conv_team",
        message="لماذا لا أستطيع إرسال بريد؟", mode=AssistantMode.ASSIST,
    )
    resp = orch.handle(req)
    assert resp.reply
    assert "send_email" in resp.reply
    assert "مرفوض" in resp.reply
    assert "email.send" in resp.reply


def test_policy_agent_reports_full_posture(rt):
    orch, _deps = rt
    from core.models import AssistantMode, AssistantRequest
    req = AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="اعرض سياسات الصلاحيات", mode=AssistantMode.ASSIST,
    )
    resp = orch.handle(req)
    assert "تقرير السياسات" in (resp.reply or "")
    assert "create_task" in resp.reply
    assert "send_email" in resp.reply


def test_verifier_agent_reports_records_and_integrity(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "أرسل بريداً إلى بوب بعنوان تحديث بمحتوى نص")
    _approve_and_execute(orch, deps, resp, "user_alice")

    from core.models import AssistantMode, AssistantRequest
    vq = AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="اعرض تقرير التحقق لإجراءاتي", mode=AssistantMode.ASSIST,
    )
    vr = orch.handle(vq)
    assert "send_email" in (vr.reply or "")
    assert "سليم" in vr.reply


def test_verifier_agent_reverify_still_valid(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "أرسل بريداً إلى بوب بعنوان تحديث بمحتوى نص")
    _approve_and_execute(orch, deps, resp, "user_alice")

    from core.models import AssistantMode, AssistantRequest
    vq = AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="أعد التحقق من الإجراءات", mode=AssistantMode.ASSIST,
    )
    vr = orch.handle(vq)
    assert "إعادة التحقق" in (vr.reply or "")
    assert "سليم" in vr.reply


def test_audit_agent_reports_events_and_integrity(rt):
    orch, _deps = rt
    from core.models import AssistantMode, AssistantRequest
    q = AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="اعرض سجل التدقيق", mode=AssistantMode.ASSIST,
    )
    resp = orch.handle(q)
    assert "سجل التدقيق" in (resp.reply or "")
    assert "سليم" in resp.reply


def test_audit_agent_detects_tamper(rt):
    orch, deps = rt
    deps["ledger"].append(kind="test.audit", actor="tester", payload={"step": 1})
    deps["ledger"].events[0].payload["tampered"] = True

    from core.models import AssistantMode, AssistantRequest
    q = AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="تحقق من سلامة سجل التدقيق", mode=AssistantMode.ASSIST,
    )
    resp = orch.handle(q)
    assert "مختل" in (resp.reply or "")
    assert "انقطاع" in resp.reply or "لا يطابق" in resp.reply


# ================================================================ الذاكرة
def test_memory_agent_saves_preference_with_approval(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "في المستقبل أريد كل تقاريري بالعربية")
    assert resp.pending_approvals
    assert resp.pending_approvals[0].action.tool == "save_memory"

    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    assert rec.verified.valid
    saved = deps["memory"].recall(owner_id="user_alice", kinds=["preference"])
    assert any(e.permanent and "تقارير" in e.content for e in saved)


def test_memory_agent_forget_with_approval(rt):
    orch, deps = rt
    deps["memory"].save_preference(owner_id="user_alice", scope="personal", content="عرض تجريبي")
    resp = _execute(orch, deps, "user_alice", "امسح ذاكرة عن عرض")
    assert resp.pending_approvals
    assert resp.pending_approvals[0].action.tool == "forget_memory"

    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    remaining = deps["memory"].recall(owner_id="user_alice", kinds=["preference"])
    assert not any("عرض تجريبي" in e.content for e in remaining)


def test_memory_recall_isolated_per_user(rt):
    orch, deps = rt
    deps["memory"].save_preference(owner_id="user_alice", scope="personal", content="تفضيل أليس الخاص")

    from core.models import AssistantMode, AssistantRequest
    req = AssistantRequest(
        user_id="user_bob", conversation_id="conv_team",
        message="ماذا تتذكر عني؟", mode=AssistantMode.ASSIST,
    )
    resp = orch.handle(req)
    assert "تفضيل أليس" not in (resp.reply or "")


# ================================================================ الاتصالات والإشعارات والتذكيرات
def test_communication_agent_sends_message_with_approval(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "راسل بوب: متابعة بخصوص اجتماع الغد، يرجى تأكيد الحضور")
    assert resp.pending_approvals
    assert resp.pending_approvals[0].action.tool == "send_message"

    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    assert rec.verified.valid
    last = deps["store"].get_messages("conv_team")[-1]
    assert "متابعة" in last["text"]


def test_notification_agent_create_with_approval(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "نبهني قبل اجتماع الغد بيوم")
    assert resp.pending_approvals
    assert resp.pending_approvals[0].action.tool == "send_notification"
    assert resp.pending_approvals[0].action.args["to_user_id"] == "user_alice"

    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    notif = deps["store"].get_notification(rec.tool_result.data["notification_id"])
    assert notif["to_user_id"] == "user_alice"
    assert notif["status"] == "unread"


def test_notification_agent_list_and_mark_read(rt):
    orch, deps = rt
    deps["store"].create_notification(to_user_id="user_alice", text="اجتماع الغد", sender_id="user_alice")

    resp = _execute(orch, deps, "user_alice", "اعرض إشعاراتي")
    rec = resp.executions[-1]
    assert rec.status == "verified"
    assert rec.tool_result.data["total"] >= 1

    nid = deps["store"].list_notifications("user_alice")[0]["id"]
    resp2 = _execute(orch, deps, "user_alice", f"علّم {nid} كمقروء")
    rec2 = resp2.executions[-1]
    assert rec2.status == "verified"
    assert deps["store"].get_notification(nid)["status"] == "read"


def test_notification_send_denied_without_permission(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_bob", "نبه أليس بشأن الاجتماع")
    assert resp.executions
    rec = resp.executions[-1]
    assert rec.status == "rejected"
    assert "notification.send" in (rec.tool_result.error if rec.tool_result else "")


def test_reminder_agent_create_and_list(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "ذكّرني باجتماع الغد صباحاً")
    rec = resp.executions[-1]
    assert rec.status == "verified"
    assert rec.tool_result.data["reminder_id"]

    reminders = deps["store"].list_reminders("user_alice")
    assert any(r["text"] == "باجتماع الغد صباحاً" for r in reminders)


def test_reminder_agent_dismiss(rt):
    orch, deps = rt
    deps["store"].create_reminder(user_id="user_alice", text="تذكير للتجربة", remind_at="")

    resp = _execute(orch, deps, "user_alice", "ألغِ التذكير")
    rec = resp.executions[-1]
    assert rec.status == "verified"
    assert rec.tool_result.data["status"] == "dismissed"

    active = deps["store"].list_reminders("user_alice", active_only=True)
    assert not active


def test_reminder_agent_isolated_between_users(rt):
    orch, deps = rt
    deps["store"].create_reminder(user_id="user_alice", text="سر خاص", remind_at="")

    resp = _execute(orch, deps, "user_bob", "اعرض تذكيراتي")
    rec = resp.executions[-1]
    assert rec.tool_result.data["total"] == 0
    assert all(r["user_id"] == "user_bob" for r in rec.tool_result.data["reminders"])


# ================================================================ البيانات ولوحات المعلومات
SALES_TEST_CSV = "المنتج,المنطقة,المبيعات\nهاتف,صنعاء,120000\nلابتوب,عدن,200000\n"


def test_data_agent_aggregate_stats(rt):
    orch, deps = rt
    att = AttachmentRef(id="doc_d_test", name="d.csv", mime_type="text/csv", size_bytes=len(SALES_TEST_CSV))
    deps["store"].register_attachment(att, content=SALES_TEST_CSV)

    resp = _execute(orch, deps, "user_alice", "احسب مجموع المبيعات", [att])
    rec = resp.executions[-1]
    assert rec.status == "verified"
    assert rec.tool_result.data["metric"] == "sum"
    assert rec.tool_result.data["overall"]["value"] == 320000.0


def test_data_agent_query_sorted(rt):
    orch, deps = rt
    att = AttachmentRef(id="doc_d_query", name="q.csv", mime_type="text/csv", size_bytes=len(SALES_TEST_CSV))
    deps["store"].register_attachment(att, content=SALES_TEST_CSV)

    resp = _execute(orch, deps, "user_alice", "استخرج أعلى المنتجات مبيعات", [att])
    rec = resp.executions[-1]
    assert rec.status == "verified"
    rows = rec.tool_result.data["rows"]
    assert rows[0][0] == "لابتوب"


def test_dashboard_agent_generates_from_attachment(rt):
    orch, deps = rt
    att = AttachmentRef(id="doc_d_dash", name="s.csv", mime_type="text/csv", size_bytes=len(SALES_TEST_CSV))
    deps["store"].register_attachment(att, content=SALES_TEST_CSV)

    resp = _execute(orch, deps, "user_alice", "أنشئ لوحة معلومات من بيانات المبيعات", [att])
    rec = resp.executions[-1]
    assert rec.status == "verified"
    data = rec.tool_result.data
    assert data["source"] == "attachment"
    assert data["kpis"][0]["label"] == "عدد السجلات"
    assert data["chart"]["labels"]


def test_dashboard_agent_from_tasks(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "لوحة معلومات لحالة المهام")
    rec = resp.executions[-1]
    assert rec.status == "verified"
    assert rec.tool_result.data["source"] == "tasks"
    assert rec.tool_result.data["kpis"][0]["label"] == "إجمالي المهام"


def test_data_denied_without_document_permission(rt):
    orch, deps = rt
    att = AttachmentRef(id="doc_d_bob", name="b.csv", mime_type="text/csv", size_bytes=len(SALES_TEST_CSV))
    deps["store"].register_attachment(att, content=SALES_TEST_CSV)

    resp = _execute(orch, deps, "user_bob", "احسب إحصائيات", [att])
    rec = resp.executions[-1]
    assert rec.status == "rejected"
    assert "document.read" in (rec.tool_result.error if rec.tool_result else "")


# ================================================================ الأرشيف
ARCHIVE_TEST_CSV = "المهمة,المسؤول\nX,Y\n"


def test_archive_agent_archive_with_approval(rt):
    orch, deps = rt
    att = AttachmentRef(id="doc_arc1", name="a.csv", mime_type="text/csv", size_bytes=len(ARCHIVE_TEST_CSV))
    deps["store"].register_attachment(att, content=ARCHIVE_TEST_CSV)

    resp = _execute(orch, deps, "user_alice", "أرشف الملف المرفق", [att])
    assert resp.pending_approvals
    assert resp.pending_approvals[0].action.tool == "archive_document"

    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    assert rec.verified.valid
    assert deps["store"].get_archive(rec.tool_result.data["archive_id"]) is not None
    assert deps["store"].get_attachment("doc_arc1") is None


def test_archive_agent_search(rt):
    orch, deps = rt
    att = AttachmentRef(id="doc_arc2", name="تقرير_الأرشيف.csv", mime_type="text/csv", size_bytes=len(ARCHIVE_TEST_CSV))
    deps["store"].register_attachment(att, content=ARCHIVE_TEST_CSV)
    deps["store"].archive_document(attachment_id=att.id, reason="تقرير الربع", archived_by="user_alice")

    resp = _execute(orch, deps, "user_alice", "ابحث في الأرشيف عن تقرير")
    rec = resp.executions[-1]
    assert rec.status == "verified"
    assert rec.tool_result.data["result_count"] >= 1


def test_archive_agent_restore_with_approval(rt):
    orch, deps = rt
    att = AttachmentRef(id="doc_arc3", name="r.csv", mime_type="text/csv", size_bytes=len(ARCHIVE_TEST_CSV))
    deps["store"].register_attachment(att, content=ARCHIVE_TEST_CSV)
    arc = deps["store"].archive_document(attachment_id=att.id, reason="استرجاع", archived_by="user_alice")

    resp = _execute(orch, deps, "user_alice", f"استرجع {arc['id']} من الأرشيف")
    assert resp.pending_approvals
    assert resp.pending_approvals[0].action.tool == "restore_document"

    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    assert deps["store"].get_attachment(rec.tool_result.data["attachment_id"]) is not None
    assert deps["store"].get_archive(arc["id"]) is None


def test_archive_manage_denied_without_permission(rt):
    orch, deps = rt
    att = AttachmentRef(id="doc_arc4", name="b.csv", mime_type="text/csv", size_bytes=len(ARCHIVE_TEST_CSV))
    deps["store"].register_attachment(att, content=ARCHIVE_TEST_CSV)

    resp = _execute(orch, deps, "user_bob", "أرشف الملف المرفق", [att])
    rec = resp.executions[-1]
    assert rec.status == "rejected"
    assert "archive.manage" in (rec.tool_result.error if rec.tool_result else "")


# ================================================================ التقارير والتحليلات
REPORT_SALES_CSV = "المنتج,المنطقة,المبيعات,الشهر\nهاتف,صنعاء,120000,يناير\nلابتوب,عدن,200000,فبراير\n"


def test_report_agent_from_attachment(rt):
    orch, deps = rt
    att = AttachmentRef(id="doc_rep1", name="s.csv", mime_type="text/csv", size_bytes=len(REPORT_SALES_CSV))
    deps["store"].register_attachment(att, content=REPORT_SALES_CSV)

    resp = _execute(orch, deps, "user_alice", "أعد تقريراً عن المبيعات", [att])
    rec = resp.executions[-1]
    assert rec.status == "verified"
    assert rec.tool_result.data["sections_count"] >= 2
    assert rec.tool_result.data["recommendations"]


def test_report_agent_from_tasks(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "تقرير عن المهام")
    rec = resp.executions[-1]
    assert rec.status == "verified"
    assert rec.tool_result.data["source"] == "tasks"
    assert rec.tool_result.data["sections"][0]["title"] == "نظرة عامة"


def test_analytics_agent_trend_and_distribution(rt):
    orch, deps = rt
    att = AttachmentRef(id="doc_an1", name="a.csv", mime_type="text/csv", size_bytes=len(REPORT_SALES_CSV))
    deps["store"].register_attachment(att, content=REPORT_SALES_CSV)

    resp = _execute(orch, deps, "user_alice", "حلل اتجاه المبيعات شهرياً وتوزيعها حسب المنطقة", [att])
    rec = resp.executions[-1]
    assert rec.status == "verified"
    data = rec.tool_result.data
    assert data["metrics"]["rows"] == 2
    assert len(data["trend"]) >= 1
    assert len(data["distribution"]) >= 1
    assert len(data["top_n"]) >= 1


def test_report_denied_without_document_permission(rt):
    orch, deps = rt
    att = AttachmentRef(id="doc_rep2", name="b.csv", mime_type="text/csv", size_bytes=len(REPORT_SALES_CSV))
    deps["store"].register_attachment(att, content=REPORT_SALES_CSV)

    resp = _execute(orch, deps, "user_bob", "أعد تقريراً عن المبيعات", [att])
    rec = resp.executions[-1]
    assert rec.status == "rejected"
    assert "document.read" in (rec.tool_result.error if rec.tool_result else "")


# ================================================================ التصدير والاستيراد
IMPORT_TEST_CSV = "المهمة,المسؤول,الموعد\nمهمة أ,أليس,2026-12-01\nمهمة ب,بوب,2026-12-02\n"


def test_export_agent_exports_tasks_to_json_with_approval(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "صدّر المهام إلى ملف json")
    assert resp.pending_approvals
    assert resp.pending_approvals[0].action.tool == "export_data"
    assert resp.pending_approvals[0].action.args["format"] == "json"

    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    assert rec.verified.valid
    exported = deps["store"].get_attachment(rec.tool_result.data["document_id"])
    assert exported["name"].endswith(".json")
    assert exported.get("source") == "export"
    assert rec.tool_result.data["rows"] == len(deps["store"].list_tasks())


def test_import_agent_imports_tasks_from_csv_with_approval(rt):
    orch, deps = rt
    att = AttachmentRef(id="doc_imp_t", name="imp.csv", mime_type="text/csv", size_bytes=len(IMPORT_TEST_CSV))
    deps["store"].register_attachment(att, content=IMPORT_TEST_CSV)

    resp = _execute(orch, deps, "user_alice", "استورد المهام من الملف المرفق", [att])
    assert resp.pending_approvals
    assert resp.pending_approvals[0].action.tool == "import_data"

    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    assert rec.tool_result.data["created"] == 2
    imported = [t for t in deps["store"].list_tasks() if t.get("description") == "مستورد من ملف"]
    assert len(imported) >= 2
    assert any(t["title"] == "مهمة أ" for t in imported)


def test_export_denied_without_document_permission(rt):
    orch, deps = rt
    resp = _execute(orch, deps, "user_bob", "صدّر المهام إلى ملف csv")
    assert resp.executions
    rec = resp.executions[-1]
    assert rec.status == "rejected"
    assert "document.read" in (rec.tool_result.error if rec.tool_result else "")


def test_import_requires_approval_and_verification(rt):
    orch, deps = rt
    att = AttachmentRef(id="doc_imp_v", name="v.csv", mime_type="text/csv", size_bytes=len(IMPORT_TEST_CSV))
    deps["store"].register_attachment(att, content=IMPORT_TEST_CSV)

    resp = _execute(orch, deps, "user_alice", "استورد المهام من الملف المرفق", [att])
    assert resp.pending_approvals

    appr = resp.pending_approvals[0]
    deps["engine"].approve(ApprovalDecision(
        approval_id=appr.approval_id, decision="approved", decided_by="user_alice",
    ))
    rec = orch.execute_approved(appr.approval_id, "user_alice")
    assert rec.status == "verified"
    assert rec.verified.checks


# ================================================================ المهام والتخطيط
def test_task_agent_prepare_mode_proposes_without_executing(rt):
    orch, _deps = rt
    from core.models import AssistantMode, AssistantRequest
    req = AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="أنشئ مهمة: توثيق المخاطر — المسؤول كارول — قبل نهاية الشهر",
        mode=AssistantMode.PREPARE,
    )
    resp = orch.handle(req)
    assert resp.reply
    assert len(resp.proposed_actions) == 1
    assert resp.proposed_actions[0].tool == "create_task"
    assert not resp.executions


def test_conversation_fallback(rt):
    orch, _deps = rt
    from core.models import AssistantMode, AssistantRequest
    req = AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="مرحبا، من أنت؟", mode=AssistantMode.ASSIST,
    )
    resp = orch.handle(req)
    assert resp.agent == "conversation"
    assert resp.reply


# ================================================================ v0.2.2 — تحصينات المراجعة
def test_rejected_approval_is_not_executed(rt):
    """قرار الرفض يحترم — كان التنفيذ يجري رغم الرفض الصريح."""
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "صدّر المهام إلى ملف csv")
    appr = resp.pending_approvals[0]
    deps["engine"].approve(ApprovalDecision(
        approval_id=appr.approval_id, decision="rejected", decided_by="user_alice",
    ))
    rec = orch.execute_approved(appr.approval_id, "user_alice")
    assert rec.status == "rejected"
    assert not any(a.get("source") == "export" for a in deps["store"].list_attachments())


def test_engine_execute_refuses_gated_tool_without_approval(rt):
    """بوابة الموافقة في المحرك نفسه — لا تجاوز باستدعاء مباشر."""
    _orch, deps = rt
    action = ProposedAction(tool="send_email", args={"to": "x@y.z", "subject": "s", "body": "b"})
    rec = deps["engine"].execute(action, "user_alice")
    assert rec.status == "rejected"
    assert not deps["store"].list_emails(sender_id="user_alice")


def test_approve_ignores_foreign_decider_and_bad_decision(rt):
    """الاعتماد من غير صاحب الطلب أو بقرار غير صالح يُتجاهل حتمياً."""
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "صدّر المهام إلى ملف csv")
    appr = resp.pending_approvals[0]
    out = deps["engine"].approve(ApprovalDecision(
        approval_id=appr.approval_id, decision="approved", decided_by="user_bob",
    ))
    assert out is None
    out2 = deps["engine"].approve(ApprovalDecision(
        approval_id=appr.approval_id, decision="maybe", decided_by="user_alice",
    ))
    assert out2 is None
    assert not any(a.get("source") == "export" for a in deps["store"].list_attachments())


def test_execute_approved_only_for_owner(rt):
    """التنفيذ المعتمد متاح لصاحب الطلب فقط."""
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "صدّر المهام إلى ملف csv")
    appr = resp.pending_approvals[0]
    deps["engine"].approve(ApprovalDecision(
        approval_id=appr.approval_id, decision="approved", decided_by="user_alice",
    ))
    rec = orch.execute_approved(appr.approval_id, "user_carol")
    assert rec.status == "rejected"
    assert not any(a.get("source") == "export" for a in deps["store"].list_attachments())


def test_audit_agent_requires_audit_read_permission(rt):
    orch, _deps = rt
    from core.models import AssistantMode, AssistantRequest
    resp = orch.handle(AssistantRequest(
        user_id="user_bob", conversation_id="conv_team",
        message="اعرض سجل التدقيق", mode=AssistantMode.ASSIST,
    ))
    assert "audit.read" in (resp.reply or "")


def test_audit_agent_masks_other_users_payloads(rt):
    """محتوى أحداث مستخدم آخر محجوب في عرض السجل حتى لمن يملك الصلاحية."""
    orch, deps = rt
    resp = _execute(orch, deps, "user_alice", "في المستقبل أريد كل تقاريري بالعربية")
    assert resp.pending_approvals

    from core.models import AssistantMode, AssistantRequest
    view = orch.handle(AssistantRequest(
        user_id="user_carol", conversation_id="conv_team",
        message="اعرض سجل التدقيق", mode=AssistantMode.ASSIST,
    ))
    assert "محجوب" in (view.reply or "")
    assert "تقاريري بالعربية" not in (view.reply or "")


def test_genesis_prev_hash_tampering_detected(rt):
    _, deps = rt
    deps["ledger"].events[0].prev_hash = "TAMPERED"
    ok, problems = deps["ledger"].verify_integrity()
    assert not ok
    assert any("انقطاع" in p for p in problems)


def test_alarms_request_lists_instead_of_garbage_create(rt):
    """«اعرض المنبهات» عرض — لا إنشاء تذكير بنص مشوّه؛ والقائمة الفارغة موثقة بدليل."""
    orch, deps = rt
    before = len(deps["store"].list_reminders("user_alice"))
    resp = _execute(orch, deps, "user_alice", "اعرض المنبهات")
    rec = resp.executions[-1]
    assert rec.action.tool == "list_reminders"
    assert rec.status == "verified"
    assert len(deps["store"].list_reminders("user_alice")) == before


def test_task_agent_updates_task_by_id_with_approval(rt):
    orch, deps = rt
    t = deps["store"].create_task(
        title="توثيق واجهة", description="", assignee_id="user_alice", creator_id="user_alice",
    )
    resp = _execute(orch, deps, "user_alice", f"أنجز {t['id']}")
    assert resp.pending_approvals
    assert resp.pending_approvals[0].action.args["task_id"] == t["id"]
    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    assert deps["store"].get_task(t["id"])["status"] == "done"


def test_task_agent_asks_for_id_when_unknown(rt):
    orch, _deps = rt
    from core.models import AssistantMode, AssistantRequest
    resp = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="أنجز المهمة", mode=AssistantMode.EXECUTE,
    ))
    assert not resp.proposed_actions
    assert not resp.executions
    assert "task_" in (resp.reply or "")


def test_import_json_list_of_dicts(rt):
    """استيراد JSON فعلي (قائمة كائنات) — كان يُفسَّر خطأً كـ CSV."""
    orch, deps = rt
    import json as _json
    content = _json.dumps([
        {"المهمة": "مهمة ج", "المسؤول": "أليس", "الموعد": "2026-12-15"},
        {"المهمة": "مهمة د", "المسؤول": "بوب", "الموعد": "2026-12-20"},
    ], ensure_ascii=False)
    ref = AttachmentRef(id="doc_imp_json", name="imp.json", mime_type="application/json", size_bytes=len(content))
    deps["store"].register_attachment(ref, content=content)

    resp = _execute(orch, deps, "user_alice", "استورد المهام من الملف المرفق", [ref])
    rec, _ = _approve_and_execute(orch, deps, resp, "user_alice")
    assert rec.status == "verified"
    assert rec.tool_result.data["created"] == 2


def test_notification_tool_probe_aligned_without_recipient(rt):
    """غياب to_user_id لا يكسر التحقق — الافتراضي موحّد بين execute و probe."""
    _, deps = rt
    from execution.tools import SendNotificationTool
    tool = SendNotificationTool(deps["store"])
    action = ProposedAction(tool="send_notification", args={"text": "تنبيه تجربة"})
    result = tool.execute(action.args, "user_alice")
    arts = tool.probe(action, "user_alice", result)
    verdict = deps["verifier"].verify(action, result, arts, tool.contract)
    assert verdict.valid
