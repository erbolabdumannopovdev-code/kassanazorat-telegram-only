import hashlib
import json
import os
from pathlib import Path
from typing import List, Optional, Tuple

import httpx
import yaml
from pydantic import BaseModel, Field, validator


class DeviceSettings(BaseModel):
    device_id: str = Field(default="edge-tashkent-01", min_length=1)
    store_id: str = Field(default="store-chilonzor-01", min_length=1)
    register_id: str = Field(default="kassa-1", min_length=1)
    device_secret: str = Field(default="dev-secret-kassa-1")


class CameraSettings(BaseModel):
    source: str = Field(default="0")
    fps: float = Field(default=15.0, gt=0.0, le=120.0)
    width: int = Field(default=640, ge=160, le=3840)
    height: int = Field(default=360, ge=120, le=2160)


class ZonesSettings(BaseModel):
    green_polygon: List[Tuple[int, int]] = Field(
        default=[(140, 120), (300, 120), (300, 260), (140, 260)]
    )
    red_polygon: List[Tuple[int, int]] = Field(
        default=[(360, 120), (540, 120), (540, 280), (360, 280)]
    )

    @validator("green_polygon", "red_polygon")
    def validate_polygon(cls, v: List[Tuple[int, int]]) -> List[Tuple[int, int]]:
        if len(v) < 3:
            raise ValueError("Poligon kamida 3 ta nuqtadan iborat bo'lishi kerak")
        return v


class DetectionSettings(BaseModel):
    onnx_model_path: str = Field(default="")
    confidence_threshold: float = Field(default=0.55, ge=0.05, le=0.99)
    queue_threshold: int = Field(default=5, ge=2, le=50)
    scan_window_seconds: float = Field(default=3.0, gt=0.1, le=30.0)
    debounce_seconds: float = Field(default=2.5, ge=0.0, le=30.0)
    motion_min_area: int = Field(default=450, ge=50)
    darkness_luma_threshold: float = Field(default=25.0, ge=0.0, le=255.0)
    min_fps_ratio: float = Field(default=0.6, gt=0.0, le=1.0)
    heartbeat_interval_seconds: float = Field(default=60.0, ge=5.0)


class PrivacySettings(BaseModel):
    send_thumbnail: bool = Field(default=False)
    blur_faces: bool = Field(default=True)


class BackendSettings(BaseModel):
    url: str = Field(default="http://127.0.0.1:8000")
    ingest_path: str = Field(default="/ingest/events")
    config_sync_path: str = Field(default="/api/v1/registers")
    timeout_seconds: float = Field(default=5.0, gt=0.5)
    offline_db_path: str = Field(default="data/edge_queue.db")


class EdgeConfig(BaseModel):
    device: DeviceSettings = Field(default_factory=DeviceSettings)
    camera: CameraSettings = Field(default_factory=CameraSettings)
    zones: ZonesSettings = Field(default_factory=ZonesSettings)
    detection: DetectionSettings = Field(default_factory=DetectionSettings)
    privacy: PrivacySettings = Field(default_factory=PrivacySettings)
    backend: BackendSettings = Field(default_factory=BackendSettings)
    config_version: int = 1

    # Backward-compatible property aliases
    @property
    def device_id(self) -> str:
        return self.device.device_id

    @property
    def store_id(self) -> str:
        return self.device.store_id

    @property
    def register_id(self) -> str:
        return self.device.register_id

    @property
    def device_secret(self) -> str:
        return self.device.device_secret

    @property
    def backend_url(self) -> str:
        return self.backend.url

    @property
    def fps(self) -> float:
        return self.camera.fps

    @property
    def model_version(self) -> str:
        return "yolo11n-onnx+flow-v2"

    @property
    def queue_threshold(self) -> int:
        return self.detection.queue_threshold

    @property
    def scan_window_seconds(self) -> float:
        return self.detection.scan_window_seconds

    @property
    def config_hash(self) -> str:
        payload = {
            "zones": self.zones.dict(),
            "detection": self.detection.dict(),
            "privacy": self.privacy.dict(),
            "version": self.config_version,
        }
        raw = json.dumps(payload, sort_keys=True).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()[:8]


def load_edge_config(yaml_path: Optional[str] = None) -> EdgeConfig:
    data: dict = {}
    if yaml_path and Path(yaml_path).exists():
        data = yaml.safe_load(Path(yaml_path).read_text(encoding="utf-8")) or {}

    cfg = EdgeConfig(**data)
    # Override secrets/ids from environment variables
    if os.environ.get("EDGE_DEVICE_ID"):
        cfg.device.device_id = os.environ["EDGE_DEVICE_ID"]
    if os.environ.get("EDGE_DEVICE_SECRET"):
        cfg.device.device_secret = os.environ["EDGE_DEVICE_SECRET"]
    if os.environ.get("EDGE_BACKEND_URL"):
        cfg.backend.url = os.environ["EDGE_BACKEND_URL"]
    return cfg


def sync_zones_from_backend(cfg: EdgeConfig, client: Optional[httpx.Client] = None) -> bool:
    """Pull versioned zone config from backend if available; return True if updated."""
    url = f"{cfg.backend.url.rstrip('/')}{cfg.backend.config_sync_path}"
    try:
        if client is not None:
            resp = client.get(url, timeout=cfg.backend.timeout_seconds)
        else:
            with httpx.Client() as c:
                resp = c.get(url, timeout=cfg.backend.timeout_seconds)
        if resp.status_code != 200:
            return False
        data = resp.json()
        for reg in data.get("registers", []):
            if reg.get("register_id") == cfg.register_id and "zones" in reg:
                cfg.zones = ZonesSettings(**reg["zones"])
                cfg.config_version += 1
                return True
        return False
    except Exception:
        return False
