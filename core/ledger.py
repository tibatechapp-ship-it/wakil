"""سجل التدقيق (Audit Ledger) — سلسلة هاش تشفيرية + نقاط ارتكاز موقّعة.

كل حدث (سياسة/موافقة/تنفيذ/تحقق) يُكتب هنا بلا استثناء. أي عبث لاحق
يُكشف بإعادة حساب السلسلة — لا حذف ولا تعديل صامت.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets

from core.models import LedgerEvent, utcnow


class AuditLedger:
    ANCHOR_EVERY = 10

    def __init__(self, anchor_key: bytes | None = None):
        self._anchor_key = anchor_key or secrets.token_bytes(32)
        self.events: list[LedgerEvent] = []
        self.anchors: list[dict] = []
        self._prev_hash = "GENESIS"

    # ---------------------------------------------------------------- الكتابة
    def _compute_hash(self, seq: int, kind: str, actor: str, ts: str, payload: dict, prev: str) -> str:
        blob = json.dumps(
            {"seq": seq, "kind": kind, "actor": actor, "ts": ts, "payload": payload},
            sort_keys=True, ensure_ascii=False, default=str,
        )
        return hashlib.sha256(f"{prev}|{blob}".encode()).hexdigest()

    def append(self, kind: str, actor: str, payload: dict | None = None) -> LedgerEvent:
        seq = len(self.events) + 1
        ts = utcnow().isoformat()
        payload = payload or {}
        ev_hash = self._compute_hash(seq, kind, actor, ts, payload, self._prev_hash)
        event = LedgerEvent(
            seq=seq, kind=kind, actor=actor, payload=payload,
            ts=ts, prev_hash=self._prev_hash, hash=ev_hash,
        )
        self.events.append(event)
        self._prev_hash = ev_hash

        if seq % self.ANCHOR_EVERY == 0:
            self._seal_anchor(seq, ev_hash)
        return event

    def _seal_anchor(self, seq: int, chain_hash: str) -> None:
        sig = hmac.new(self._anchor_key, f"{seq}:{chain_hash}".encode(), hashlib.sha256).hexdigest()
        self.anchors.append({"seq": seq, "chain_hash": chain_hash, "signature": sig})

    # ---------------------------------------------------------------- الفحص
    def verify_integrity(self) -> tuple[bool, list[str]]:
        problems: list[str] = []
        prev = "GENESIS"
        for ev in self.events:
            recomputed = self._compute_hash(ev.seq, ev.kind, ev.actor, ev.ts, ev.payload, prev)
            if recomputed != ev.hash:
                problems.append(f"حدث #{ev.seq}: الهاش لا يطابق المحتوى (احتمال عبث)")
            # prev_hash للحدث الأول يجب أن يساوي «GENESIS» بالضبط — فحصه يكشف
            # عبث ارتكاز بداية السلسلة أيضاً (كان مستثنى سابقاً بغير مبرر).
            if ev.prev_hash != prev:
                problems.append(f"حدث #{ev.seq}: انقطاع في السلسلة")
            prev = ev.hash

        # التحقق من نقاط الارتكاز الموقّعة
        for anchor in self.anchors:
            expect = hmac.new(
                self._anchor_key,
                f"{anchor['seq']}:{anchor['chain_hash']}".encode(),
                hashlib.sha256,
            ).hexdigest()
            if expect != anchor["signature"]:
                problems.append(f"نقطة ارتكاز #{anchor['seq']}: التوقيع غير صالح")

        return (len(problems) == 0, problems)
