import base64
from dataclasses import dataclass
from typing import List, Optional, Tuple

import cv2
import numpy as np

from edge.config import EdgeConfig


@dataclass
class DetectionResult:
    event_type: str
    confidence: float
    zone_path: List[str]
    queue_count: Optional[int] = None


def blur_evidence_frame(frame: np.ndarray, max_width: int = 320) -> str:
    """Apply privacy GaussianBlur and encode frame to JPEG base64."""
    h, w = frame.shape[:2]
    if w > max_width:
        scale = max_width / float(w)
        frame = cv2.resize(frame, (max_width, int(h * scale)))
    blurred = cv2.GaussianBlur(frame, (31, 31), 0)
    ok, buf = cv2.imencode(".jpg", blurred, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
    if not ok:
        return ""
    return base64.b64encode(buf.tobytes()).decode("ascii")


class ZoneMotionAnalyzer:
    """OpenCV MOG2 background subtraction inside green (scanner) and red (bag) zones."""

    def __init__(self, config: EdgeConfig):
        self.config = config
        self.bg_subtractor = cv2.createBackgroundSubtractorMOG2(
            history=120, varThreshold=32, detectShadows=False
        )
        self.last_green_motion_ts: Optional[float] = None
        self.last_bypass_ts: Optional[float] = None

    def _zone_motion_pixels(self, fg_mask: np.ndarray, zone: Tuple[int, int, int, int]) -> int:
        x1, y1, x2, y2 = zone
        h, w = fg_mask.shape[:2]
        x1, x2 = max(0, min(x1, w)), max(0, min(x2, w))
        y1, y2 = max(0, min(y1, h)), max(0, min(y2, h))
        if x2 <= x1 or y2 <= y1:
            return 0
        roi = fg_mask[y1:y2, x1:x2]
        return int(cv2.countNonZero(roi))

    def process_frame(self, frame: np.ndarray, timestamp_sec: float) -> Optional[DetectionResult]:
        fg_mask = self.bg_subtractor.apply(frame)
        _, fg_mask = cv2.threshold(fg_mask, 200, 255, cv2.THRESH_BINARY)

        green_px = self._zone_motion_pixels(fg_mask, self.config.green_zone)
        red_px = self._zone_motion_pixels(fg_mask, self.config.red_zone)

        thresh = self.config.motion_pixel_threshold
        if green_px >= thresh:
            self.last_green_motion_ts = timestamp_sec

        if red_px >= thresh:
            had_recent_scan = (
                self.last_green_motion_ts is not None
                and (timestamp_sec - self.last_green_motion_ts) <= self.config.scan_window_seconds
            )
            if not had_recent_scan:
                # Cooldown to avoid duplicate alerts for the same item
                if (
                    self.last_bypass_ts is None
                    or (timestamp_sec - self.last_bypass_ts) > self.config.scan_window_seconds
                ):
                    self.last_bypass_ts = timestamp_sec
                    conf = min(0.95, max(0.65, red_px / float(thresh * 4)))
                    return DetectionResult(
                        event_type="bypass_scan",
                        confidence=round(conf, 2),
                        zone_path=["red"],
                        queue_count=None,
                    )
        return None


class QueueDetector:
    """YOLO11n person counter interface with OpenCV HOG fallback when ultralytics is absent."""

    def __init__(self, config: EdgeConfig, weights_path: Optional[str] = None):
        self.config = config
        self.yolo_model = None
        if weights_path:
            try:
                from ultralytics import YOLO  # type: ignore

                self.yolo_model = YOLO(weights_path)
            except Exception:
                self.yolo_model = None

        self.hog = cv2.HOGDescriptor()
        self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())

    def count_people(self, frame: np.ndarray) -> int:
        if self.yolo_model is not None:
            results = self.yolo_model(frame, classes=[0], verbose=False)
            if results and len(results) > 0 and results[0].boxes is not None:
                return int(len(results[0].boxes))
            return 0

        rects, _ = self.hog.detectMultiScale(frame, winStride=(8, 8), padding=(8, 8), scale=1.05)
        return int(len(rects))

    def check_queue(self, frame: np.ndarray, override_count: Optional[int] = None) -> Optional[DetectionResult]:
        count = override_count if override_count is not None else self.count_people(frame)
        if count >= self.config.queue_threshold:
            return DetectionResult(
                event_type="queue_long",
                confidence=0.88,
                zone_path=[],
                queue_count=count,
            )
        return None
