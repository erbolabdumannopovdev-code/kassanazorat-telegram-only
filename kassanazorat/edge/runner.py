import argparse
import time
from typing import Any, Dict, List, Optional

import cv2
import numpy as np

from edge.client import EdgeEventClient
from edge.config import EdgeConfig, load_edge_config, sync_zones_from_backend
from edge.health import DeviceHealthMonitor
from edge.plugins import BaselineCVPlugin, DetectorPlugin
from edge.privacy import prepare_evidence
from edge.state_machine import TrackObservation, ZoneStateMachine
from edge.tracker import CentroidTracker


class EdgePipeline:
    """Combines DetectorPlugin + CentroidTracker + ZoneStateMachine + Health + Privacy."""

    def __init__(
        self,
        config: EdgeConfig,
        plugin: Optional[DetectorPlugin] = None,
        client: Optional[EdgeEventClient] = None,
    ):
        self.config = config
        self.plugin = plugin or BaselineCVPlugin(
            onnx_model_path=config.detection.onnx_model_path,
            confidence_threshold=config.detection.confidence_threshold,
            motion_min_area=config.detection.motion_min_area,
        )
        self.tracker = CentroidTracker()
        self.state_machine = ZoneStateMachine(
            green_polygon=config.zones.green_polygon,
            red_polygon=config.zones.red_polygon,
            scan_window_seconds=config.detection.scan_window_seconds,
            debounce_seconds=config.detection.debounce_seconds,
        )
        self.health_monitor = DeviceHealthMonitor(config)
        self.client = client or EdgeEventClient(config)
        self.prev_gray: Optional[np.ndarray] = None
        self.last_queue_alert_ts: Optional[float] = None

    def process_frame(
        self,
        frame: Optional[np.ndarray],
        ts_sec: float,
        actual_fps: Optional[float] = None,
        people_count_override: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        emitted_events: List[Dict[str, Any]] = []
        fps_val = actual_fps if actual_fps is not None else self.config.camera.fps

        health_ev = self.health_monitor.check_frame(frame, ts_sec, fps_val)
        if health_ev and health_ev["issue"] != "heartbeat_ok":
            emitted_events.append(
                self.client.build_event(
                    event_type="device_health",
                    confidence=health_ev["confidence"],
                    zone_path=[],
                    evidence={"thumbnail_b64": None, "blurred": True},
                )
            )

        if frame is None:
            return emitted_events

        blobs, self.prev_gray = self.plugin.detect_item_blobs(frame, self.prev_gray)
        tracked = self.tracker.update(blobs)
        observations = [TrackObservation(track_id=tid, centroid=c, confidence=0.86) for tid, c in tracked.items()]
        sm_events = self.state_machine.update(observations, ts_sec)

        ev_evidence = prepare_evidence(
            frame,
            send_thumbnail=self.config.privacy.send_thumbnail,
            blur_faces=self.config.privacy.blur_faces,
        )
        for sm_ev in sm_events:
            emitted_events.append(
                self.client.build_event(
                    event_type=sm_ev.event_type,
                    confidence=sm_ev.confidence,
                    zone_path=sm_ev.zone_path,
                    evidence=ev_evidence,
                )
            )

        p_count = people_count_override if people_count_override is not None else len(self.plugin.detect_people(frame))
        if p_count >= self.config.detection.queue_threshold:
            if (
                self.last_queue_alert_ts is None
                or (ts_sec - self.last_queue_alert_ts) >= self.config.detection.debounce_seconds
            ):
                self.last_queue_alert_ts = ts_sec
                emitted_events.append(
                    self.client.build_event(
                        event_type="queue_long",
                        confidence=0.88,
                        zone_path=[],
                        queue_count=p_count,
                        evidence=ev_evidence,
                    )
                )

        return emitted_events


def run_camera_loop(config_path: Optional[str] = None) -> None:
    cfg = load_edge_config(config_path)
    sync_zones_from_backend(cfg)
    pipeline = EdgePipeline(cfg)

    src: Any = int(cfg.camera.source) if cfg.camera.source.isdigit() else cfg.camera.source
    cap = cv2.VideoCapture(src)
    try:
        while True:
            t0 = time.time()
            ok, frame = cap.read()
            events = pipeline.process_frame(frame if ok else None, ts_sec=t0, actual_fps=cfg.camera.fps)
            for ev in events:
                pipeline.client.send_event(ev)
            pipeline.client.flush_offline_queue()
            if not ok:
                time.sleep(2.0)
            else:
                elapsed = time.time() - t0
                sleep_for = max(0.0, (1.0 / cfg.camera.fps) - elapsed)
                if sleep_for > 0:
                    time.sleep(sleep_for)
    finally:
        cap.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="KassaNazorat Edge Runner")
    parser.add_argument("--config", default="edge/config.example.yaml")
    args = parser.parse_args()
    run_camera_loop(args.config)
