"""Store-level dataset splitting to prevent data leakage between train, val, and test."""

import hashlib
from typing import Any, Dict, List, Sequence, Tuple


def split_by_store(
    records: Sequence[Dict[str, Any]],
    train_ratio: float = 0.6,
    val_ratio: float = 0.2,
    seed: int = 42,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[Dict[str, Any]]]:
    """Splits records strictly by `store_id` so no store appears in multiple splits."""
    if not records:
        return [], [], []

    stores = sorted({str(r["store_id"]) for r in records if r.get("store_id")})
    if len(stores) < 3:
        # With <3 stores, deterministic assignment without overlap
        def _rank(s: str) -> str:
            return hashlib.sha256(f"{seed}:{s}".encode("utf-8")).hexdigest()
        ordered = sorted(stores, key=_rank)
        train_s = set(ordered[:1])
        val_s = set(ordered[1:2]) if len(ordered) >= 2 else set()
        test_s = set(ordered[2:])
    else:
        ordered = sorted(stores, key=lambda s: hashlib.sha256(f"{seed}:{s}".encode("utf-8")).hexdigest())
        n = len(ordered)
        n_train = max(1, int(round(n * train_ratio)))
        n_val = max(1, int(round(n * val_ratio)))
        if n_train + n_val >= n:
            n_train = max(1, n - 2)
            n_val = 1
        train_s = set(ordered[:n_train])
        val_s = set(ordered[n_train : n_train + n_val])
        test_s = set(ordered[n_train + n_val :])

    assert train_s.isdisjoint(val_s) and train_s.isdisjoint(test_s) and val_s.isdisjoint(test_s)

    train = [r for r in records if str(r.get("store_id")) in train_s]
    val = [r for r in records if str(r.get("store_id")) in val_s]
    test = [r for r in records if str(r.get("store_id")) in test_s]
    return train, val, test


def assert_no_store_leakage(
    train: Sequence[Dict[str, Any]],
    val: Sequence[Dict[str, Any]],
    test: Sequence[Dict[str, Any]],
) -> None:
    tr = {str(r.get("store_id")) for r in train}
    va = {str(r.get("store_id")) for r in val}
    te = {str(r.get("store_id")) for r in test}
    overlap = (tr & va) | (tr & te) | (va & te)
    if overlap:
        raise ValueError(f"Do'kon bo'yicha ma'lumot sizishi (leakage) aniqlandi: {sorted(overlap)}")
