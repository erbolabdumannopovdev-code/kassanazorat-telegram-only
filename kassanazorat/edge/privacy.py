import base64
from typing import Any, Dict

import cv2
import numpy as np


def prepare_evidence(
    frame: np.ndarray,
    send_thumbnail: bool = False,
    blur_faces: bool = True,
    max_width: int = 320,
) -> Dict[str, Any]:
    """Privacy-first evidence builder: never writes video to disk; thumbnail disabled by default."""
    if not send_thumbnail:
        return {"thumbnail_b64": None, "blurred": True}

    h, w = frame.shape[:2]
    resized = frame
    if w > max_width:
        scale = max_width / float(w)
        resized = cv2.resize(frame, (max_width, int(h * scale)))

    output = cv2.GaussianBlur(resized, (31, 31), 0) if blur_faces else resized
    ok, buf = cv2.imencode(".jpg", output, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
    b64 = base64.b64encode(buf.tobytes()).decode("ascii") if ok else None
    return {"thumbnail_b64": b64, "blurred": bool(blur_faces)}
