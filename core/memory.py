"""محرك الذاكرة (MemoryEngine) — ذاكرة شخصية معزولة بكل مستخدم.

الاسترجاع يفلتر بـ owner_id إلزامياً — لا تسريب بين المستخدمين إطلاقاً.
واجهة مستقلة عن التخزين: استبدالها بـ Redis/Postgres لاحقاً لا يغيّر العقود.
"""
from __future__ import annotations

from core.models import MemoryEntry, new_id


class MemoryEngine:
    def __init__(self):
        self._entries: list[MemoryEntry] = []

    # ---------------------------------------------------------------- كتابة
    def remember(
        self,
        owner_id: str,
        scope: str = "personal",
        kind: str = "personal",
        content: str = "",
        source: str = "user",
        permanent: bool = False,
    ) -> MemoryEntry:
        entry = MemoryEntry(
            id=new_id("mem"),
            owner_id=owner_id,
            scope=scope,
            kind=kind,
            content=content.strip(),
            source=source,
            permanent=permanent,
        )
        self._entries.append(entry)
        return entry

    def save_preference(self, owner_id: str, scope: str, content: str) -> MemoryEntry:
        return self.remember(
            owner_id=owner_id, scope=scope, kind="preference",
            content=content, source="user", permanent=True,
        )

    # ---------------------------------------------------------------- قراءة
    def recall(self, owner_id: str, kinds: list[str] | None = None, limit: int = 100) -> list[MemoryEntry]:
        out = [e for e in self._entries if e.owner_id == owner_id]
        if kinds:
            out = [e for e in out if e.kind in kinds]
        return out[:limit]

    def get(self, memory_id: str) -> MemoryEntry | None:
        for e in self._entries:
            if e.id == memory_id:
                return e
        return None

    # ---------------------------------------------------------------- حذف
    def forget(self, memory_id: str, owner_id: str) -> bool:
        for i, e in enumerate(self._entries):
            if e.id == memory_id and e.owner_id == owner_id:
                del self._entries[i]
                return True
        return False
