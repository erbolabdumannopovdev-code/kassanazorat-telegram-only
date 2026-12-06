"""Validation-set hyperparameter grid search for zone logic, ByteTrack, and debounce."""

import itertools
from typing import Any, Callable, Dict, List, Sequence


DEFAULT_PARAM_GRID = {
    "scanner_dwell_sec": [0.3, 0.5, 0.8],
    "bag_dwell_sec": [0.4, 0.7],
    "window_sec": [3.0, 4.0, 5.0],
    "cooldown_sec": [8.0, 12.0],
    "confidence_threshold": [0.55, 0.65, 0.75],
    "bytetrack_match_thresh": [0.25, 0.35],
}


def grid_search_validation(
    val_records: Sequence[Dict[str, Any]],
    score_fn: Callable[[Sequence[Dict[str, Any]], Dict[str, Any]], float],
    param_grid: Dict[str, List[Any]] = DEFAULT_PARAM_GRID,
) -> Dict[str, Any]:
    """Tunes parameters strictly on validation split. Returns 'o'lchanmagan' if val is empty."""
    if not val_records:
        return {
            "status": "o'lchanmagan",
            "reason": "Validatsiya to'plami bo'sh",
            "best_params": {},
            "best_f1": "o'lchanmagan",
        }

    keys = list(param_grid.keys())
    combos = list(itertools.product(*(param_grid[k] for k in keys)))
    best_score = -1.0
    best_params: Dict[str, Any] = {}
    trials: List[Dict[str, Any]] = []

    for values in combos:
        params = dict(zip(keys, values))
        f1 = float(score_fn(val_records, params))
        trials.append({"params": params, "f1": round(f1, 4)})
        if f1 > best_score:
            best_score = f1
            best_params = params

    return {
        "status": "o'lchangan",
        "trials_count": len(trials),
        "best_params": best_params,
        "best_f1": round(best_score, 4),
    }
