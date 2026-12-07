"""مثال عملي: تدفق التقارير والتحليلات المتقدمة.

التشغيل:  python examples/report_analytics_flow_example.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.models import AssistantMode, AssistantRequest, AttachmentRef
from core.runtime import build_runtime

SALES_CSV = """المنتج,المنطقة,المبيعات,الشهر
هاتف,صنعاء,120000,يناير
هاتف,عدن,80000,فبراير
لابتوب,صنعاء,200000,يناير
لابتوب,عدن,150000,فبراير
لوحي,صنعاء,60000,يناير
سماعات,عدن,20000,فبراير
"""


def main():
    orch, deps = build_runtime()
    att = AttachmentRef(id="doc_rep_sales", name="مبيعات.csv", mime_type="text/csv", size_bytes=len(SALES_CSV))
    deps["store"].register_attachment(att, content=SALES_CSV)

    # (1) تقرير منظم من الملف
    print("=== (1) تقرير منظم من المبيعات ===")
    r1 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="أعد تقريراً عن المبيعات", mode=AssistantMode.EXECUTE, attachments=[att],
    ))
    rec1 = r1.executions[-1]
    data1 = rec1.tool_result.data
    print(f"الحالة: {rec1.status} | الأقسام: {data1['sections_count']}")
    for s in data1["sections"]:
        print(f" - {s['title']}: {s['content'][:75]}")
    print("التوصيات:")
    for rcm in data1["recommendations"]:
        print(f"   • {rcm}")

    # (2) تحليلات متقدمة: اتجاه + توزيع + Top-N
    print("\n=== (2) تحليلات: اتجاه شهري + توزيع حسب المنطقة ===")
    r2 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="حلل اتجاه المبيعات شهرياً وتوزيعها حسب المنطقة",
        mode=AssistantMode.EXECUTE, attachments=[att],
    ))
    rec2 = r2.executions[-1]
    data2 = rec2.tool_result.data
    print(f"الحالة: {rec2.status} | المؤشرات: rows={data2['metrics']['rows']}, sum={data2['metrics']['sum']}")
    print("الاتجاه:", data2["trend"])
    print("التوزيع:", data2["distribution"])

    # (3) تقرير من المهام
    print("\n=== (3) تقرير من المهام ===")
    r3 = orch.handle(AssistantRequest(
        user_id="user_alice", conversation_id="conv_team",
        message="تقرير عن المهام", mode=AssistantMode.EXECUTE,
    ))
    rec3 = r3.executions[-1]
    for s in rec3.tool_result.data["sections"]:
        print(f" - {s['title']}: {s['content'][:70]}")

    # (4) رفض بوب
    print("\n=== (4) بوب يحاول توليد تقرير ===")
    r4 = orch.handle(AssistantRequest(
        user_id="user_bob", conversation_id="conv_team",
        message="أعد تقريراً عن المبيعات", mode=AssistantMode.EXECUTE, attachments=[att],
    ))
    rec4 = r4.executions[-1]
    print(f"الحالة: {rec4.status} | السبب: {rec4.tool_result.error if rec4.tool_result else ''}")

    ok, _problems = deps["ledger"].verify_integrity()
    print(f"\n=== سجل التدقيق: سليم = {ok} ===")


if __name__ == "__main__":
    main()
