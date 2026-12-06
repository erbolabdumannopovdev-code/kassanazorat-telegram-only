"""Custom YOLO11n fine-tune pipeline for item/bag detection with strict data sufficiency gate."""

from pathlib import Path
from typing import Any, Dict, Sequence


MIN_REQUIRED_FRAMES = 500
MIN_REQUIRED_STORES = 3


def check_training_readiness(labeled_frames: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    stores = {str(f.get("store_id")) for f in labeled_frames if f.get("store_id")}
    consented = [f for f in labeled_frames if f.get("consent_verified") is True]
    ready = len(consented) >= MIN_REQUIRED_FRAMES and len(stores) >= MIN_REQUIRED_STORES
    return {
        "ready": ready,
        "status": "tayyor" if ready else "yetarli emas",
        "consented_frames": len(consented),
        "required_frames": MIN_REQUIRED_FRAMES,
        "stores_count": len(stores),
        "required_stores": MIN_REQUIRED_STORES,
    }


def train_yolo11n_item_bag(
    data_yaml: str,
    labeled_frames: Sequence[Dict[str, Any]],
    epochs: int = 40,
    imgsz: int = 640,
    out_dir: str = "ml/runs",
) -> Dict[str, Any]:
    gate = check_training_readiness(labeled_frames)
    if not gate["ready"]:
        return {
            "status": "yetarli emas",
            "reason": f"Kamida {MIN_REQUIRED_FRAMES} ta rozilikli kadr va {MIN_REQUIRED_STORES} ta do'kon kerak",
            "details": gate,
        }

    if not Path(data_yaml).exists():
        return {"status": "yetarli emas", "reason": f"Dataset YAML topilmadi: {data_yaml}"}

    try:
        from ultralytics import YOLO  # type: ignore
    except Exception as exc:
        return {"status": "tayyor_kutubxona_yoq", "reason": f"ultralytics o'rnatilmagan: {exc}", "details": gate}

    model = YOLO("yolo11n.pt")
    results = model.train(data=data_yaml, epochs=epochs, imgsz=imgsz, project=out_dir, name="item_bag_v1")
    return {"status": "o'qitildi", "save_dir": str(getattr(results, "save_dir", out_dir))}
