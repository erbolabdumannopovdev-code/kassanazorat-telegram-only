"""Camera auto-calibration (zone suggestion) and tamper/occlusion/rotation detection."""

from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np


def suggest_zones(width: int, height: int) -> Dict[str, List[Tuple[int, int]]]:
    """Suggest green (scanner) and red (bag) polygons proportionally to frame resolution."""
    green = [
        (int(width * 0.20), int(height * 0.30)),
        (int(width * 0.45), int(height * 0.30)),
        (int(width * 0.45), int(height * 0.72)),
        (int(width * 0.20), int(height * 0.72)),
    ]
    red = [
        (int(width * 0.55), int(height * 0.30)),
        (int(width * 0.85), int(height * 0.30)),
        (int(width * 0.85), int(height * 0.78)),
        (int(width * 0.55), int(height * 0.78)),
    ]
    return {"green_polygon": green, "red_polygon": red}


def detect_camera_tamper(
    frame: np.ndarray,
    reference_gray: Optional[np.ndarray] = None,
    occlusion_std_threshold: float = 6.0,
    shift_diff_threshold: float = 55.0,
) -> Dict[str, Any]:
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    std_val = float(np.std(gray))
    if std_val < occlusion_std_threshold:
        return {"tampered": True, "reason": "camera_occluded_or_covered", "std": round(std_val, 2)}

    if reference_gray is not None and reference_gray.shape == gray.shape:
        mad = float(np.mean(cv2.absdiff(gray, reference_gray)))
        if mad > shift_diff_threshold:
            return {"tampered": True, "reason": "camera_shifted_or_rotated", "mean_diff": round(mad, 2)}

    return {"tampered": False, "reason": "ok", "std": round(std_val, 2)}


def check_auto_exposure(frame: np.ndarray) -> Dict[str, Any]:
    """Checks frame brightness/contrast and recommends exposure adjustment."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    mean_luma = float(np.mean(gray))
    std_luma = float(np.std(gray))
    if mean_luma < 45.0:
        status = "qorongu"
        action = "Ekspozitsiyani +1.0 EV oshirish yoki kassa usti chirog'ini yoqish"
    elif mean_luma > 220.0:
        status = "yorug_kuydirilgan"
        action = "Ekspozitsiyani -1.0 EV pasaytirish"
    elif std_luma < 18.0:
        status = "past_kontrast"
        action = "CLAHE kontrast yaxshilashni yoqish"
    else:
        status = "normal"
        action = "Sozlash shart emas"
    return {
        "status": status,
        "mean_luma": round(mean_luma, 2),
        "std_luma": round(std_luma, 2),
        "recommended_action": action,
    }


class QuietCalibrationMode:
    """First 3 days silent calibration per store: collects stats without sending live alarms."""

    def __init__(self, store_id: str, duration_days: int = 3):
        self.store_id = store_id
        self.duration_days = duration_days
        self.confidences: List[float] = []
        self.luma_values: List[float] = []

    def observe(self, confidence: float, mean_luma: float) -> None:
        self.confidences.append(float(confidence))
        self.luma_values.append(float(mean_luma))

    def finalize_thresholds(self, elapsed_days: float) -> Dict[str, Any]:
        if elapsed_days < self.duration_days or len(self.confidences) < 10:
            return {
                "store_id": self.store_id,
                "silent_mode_active": True,
                "status": "kuzatuvda",
                "observed_samples": len(self.confidences),
            }
        sorted_c = sorted(self.confidences)
        p75_idx = min(len(sorted_c) - 1, int(0.75 * len(sorted_c)))
        rec_conf = max(0.50, min(0.85, round(sorted_c[p75_idx], 2)))
        return {
            "store_id": self.store_id,
            "silent_mode_active": False,
            "status": "moslandi",
            "observed_samples": len(self.confidences),
            "recommended_confidence_threshold": rec_conf,
            "avg_luma": round(sum(self.luma_values) / len(self.luma_values), 2),
        }
