from dataclasses import dataclass
from datetime import datetime
from enum import Enum
from typing import List, Optional


class MatchStatus(str, Enum):
    MATCHED = "Mos"
    MISSING_RECEIPT = "Chekda yo'q"
    RECEIPT_WITHOUT_VIDEO = "Chek bor, video yo'q"
    AMOUNT_MISMATCH = "Summa farqi"


@dataclass(frozen=True)
class EventForMatch:
    event_id: str
    store_id: str
    register_id: str
    event_type: str
    ts_end: str
    expected_amount_uzs: Optional[float] = None


@dataclass(frozen=True)
class ReceiptForMatch:
    receipt_id: str
    store_id: str
    register_id: str
    ts: str
    total_uzs: float


@dataclass(frozen=True)
class POSMatchResult:
    event_id: Optional[str]
    receipt_id: Optional[str]
    store_id: str
    register_id: str
    match_status: MatchStatus
    amount_diff_uzs: float = 0.0


def _parse_ts(ts: str) -> datetime:
    return datetime.fromisoformat(ts.replace("Z", "+00:00"))


def match_events_with_receipts(
    events: List[EventForMatch],
    receipts: List[ReceiptForMatch],
    time_window_sec: int = 15,
    amount_tolerance_uzs: float = 1000.0,
) -> List[POSMatchResult]:
    """Pure matching function between camera events and POS receipts."""
    results: List[POSMatchResult] = []
    used_receipt_ids = set()

    for ev in events:
        ev_time = _parse_ts(ev.ts_end)
        best_rec: Optional[ReceiptForMatch] = None
        best_delta: Optional[float] = None

        for rec in receipts:
            if rec.store_id != ev.store_id or rec.register_id != ev.register_id:
                continue
            if rec.receipt_id in used_receipt_ids:
                continue
            delta = abs((ev_time - _parse_ts(rec.ts)).total_seconds())
            if delta <= time_window_sec and (best_delta is None or delta < best_delta):
                best_delta = delta
                best_rec = rec

        if best_rec is None:
            results.append(
                POSMatchResult(
                    event_id=ev.event_id,
                    receipt_id=None,
                    store_id=ev.store_id,
                    register_id=ev.register_id,
                    match_status=MatchStatus.MISSING_RECEIPT,
                    amount_diff_uzs=0.0,
                )
            )
        else:
            used_receipt_ids.add(best_rec.receipt_id)
            if ev.expected_amount_uzs is not None:
                diff = abs(ev.expected_amount_uzs - best_rec.total_uzs)
                if diff > amount_tolerance_uzs:
                    results.append(
                        POSMatchResult(
                            event_id=ev.event_id,
                            receipt_id=best_rec.receipt_id,
                            store_id=ev.store_id,
                            register_id=ev.register_id,
                            match_status=MatchStatus.AMOUNT_MISMATCH,
                            amount_diff_uzs=round(diff, 2),
                        )
                    )
                    continue
            results.append(
                POSMatchResult(
                    event_id=ev.event_id,
                    receipt_id=best_rec.receipt_id,
                    store_id=ev.store_id,
                    register_id=ev.register_id,
                    match_status=MatchStatus.MATCHED,
                    amount_diff_uzs=0.0,
                )
            )

    # Unmatched receipts -> "Chek bor, video yo'q"
    for rec in receipts:
        if rec.receipt_id not in used_receipt_ids:
            results.append(
                POSMatchResult(
                    event_id=None,
                    receipt_id=rec.receipt_id,
                    store_id=rec.store_id,
                    register_id=rec.register_id,
                    match_status=MatchStatus.RECEIPT_WITHOUT_VIDEO,
                    amount_diff_uzs=0.0,
                )
            )

    return results
