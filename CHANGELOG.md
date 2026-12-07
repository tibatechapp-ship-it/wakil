# سجل التغييرات — Changelog

جميع التغييرات الجوهرية تُوثَّق هنا وفق [Keep a Changelog](https://keepachangelog.com/).

## [0.2.0] — 2026-12-07

### Added — إطار كامل بإصدار أول مستقر
- **23 وكيلاً منفَّذاً**: conversation, writing, task, planning, research, document, search,
  translation, integration, communication, notification, reminder, memory, data, dashboard,
  report, analytics, archive, export, import, policy (تقريري), verifier (تقريري), audit (تقريري).
- **34 أداة بعقود** (`ToolContract`) + أدلة مستقلة (`probe`) لكل أداة.
- **الدورة الإلزامية**: PolicyGuard → Approval → Execution → IndependentVerifier → AuditLedger.
- **سجل تدقيق**: سلسلة SHA-256 + نقاط ارتكاز HMAC موقّعة + كشف عبث.
- **15 صلاحية دقيقة** + عزل كامل بين المستخدمين (ذاكرة/تذكيرات/إشعارات).
- **بوابة صحة الخدمات** في التكاملات: خدمة غير متصلة = لا إجراء مقترح أصلاً.
- **54 اختباراً من طرف إلى طرف** + 11 مثال تدفق عملي.
- **صفر اعتماديات تشغيل** — stdlib فقط.

### المعمارية المتعمدة
- وكلاء Policy/Verifier/Audit **تقريريون** (شفافية) — التطبيق الحتمي يبقى في الطبقات المستقلة.
- المخزن والذاكرة خلف واجهات مستقلة عن التخزين — استبدالها بـ PostgreSQL/Redis لا يغيّر العقود.

## [غير مخطط بعد — Roadmap]
- M0: طبقة استمرارية PostgreSQL/Redis خلف `AppStore` و`MemoryEngine`.
- M1: وكيل Scheduling/Workflow (اعتماديات زمنية بين المهام).
- M2: ربط بحث/ترجمة بمزودات حقيقية عبر `ModelGateway` مع `allow_external`.
- M3: واجهة REST + مصادقة حقيقية.
