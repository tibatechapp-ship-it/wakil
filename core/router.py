"""موجّه الوكلاء — توجيه الطلب إلى الوكيل الأنسب حسب قواعد حتمية.

الترتيب مقصود: الأسئلة التقريرية أولًا (سياسات/تحقق/تدقيق) ثم الذاكرة،
ثم الوكلاء التشغيليين من الأكثر تحديداً إلى الأكثر عمومية — فلا يلتهم
وكيلٌ طلبَ وكيلٍ آخر.
"""
from __future__ import annotations

from agents.base import Agent


class AgentRouter:
    def __init__(self, agents: dict[str, Agent]):
        self.agents = agents

    def route(self, message: str) -> list[str]:
        m = message.lower()

        # 0) أسئلة السياسات (تقريرية — قبل كل شيء)
        if any(k in m for k in (
            "سياسة", "السياسات", "صلاحيات", "الصلاحيات", "قواعد",
            "لماذا رفض", "لماذا مُنع", "أسباب الرفض", "اسباب الرفض",
            "لماذا لا أستطيع", "ممنوع",
        )):
            return [n for n in ("policy", "verifier", "conversation") if n in self.agents]

        # 0.bis) أسئلة التحقق والأدلة
        if any(k in m for k in (
            "أعد التحقق", "اعادة التحقق", "re-verify", "نتائج التحقق",
            "تقرير التحقق", "أدلة", "الأدلة", "دليل", "evidence", "لماذا نجح",
        )):
            return [n for n in ("verifier", "policy", "conversation") if n in self.agents]

        # 0.ter) سجل التدقيق وسلامته (قبل البحث لأن «تحقق من» تدخل في بحث)
        if any(k in m for k in (
            "سجل التدقيق", "تدقيق", "audit", "سجل العمليات",
            "عمليات حساسة", "التحقق من السجل", "سلامة السجل",
        )):
            return [n for n in ("audit", "verifier", "conversation") if n in self.agents]

        # 1) الذاكرة (قبل المهام لأن «تذكر/احفظ» تخص الذاكرة)
        if any(k in m for k in (
            "تذكر", "احفظ", "احفظي", "ذاكرة", "الذاكرة", "ذاكرتي",
            "تفضيل", "كتفضيل", "امسح", "احذف", "ماذا تتذكر",
            "اعرض ذاكرتي", "معلوماتك عني", "في المستقبل", "أفضل", "أريد كل",
        )):
            return [n for n in ("memory", "conversation") if n in self.agents]

        # 2) بيانات منظمة (قبل المستندات لأن «احسب» لا تخص تحليل ملف)
        if any(k in m for k in (
            "إحصائيات", "الإحصائيات", "احسب", "متوسط", "مجموع", "إجمالي",
            "استعلام", "فلترة", "فلتر", "ترتيب", "رتب",
            "أعلى", "أقل", "top",
        )):
            return [n for n in ("data", "analytics", "dashboard", "conversation") if n in self.agents]

        # 3) تحليلات متقدمة ولوحات المعلومات
        if any(k in m for k in (
            "تحليلات", "تحليل متقدم", "اتجاه", "اتجاهات", "توزيع",
            "مقارنة شهرية", "سلسلة زمنية",
        )):
            return [n for n in ("analytics", "data", "dashboard", "conversation") if n in self.agents]
        if any(k in m for k in (
            "لوحة معلومات", "لوحة المعلومات", "داشبورد", "dashboard",
            "مؤشرات", "kpi", "رسم بياني", "رسوم بيانية", "تقرير مرئي",
        )):
            return [n for n in ("dashboard", "data", "conversation") if n in self.agents]

        # 4) تقارير منظمة
        if any(k in m for k in (
            "أعد تقريراً", "أنشئ تقريراً", "جهز تقريراً", "توليد تقرير",
            "تقرير إداري", "تقرير الأداء", "تقرير عن", "تقرير المهام",
            "ملخص تنفيذي", "تقرير شامل", "تقرير دوري",
        )):
            return [n for n in ("report", "analytics", "dashboard", "conversation") if n in self.agents]

        # 5) تقرير بحثي عميق ومقارنة مصادر (قبل البحث السريع)
        if any(k in m for k in (
            "تقرير بحثي", "أعدد تقريراً", "حقائق", "مصادر",
            "مقارنة بين المصادر", "قارن بين", "أيهما أدق", "أيهما أفضل",
        )):
            return [n for n in ("research", "search", "conversation") if n in self.agents]

        # 6) الأرشفة والاسترجاع (قبل البحث والمستندات)
        if any(k in m for k in (
            "أرشف", "أرشفة", "الأرشيف", "أرشيف",
            "استرجع", "استعادة", "أعد الملف", "أعد المستند", "restore",
        )):
            return [n for n in ("archive", "search", "conversation") if n in self.agents]

        # 7) التصدير والاستيراد (قبل المستندات والمهام)
        if any(k in m for k in (
            "صدّر", "تصدير", "export", "ملف csv", "ملف json", "تنزيل",
        )):
            return [n for n in ("export", "data", "report", "conversation") if n in self.agents]
        if any(k in m for k in ("استورد", "استيراد", "import")):
            return [n for n in ("import", "data", "task", "conversation") if n in self.agents]

        # 6) التكاملات (قبل المستندات لأن «ارفع الملف» تخص التكاملات)
        if any(k in m for k in (
            "حالة التكاملات", "التكاملات", "الخدمات المتصلة",
            "أنشئ حدثاً", "أنشئ اجتماعًا", "جدول اجتماع", "أضف حدث", "تقويم",
            "أرسل بريداً", "أرسل إيميل", "بريد إلى", "بريداً", "بريد",
            "ارفع الملف", "ارفع", "تخزين", "storage",
        )):
            return [n for n in ("integration", "conversation") if n in self.agents]

        # 7) الاتصالات الداخلية
        if any(k in m for k in (
            "راسل", "تواصل", "اتصل بـ", "خاطب", "أبلغ الفريق", "أعلن للفريق",
            "أرسل رسالة", "رسالة إلى", "متابعة",
        )):
            return [n for n in ("communication", "writing", "conversation") if n in self.agents]

        # 8) البحث السريع والمتقدم (قبل المستندات لأن «الملفات» قد تدخل في طلب بحث)
        if any(k in m for k in (
            "ابحث", "دوّر", "اعثر", "أوجد", "بحث",
        )):
            return [n for n in ("search", "research", "conversation") if n in self.agents]

        # 9) المستندات
        if any(k in m for k in (
            "حلل", "اقرأ الملف", "استخرج", "قارن الملفات", "جدول",
            "pdf", "word", "csv", "ملف", "المستند", "مرفق", "مرفقات",
        )):
            return [n for n in ("document", "research", "task", "conversation") if n in self.agents]

        # 12) التخطيط
        if any(k in m for k in ("خطط", "تخطيط", "خطة عمل", "مراحل", "أهداف")):
            return [n for n in ("planning", "task", "conversation") if n in self.agents]

        # 13) الترجمة
        if any(k in m for k in (
            "ترجم", "ترجمي", "ترجمه", "ترجمة", "الترجمة",
            "إلى الإنجليزية", "إلى العربية", "إلى الفرنسية", "translate",
        )):
            return [n for n in ("translation", "conversation") if n in self.agents]

        # 14) التذكيرات الشخصية (قبل الإشعارات)
        if any(k in m for k in (
            "ذكّرني", "ذكّر", "تذكير", "تذكيراتي", "اعرض التذكيرات",
            "ألغِ التذكير", "إلغاء التذكير", "منبه", "المنبهات",
        )):
            return [n for n in ("reminder", "notification", "task", "conversation") if n in self.agents]

        # 15) الإشعارات
        if any(k in m for k in (
            "إشعار", "إشعاراً", "نبهني", "نبه", "أبلغني", "تنبيه",
            "نوطة", "المنبهات", "كمقروء", "علّم",
        )):
            return [n for n in ("notification", "task", "memory", "conversation") if n in self.agents]

        # 16) الكتابة
        if any(k in m for k in ("اكتب", "أعد صياغة", "صحح", "غيّر النبرة", "مسودة")):
            return [n for n in ("writing", "conversation") if n in self.agents]

        # 17) المهام
        if any(k in m for k in ("مهمة", "المهام", "مهام", "كلف", "مسؤول", "أنجز")):
            return [n for n in ("task", "conversation") if n in self.agents]

        # افتراضي: محادثة عامة
        return [n for n in ("conversation",) if n in self.agents]
