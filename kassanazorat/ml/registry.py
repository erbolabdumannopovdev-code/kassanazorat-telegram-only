"""Model Registry, Shadow Comparison, Canary Rollout (with auto-rollback), and Drift Monitoring."""

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def compute_data_hash(records: Sequence[Dict[str, Any]]) -> str:
    payload = json.dumps(list(records), sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


class ModelRegistry:
    def __init__(self, registry_path: str = "ml/model_registry.json"):
        self.path = Path(registry_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text(json.dumps({"models": [], "active_prod": None}, indent=2), encoding="utf-8")

    def _load(self) -> Dict[str, Any]:
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _save(self, data: Dict[str, Any]) -> None:
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    def register_model(self, version: str, data_hash: str, metrics: Dict[str, Any], stage: str = "candidate") -> Dict[str, Any]:
        data = self._load()
        entry = {
            "version": version,
            "data_hash": data_hash,
            "metrics": metrics,
            "stage": stage,
            "canary_pct": 0,
            "created_at": _now_iso(),
        }
        data["models"].append(entry)
        if stage == "production":
            data["active_prod"] = version
        self._save(data)
        return entry

    def get_model(self, version: str) -> Optional[Dict[str, Any]]:
        for m in self._load()["models"]:
            if m["version"] == version:
                return m
        return None

    def set_stage(self, version: str, stage: str, canary_pct: int = 0) -> Dict[str, Any]:
        data = self._load()
        for m in data["models"]:
            if m["version"] == version:
                m["stage"] = stage
                m["canary_pct"] = canary_pct
                if stage == "production":
                    data["active_prod"] = version
                self._save(data)
                return m
        raise KeyError(f"Model topilmadi: {version}")


class ShadowRunner:
    """Runs candidate model alongside production model without affecting live alerts."""

    def __init__(self):
        self.diffs: List[Dict[str, Any]] = []

    def compare_event(self, event_id: str, prod_pred: bool, shadow_pred: bool, prod_conf: float, shadow_conf: float) -> Dict[str, Any]:
        diff = {
            "event_id": event_id,
            "prod_pred": prod_pred,
            "shadow_pred": shadow_pred,
            "disagreed": prod_pred != shadow_pred,
            "conf_delta": round(shadow_conf - prod_conf, 4),
            "ts": _now_iso(),
        }
        self.diffs.append(diff)
        return diff

    def summary(self) -> Dict[str, Any]:
        if not self.diffs:
            return {"status": "o'lchanmagan", "total": 0}
        disagreed = sum(1 for d in self.diffs if d["disagreed"])
        return {
            "status": "o'lchangan",
            "total": len(self.diffs),
            "disagreements": disagreed,
            "agreement_pct": round(((len(self.diffs) - disagreed) / float(len(self.diffs))) * 100.0, 2),
        }


class CanaryRollout:
    """Progressive rollout: 1_store -> 10% -> 100%, auto-rollback if metrics degrade."""

    STAGES = [("1_store", 1), ("10_pct", 10), ("100_pct", 100)]

    def __init__(self, registry: ModelRegistry):
        self.registry = registry

    def evaluate_and_step(
        self,
        candidate_version: str,
        prod_fp_rate: float,
        canary_fp_rate: float,
        prod_recall: float,
        canary_recall: float,
        current_stage_idx: int = 0,
    ) -> Dict[str, Any]:
        # Auto-rollback if false positives jump > +20% relative or recall drops > 0.05
        if canary_fp_rate > prod_fp_rate * 1.2 + 0.01 or canary_recall < prod_recall - 0.05:
            self.registry.set_stage(candidate_version, "rolled_back", canary_pct=0)
            return {
                "action": "auto_rollback",
                "version": candidate_version,
                "reason": "Canary metrikasi yomonlashdi (FP oshdi yoki recall tushdi)",
            }

        next_idx = min(current_stage_idx + 1, len(self.STAGES) - 1)
        stage_name, pct = self.STAGES[next_idx]
        target_stage = "production" if pct == 100 else "canary"
        self.registry.set_stage(candidate_version, target_stage, canary_pct=pct)
        return {"action": "promoted", "stage": target_stage, "canary_stage": stage_name, "canary_pct": pct}


def detect_drift(
    baseline_confidences: Sequence[float],
    current_confidences: Sequence[float],
    baseline_fp_rate: float,
    current_fp_rate: float,
    mean_shift_threshold: float = 0.12,
    fp_spike_ratio: float = 1.5,
) -> Dict[str, Any]:
    """Detects confidence distribution drift or FP rate spike."""
    if not baseline_confidences or not current_confidences:
        return {"status": "o'lchanmagan", "drift_detected": False}

    base_mean = sum(baseline_confidences) / len(baseline_confidences)
    curr_mean = sum(current_confidences) / len(current_confidences)
    mean_shift = abs(curr_mean - base_mean)
    fp_spiked = current_fp_rate > max(0.05, baseline_fp_rate * fp_spike_ratio)
    drifted = mean_shift >= mean_shift_threshold or fp_spiked

    reasons: List[str] = []
    if mean_shift >= mean_shift_threshold:
        reasons.append(f"Ishonch o'rtachasi {round(mean_shift, 3)} ga siljidi")
    if fp_spiked:
        reasons.append(f"Soxta signal tezligi {baseline_fp_rate} -> {current_fp_rate} ga oshdi")

    return {
        "status": "o'lchangan",
        "drift_detected": drifted,
        "baseline_mean_conf": round(base_mean, 4),
        "current_mean_conf": round(curr_mean, 4),
        "mean_shift": round(mean_shift, 4),
        "fp_spiked": fp_spiked,
        "reasons": reasons,
    }
