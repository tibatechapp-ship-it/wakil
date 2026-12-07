# دليل المساهمة — Contributing

شكراً لاهتمامك بـ **Wakil**! نرحب بكل مساهمة — كود، توثيق، اختبارات، أو أفكار.

## القواعد الذهبية (غير قابلة للتفاوض)

1. **لا وكيل ينفّذ مباشرة** — كل إجراء يمر عبر `PolicyGuard → Approval → Engine → Verifier → Ledger`.
2. **كل أداة جديدة تحتاج ثلاثة أشياء**: `ToolContract` كامل + `probe()` ينتج أدلة مستقلة + اختبارات (نجاح + رفض صلاحية + تحقق).
3. **لا اعتماديات تشغيل جديدة** — stdlib فقط. الاعتماديات الاختيارية في `[dev]`.
4. **عربي أولاً** — رسائل المستخدم والردود بالعربية، والمعرفات بالإنجليزية.

## الخطوات

```bash
git clone https://github.com/tibatechapp-ship-it/wakil.git && cd wakil
pip install -e ".[dev]"
pytest                     # يجب أن يمر كل شيء قبل أي commit
python examples/research_document_flow_example.py
```

## معايير القبول

- الاختبارات تمر على Python 3.10–3.12 (CI يفحص تلقائياً).
- كل وكيل جديد يُسجَّل في `agents/catalog.py` و`core/router.py` و`core/runtime.py`.
- كل تغيير يُحدّث `CHANGELOG.md`.
