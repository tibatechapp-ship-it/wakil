"""كاتالوج الوكلاء — مرجع واحد لما هو مُنفَّذ وما هو مخطط."""
from __future__ import annotations

AGENTS_CATALOG: list[dict] = [
    {"name": "conversation", "kind": "implemented", "description": "المحادثة العامة والردود الافتراضية"},
    {"name": "writing", "kind": "implemented", "description": "الكتابة وإعادة الصياغة والنبرة"},
    {"name": "task", "kind": "implemented", "description": "إنشاء وتحديث المهام وإسنادها"},
    {"name": "planning", "kind": "implemented", "description": "التخطيط وتقسيم الأهداف إلى مراحل"},
    {"name": "research", "kind": "implemented", "description": "البحث العميق وتقارير موثقة مع إحالات ودرجات ثقة"},
    {"name": "document", "kind": "implemented", "description": "قراءة الملفات واستخراج البيانات والمقارنة"},
    {"name": "search", "kind": "implemented", "description": "البحث السريع والمتقدم وفي الأرشيف"},
    {"name": "translation", "kind": "implemented", "description": "الترجمة متعددة اللغات (عربية/إنجليزية/فرنسية/إسبانية/ألمانية/تركية)"},
    {"name": "integration", "kind": "implemented", "description": "التكاملات الخارجية مع بوابة صحة الخدمات (تقويم/بريد/تخزين)"},
    {"name": "communication", "kind": "implemented", "description": "تركيب وإرسال الرسائل الداخلية مع تصنيف النية"},
    {"name": "notification", "kind": "implemented", "description": "إنشاء وعرض وإدارة الإشعارات والتنبيهات"},
    {"name": "reminder", "kind": "implemented", "description": "إدارة التذكيرات الشخصية: إنشاء وعرض وإلغاء"},
    {"name": "memory", "kind": "implemented", "description": "إدارة الذاكرة الشخصية والتفضيلات"},
    {"name": "data", "kind": "implemented", "description": "الاستعلام عن البيانات المنظمة وحساب الإحصائيات"},
    {"name": "dashboard", "kind": "implemented", "description": "بناء لوحات معلومات ومؤشرات ورسوم بيانية"},
    {"name": "report", "kind": "implemented", "description": "إنتاج تقارير منظمة مع أقسام وملخصات وتوصيات"},
    {"name": "analytics", "kind": "implemented", "description": "تحليلات متقدمة: اتجاهات وتوزيعات ومقارنات"},
    {"name": "archive", "kind": "implemented", "description": "الأرشفة والبحث في الأرشيف واسترجاع المستندات"},
    {"name": "export", "kind": "implemented", "description": "تصدير البيانات إلى ملفات CSV/JSON"},
    {"name": "import", "kind": "implemented", "description": "استيراد بيانات من ملفات CSV/JSON إلى النظام"},
    {"name": "policy", "kind": "implemented", "description": "شرح السياسات والصلاحيات وأسباب الرفض (تقريري)"},
    {"name": "verifier", "kind": "implemented", "description": "مراجعة نتائج التحقق والأدلة وسجل التدقيق (تقريري)"},
    {"name": "audit", "kind": "implemented", "description": "فحص سجل التدقيق وسلامة السلسلة (تقريري)"},
    {"name": "scheduling", "kind": "planned", "description": "جدولة المهام والاعتماديات زمنياً (المرحلة القادمة)"},
]


def implemented_agents() -> list[str]:
    return [a["name"] for a in AGENTS_CATALOG if a["kind"] == "implemented"]
