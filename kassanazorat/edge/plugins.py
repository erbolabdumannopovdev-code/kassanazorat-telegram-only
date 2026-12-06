from abc import ABC, abstractmethod
from pathlib import Path
from typing import List, Optional, Tuple

import cv2
import numpy as np
import onnxruntime as ort


Box = Tuple[int, int, int, int]


class DetectorPlugin(ABC):
    """Extension point for future detectors (e.g. MediaPipe Hands or custom ONNX models)."""

    @abstractmethod
    def detect_people(self, frame: np.ndarray) -> List[Box]:
        raise NotImplementedError

    @abstractmethod
    def detect_item_blobs(self, frame: np.ndarray, prev_gray: Optional[np.ndarray]) -> Tuple[List[Box], np.ndarray]:
        raise NotImplementedError


class BaselineCVPlugin(DetectorPlugin):
    """YOLO11n (ONNX Runtime) for person/queue + Optical Flow blob extraction for item motion."""

    def __init__(
        self,
        onnx_model_path: str = "",
        confidence_threshold: float = 0.55,
        motion_min_area: int = 450,
    ):
        self.confidence_threshold = confidence_threshold
        self.motion_min_area = motion_min_area
        self.session: Optional[ort.InferenceSession] = None
        self.input_name: Optional[str] = None

        if onnx_model_path and Path(onnx_model_path).exists():
            self.session = ort.InferenceSession(
                onnx_model_path, providers=["CPUExecutionProvider"]
            )
            self.input_name = self.session.get_inputs()[0].name

        self.hog = cv2.HOGDescriptor()
        self.hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())

    def detect_people(self, frame: np.ndarray) -> List[Box]:
        if self.session is not None and self.input_name is not None:
            h, w = frame.shape[:2]
            inp = cv2.resize(frame, (640, 640))
            inp_rgb = cv2.cvtColor(inp, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
            tensor = np.transpose(inp_rgb, (2, 0, 1))[None, ...]
            outputs = self.session.run(None, {self.input_name: tensor})
            preds = np.squeeze(outputs[0])
            if preds.ndim == 2 and preds.shape[0] < preds.shape[1]:
                preds = preds.T
            boxes: List[Box] = []
            scores: List[float] = []
            for row in preds:
                if len(row) < 5:
                    continue
                cx, cy, bw, bh = row[:4]
                cls_scores = row[4:]
                person_score = float(cls_scores[0]) if len(cls_scores) > 0 else 0.0
                if person_score >= self.confidence_threshold:
                    x1 = int((cx - bw / 2.0) * w / 640.0)
                    y1 = int((cy - bh / 2.0) * h / 640.0)
                    x2 = int((cx + bw / 2.0) * w / 640.0)
                    y2 = int((cy + bh / 2.0) * h / 640.0)
                    boxes.append((x1, y1, x2, y2))
                    scores.append(person_score)
            if not boxes:
                return []
            indices = cv2.dnn.NMSBoxes(
                [[b[0], b[1], b[2] - b[0], b[3] - b[1]] for b in boxes],
                scores,
                self.confidence_threshold,
                0.45,
            )
            return [boxes[int(i)] for i in np.array(indices).flatten()]

        rects, _ = self.hog.detectMultiScale(frame, winStride=(8, 8), padding=(8, 8), scale=1.05)
        return [(int(x), int(y), int(x + w), int(y + h)) for (x, y, w, h) in rects]

    def detect_item_blobs(
        self, frame: np.ndarray, prev_gray: Optional[np.ndarray]
    ) -> Tuple[List[Box], np.ndarray]:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if prev_gray is None:
            return [], gray

        flow = cv2.calcOpticalFlowFarneback(
            prev_gray, gray, None, pyr_scale=0.5, levels=2, winsize=11, iterations=2, poly_n=5, poly_sigma=1.1, flags=0
        )
        mag, _ = cv2.cartToPolar(flow[..., 0], flow[..., 1])
        mask = (mag > 1.8).astype(np.uint8) * 255
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        blobs: List[Box] = []
        for cnt in contours:
            if cv2.contourArea(cnt) >= self.motion_min_area:
                x, y, w, h = cv2.boundingRect(cnt)
                blobs.append((x, y, x + w, y + h))
        return blobs, gray


from edge.state_machine import point_in_polygon


class MediaPipeHandsPlugin(BaselineCVPlugin):
    """MediaPipe Hands plugin with skin/contour fallback when mediapipe is not installed."""

    def __init__(self, onnx_model_path: str = "", confidence_threshold: float = 0.55, motion_min_area: int = 450):
        super().__init__(onnx_model_path, confidence_threshold, motion_min_area)
        self.mp_hands = None
        try:
            import mediapipe as mp  # type: ignore

            self.mp_hands = mp.solutions.hands.Hands(static_image_mode=False, max_num_hands=2, min_detection_confidence=0.5)
        except Exception:
            self.mp_hands = None

    def detect_hands(self, frame: np.ndarray) -> List[Tuple[float, float]]:
        h, w = frame.shape[:2]
        if self.mp_hands is not None:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            res = self.mp_hands.process(rgb)
            pts: List[Tuple[float, float]] = []
            if res.multi_hand_landmarks:
                for hand_lm in res.multi_hand_landmarks:
                    wrist = hand_lm.landmark[9]
                    pts.append((wrist.x * w, wrist.y * h))
            return pts

        # Fallback: YCrCb skin-tone hand-region centroid approximation
        ycrcb = cv2.cvtColor(frame, cv2.COLOR_BGR2YCrCb)
        mask = cv2.inRange(ycrcb, np.array([0, 133, 77]), np.array([255, 173, 127]))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        pts = []
        for cnt in contours:
            if cv2.contourArea(cnt) >= 350:
                x, y, bw, bh = cv2.boundingRect(cnt)
                pts.append((x + bw / 2.0, y + bh / 2.0))
        return pts

    def hand_passed_scanner(self, frame: np.ndarray, green_polygon: List[Tuple[int, int]]) -> bool:
        return any(point_in_polygon(pt, green_polygon) for pt in self.detect_hands(frame))
