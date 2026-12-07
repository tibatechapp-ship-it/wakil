<div align="center">

<img src="docs/wakil-logo.svg" width="120" alt="Wakil" />

# Wakil · وَكيل

**إطار الوكلاء المحكومين — وكلاء يُحاسَبون، لا يُخيَّلون.**
*Governed Multi-Agent Framework — agents that are accountable, not imagined.*

[![CI](https://github.com/tibatechapp-ship-it/wakil/actions/workflows/ci.yml/badge.svg)](https://github.com/tibatechapp-ship-it/wakil/actions/workflows/ci.yml)
[![Tests](https://img.shields.io/badge/Tests-66%2F66_passing-5EEAD4?labelColor=0F766E)](tests/)
[![Python](https://img.shields.io/badge/Python-3.10%20%7C%203.11%20%7C%203.12-0D9488?logo=python&logoColor=white)](pyproject.toml)
[![Deps](https://img.shields.io/badge/Runtime_deps-Zero-042F2E)](pyproject.toml)
[![License](https://img.shields.io/badge/License-MIT-0D9488)](LICENSE)
[![i18n](https://img.shields.io/badge/UI-العربية_أولاً-5EEAD4?labelColor=0F766E)](#--الوكيلون-الثلاثة-والعشرون)

</div>

---

<div dir="rtl">

## لماذا Wakil؟

معظم أطر الوكلاء تسأل: *«ماذا يستطيع الوكيل أن يفعل؟»*
**Wakil** يسأل: *«ماذا يُسمح له؟ ومن اعتمد؟ وما الدليل؟ وكيف نتأكد لاحقاً؟»*

كل إجراء في المنظومة يمر إجبارياً عبر دورة واحدة لا استثناء فيها:

```mermaid
flowchart LR
    A[الوكيل يقترح] --> B[بوابة السياسات\nPolicyGuard]
    B -- مرفوض --> X[✗ رفض حتمي]
    B -- مسموح --> C{يتطلب موافقة؟}
    C -- نعم --> D[موافقة مرتبطة\nبالهدف والمستلم]
    C -- لا --> E[التنفيذ\nExecutionEngine]
    D -- اعتماد --> E
    E --> F[أدلة مستقلة\nprobe: لقطات·قراءة عكسية·بصمات]
    F --> G[المدقق المستقل\nIndependentVerifier]
    G -- غير مُثبت --> Y[⚠ فشل التحقق]
    G -- مُثبت --> H[✓ verified]
    E & H & X --> I[سجل التدقيق\nAuditLedger: سلسلة هاش + ارتكازات HMAC]
```

**لا أداة تثق بنفسها** — كل نتيجة تُحكَم عليها بأدلة تُعاد قراءتها من المخزن،
ولا سجل يُعدَّل صامتاً — كل حدث في سلسلة تشفيرية يكشف العبث.

</div>

---

## ✨ المزايا

| | الميزة | التفاصيل |
|--|--------|----------|
| 🛡️ | **سياسات حتمية** | 15 صلاحية دقيقة (`conversation.write` … `archive.manage`) — الرفض قواعدي لا «قرار نموذج» |
| ✍️ | **موافقات مرتبطة** | الإجراءات الخارجية (بريد/تقويم/تخزين/بحث/ذاكرة) تتطلب موافقة مرتبطة بالفعل والهدف والمحتوى |
| 🔍 | **تحقق مستقل** | كل أداة تُنتج أدلة (`probe`) — بصمات مستندات، لقطات محادثة، قراءات عكسية من المخزن، إيصالات |
| 📜 | **تدقيق مختل-break** | سلسلة SHA-256 + نقاط ارتكاز HMAC موقّعة — العبث يُكشف فوراً |
| 🔐 | **عزل كامل** | الذاكرة والتذكيرات والإشعارات معزولة بـ `owner_id` إلزامي — لا تسريب بين المستخدمين |
| 🩺 | **بوابة صحة الخدمات** | خدمة غير متصلة = لا يُقترح إجراء أصلاً — دفاع في العمق فوق بوابة السياسات |
| 🧭 | **توجيه حتمي** | 23 وكيل بقواعد أولوية مدروسة — «ذكّرني» ذاكرة، «نبه بوب» إشعارات، «أعدد تقريراً» بحث عميق |
| 🌍 | **عربي أولاً** | كل الردود والرسائل والأمثلة بالعربية أصلاً — ليس ترجمة لاحقة |
| 📦 | **صفر اعتماديات** | stdlib فقط — `pip install -e .` بلا أي سحب للحزمة |

<div dir="rtl">

## الوكلاء الثلاثة والعشرون

| الفئة | الوكلاء |
|-------|---------|
| **تشغيليون** | محادثة · كتابة · مهام · تخطيط · بحث عميق · مستندات · بحث سريع/متقدم · ترجمة (6 لغات) · تكاملات · اتصالات · إشعارات · تذكيرات · ذاكرة · بيانات · لوحات معلومات · تقارير · تحليلات · أرشفة · تصدير · استيراد |
| **تقريريون (قراءة فقط)** | سياسات (شرح الرفض والصلاحيات) · مدقق (الأدلة وإعادة التحقق) · تدقيق (السجل وسلامة السلسلة) |

> **فلسفة معمارية**: وكلاء Policy/Verifier/Audit **لا ينفّذون شيئاً** — هم نوافذ شفافية
> فوق الطبقات الحتمية (`PolicyGuard` / `IndependentVerifier` / `AuditLedger`)، فالقرارات
> قابلة للشرح دون إضعاف الحماية.

</div>

## 🚀 البدء السريع

```bash
git clone https://github.com/tibatechapp-ship-it/wakil.git && cd wakil
pip install -e ".[dev]"

pytest                                        # 66/66 ✓
python examples/policy_verification_flow_example.py
```

<div dir="rtl">

### أمثلة جاهزة (كلها تعمل)

| المثال | ما يوضحه |
|--------|----------|
| `research_document_flow_example` | استخراج جدول CSV ← تقرير بحثي بموافقة ← ربط بمهام |
| `translation_integration_flow_example` | ترجمة ← بريد بالمحتوى المترجم ← حدث تقويم ← بوابة صحة الخدمة |
| `policy_verification_flow_example` | تنفيذ مصرح ← رفض بوب ← شرح سبب الرفض ← تقرير الأدلة |
| `memory_audit_flow_example` | حفظ تفضيل ← استرجاع ← حذف ← **كشف عبث في سجل التدقيق** |
| `search_archive_flow_example` | بحث سريع ← متقدم متعدد المصادر ← أرشفة ← استرجاع |
| `data_dashboard_flow_example` | إحصائيات ← استعلام مرتب ← لوحة KPIs ← عزل بوب |
| `report_analytics_flow_example` | تقرير بأقسام وتوصيات ← اتجاه زمني وتوزيع وTop-N |
| `export_import_flow_example` | استيراد CSV ← تصدير JSON/CSV ← فحص المحتوى |
| `communication_notification_flow_example` | رسالة بنية «متابعة» ← تذكير شخصي ← إشعار بيني ← عزل الصلاحيات |

### استخدام برمجي (5 أسطر)

```python
from core.models import ApprovalDecision, AssistantMode, AssistantRequest
from core.runtime import build_runtime

orch, deps = build_runtime()

# ترجمة: تنفيذ فوري بلا موافقة (معالجة محلية)
resp = orch.handle(AssistantRequest(
    user_id="user_alice", conversation_id="conv_team",
    message="ترجم مرحبا بالعالم إلى الإنجليزية", mode=AssistantMode.EXECUTE,
))
print(resp.executions[-1].tool_result.data["translated"])   # hello world

# بريد: موافقة مرتبطة ثم تنفيذ ثم تحقق مستقل
resp = orch.handle(AssistantRequest(
    user_id="user_alice", conversation_id="conv_team",
    message="أرسل بريداً إلى بوب بعنوان تحديث بمحتوى الخطة جاهزة",
    mode=AssistantMode.EXECUTE,
))
appr = resp.pending_approvals[0]
deps["engine"].approve(ApprovalDecision(
    approval_id=appr.approval_id, decision="approved", decided_by="user_alice"))
rec = orch.execute_approved(appr.approval_id, "user_alice")
print(rec.status, rec.verified.valid)                        # verified True

# ومحاولة مستخدم بلا صلاحية تُرفض حتمياً قبل أي تنفيذ:
# rec.status == "rejected" و rec.tool_result.error == "صلاحية ناقصة: email.send"
```

</div>

## 🏗️ البنية

```
wakil/
├── core/                  ← النواة
│   ├── models.py          ← كل الكيانات (dataclasses، صفر اعتماديات)
│   ├── policy.py          ← PolicyGuard: الفحص الحتمي الإلزامي
│   ├── engine.py          ← ExecutionEngine: الحارس الوحيد لأي أداة
│   ├── orchestrator.py    ← واجهة الدخول: توجيه + دورة الحياة
│   ├── router.py          ← AgentRouter: 23 وكيلاً بأولويات مدروسة
│   ├── ledger.py          ← AuditLedger: سلسلة هاش + ارتكازات HMAC
│   ├── memory.py          ← MemoryEngine: ذاكرة معزولة بكل مستخدم
│   └── runtime.py         ← build_runtime: نقطة التجميع
├── agents/                ← 23 وكيلاً + كاتالوج + known_users (مرجع واحد)
├── execution/
│   ├── tools.py           ← 34 أداة بعقود + probe لكل أداة
│   └── store.py           ← AppStore: مصدر الحقيقة (RLock آمن خيطياً)
├── verification/
│   └── verifier.py        ← IndependentVerifier: حكم بالأدلة
├── tests/                 ← 66 اختباراً من طرف إلى طرف
├── examples/              ← 9 أمثلة تعمل فعلاً
└── docs/                  ← ARCHITECTURE · RESEARCH (بحث عالمي) · ROADMAP (الاستمرارية ثم الجدولة)
```

<div dir="rtl">

## 🧪 نموذج الاختبار — ما الذي يُثبت؟

الـ 66 اختباراً لا تكتفي بـ «نجح» — كل واحد يتحقق من الدورة كاملة:

- **الرفض الحتمي**: بوب (بلا صلاحيات) يُرفض في: البريد، الإشعارات، الأرشفة، التخزين، البيانات، التقارير، التصدير — قبل أي تنفيذ.
- **التحقق المستقل**: إذا عُدِّل ملف بعد التحليل وقبل التحقق → بصمته لا تطابق → التقرير يُرفض (`test_verifier_detects_document_tampering`).
- **كشف العبث**: تعديل أي حدث في السجل — حتى ارتكاز البداية — → «الهاش لا يطابق المحتوى» فوراً (`test_audit_agent_detects_tamper`، `test_genesis_prev_hash_tampering_detected`).
- **العزل**: ذاكرة أليس لا تظهر عند بوب، وتذكيراته لا تُرى، وإشعاراته ملكه، وسجل التدقيق محمي بـ `audit.read` ومحتوى أحداث الآخرين محجوب (`test_audit_agent_masks_other_users_payloads`).
- **بوابة الموافقة الحتمية**: رفض صريح يمنع التنفيذ، والمحرك يرفض أدوات `requires_approval` بلا موافقة حتى بالاستدعاء المباشر، والاعتماد من غير صاحب الطلب يُتجاهل (`test_rejected_approval_is_not_executed` وغيرها).
- **بوابة الصحة**: تعطيل التقويم → لا يُقترح إجراء أصلاً (`test_calendar_gated_when_disconnected`).

</div>

## 🗺️ خريطة الطريق

| المرحلة | المحتوى | الحالة |
|---------|---------|--------|
| **v0.2.2** | مراجعة أمنية شاملة: بوابة موافقة حتمية بالمحرك + حماية سجل التدقيق + 12 اختبار تحصين (66) | ✅ هذا الإصدار |
| **v0.2** | الإطار الكامل: 23 وكيلاً · 34 أداة · دورة الحياة | ✅ |
| **M0** | طبقة استمرارية **PostgreSQL/Redis** خلف `AppStore` و`MemoryEngine` — نفس الواجهة، تخزين حقيقي | ⏳ التالية (الأساس لكل شيء) |
| **M1** | وكيل **Scheduling/Workflow**: اعتماديات زمنية بين المهام، جداول، تشغيل مؤجل | ⏳ |
| **M2** | ربط البحث/الترجمة بمزودات حقيقية عبر `ModelGateway` مع `allow_external` | ⏳ |
| **M3** | واجهة REST + مصادقة حقيقية + متصفح موافقات | ⏳ |

<div dir="rtl">

> **الترتيب مقصود**: الاستمرارية (M0) قبل الجدولة (M1) — لأن التذكيرات والاعتماديات
> الزمنية بلا تخزين دائم هي وعود تُنسى عند إعادة التشغيل.
> التفصيل الكامل في [docs/ROADMAP.md](docs/ROADMAP.md)، وخريطة المنافسين العالمية
> وخطة الوصول إلى الصدارة في [docs/RESEARCH.md](docs/RESEARCH.md).

</div>

## 🤝 المساهمة

اقرأ [CONTRIBUTING.md](CONTRIBUTING.md) — القاعدة الذهبية: **لا وكيل ينفّذ مباشرة**،
وكل أداة جديدة تحتاج عقداً + أدلة + اختبارات. الأمان في [SECURITY.md](SECURITY.md).

## الترخيص

[MIT](LICENSE) © 2026 TibaTech — tibatechapp-ship-it

---

<div dir="rtl" align="center">

**وَكيل — وكلاء يُحاسَبون، لا يُخيَّلون.**

</div>
