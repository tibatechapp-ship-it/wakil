"""حاضنة الاختبارات — بيئة نظيفة لكل اختبار."""
import pytest

from core.runtime import build_runtime


@pytest.fixture
def rt():
    orch, deps = build_runtime(seed=True)
    return orch, deps
