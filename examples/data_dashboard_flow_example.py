"""مثال عملي: تدفق البيانات ولوحات المعلومات.

التشغيل:  python examples/data_dashboard_flow_example.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.models import AssistantMode, AssistantRequest, AttachmentRef
from core.runtime import build_runtime

SALES_CSV = """المنتج,المنطقة,المبيعات,الربح,الشهر
هاتف,صنعاء,120000,30000,يناير
هاتف,عدن,80000,20000,يناير
لابتوب,صنعاء,200000,60000,يناير
لابتوب,عدن,150000,45000,فبراير
لوحي,صنعاء,60000,15000,يناير
سماعات,عدن,20000,5000,فبراير
"""


def main():
    orch, deps = build_runtime()
    att = AttachmentRef(id="doc_sales", name="مبيعات.csv", mime_type="text/csv", size_bytes=len(SALES_CSV))
    deps["store"].register_attachment(att, content=SALES_CSV)

    # (1) إحصائيات
    print("=== (1) إحصائيات المبيعات ===")
    r1 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="احسب المتوسط والمجموع للمبيعات", mode=AssistantMode.EXECUTE, attachments=[att],
    ))
    rec1 = r1.executions[0]
    print(f"الحالة: {rec1.status} | تحقق مستقل: {rec1.verified.valid if rec1.verified else '-'}")
    print("القياس:", rec1.tool_result.data["metric"], "| النتيجة:", rec1.tool_result.data["overall"])

    # (2) استعلام مرتب
    print("\n=== (2) استعلام: أعلى المنتجات مبيعات ===")
    r2 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="استخرج أعلى المنتجات مبيعات", mode=AssistantMode.EXECUTE, attachments=[att],
    ))
    rec2 = r2.executions[0]
    print(f"الحالة: {rec2.status} | النتائج: {rec2.tool_result.data['result_count']}")
    for row in rec2.tool_result.data["rows"][:3]:
        print(f" - {row[0]} | {row[2]}")

    # (3) لوحة معلومات من الملف
    print("\n=== (3) لوحة معلومات من المبيعات ===")
    r3 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="أنشئ لوحة معلومات من بيانات المبيعات", mode=AssistantMode.EXECUTE, attachments=[att],
    ))
    rec3 = r3.executions[0]
    dash = rec3.tool_result.data
    print(f"الحالة: {rec3.status} | العنوان: {dash['title']} | الرسم: {dash['chart_type']}")
    for k in dash["kpis"]:
        print(f" - KPI: {k['label']} = {k['value']}")
    print("الرسم البياني:", list(zip(dash["chart"]["labels"], dash["chart"]["values"])))

    # (4) رفض بوب (بلا صلاحية document.read)
    print("\n=== (4) بوب يحاول تحليل البيانات ===")
    r5 = orch.handle(AssistantRequest(
        user_id="user_bob", conversation_id="conv_team",
        message="احسب إحصائيات المبيعات", mode=AssistantMode.EXECUTE, attachments=[att],
    ))
    rec5 = r5.executions[0]
    print(f"الحالة: {rec5.status} | السبب: {rec5.tool_result.error if rec5.tool_result else ''}")

    ok, _problems = deps["ledger"].verify_integrity()
    print(f"\n=== سجل التدقيق: سليم = {ok} ===")


if __name__ == "__main__":
    main()
