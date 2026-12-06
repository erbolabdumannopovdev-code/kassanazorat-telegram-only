from typing import Any, Dict, Optional

import cv2
import numpy as np

from edge.config import EdgeConfig


class DeviceHealthMonitor:
    """Monitors heartbeat, camera disconnects, FPS drops, and low-light degradation."""

    def __init__(self, config: EdgeConfig):
        self.config = config
        self.last_heartbeat_ts: Optional[float] = None
        self.last_alert_ts: Optional[float] = None

    def check_frame(self, frame: Optional[np.ndarray], ts_sec: float, actual_fps: float) -> Optional[Dict[str, Any]]:
        issue: Optional[str] = None
        if frame is None:
            issue = "camera_disconnected"
        else:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            mean_luma = float(np.mean(gray))
            if mean_luma < self.config.detection.darkness_luma_threshold:
                issue = f"low_light_luma_{mean_luma:.1f}"
            elif actual_fps > 0 and actual_fps < (self.config.camera.fps * self.config.detection.min_fps_ratio):
                issue = f"fps_drop_{actual_fps:.1f}"

        if issue:
            if self.last_alert_ts is None or (ts_sec - self.last_alert_ts) >= 10.0:
                self.last_alert_ts = ts_sec
                return {"type": "device_health", "issue": issue, "fps": round(actual_fps, 2), "confidence": 0.99}

        if (
            self.last_heartbeat_ts is None
            or (ts_sec - self.last_heartbeat_ts) >= self.config.detection.heartbeat_interval_seconds
        ):
            self.last_heartbeat_ts = ts_sec
            return {"type": "device_health", "issue": "heartbeat_ok", "fps": round(actual_fps, 2), "confidence": 1.0}

        return None
