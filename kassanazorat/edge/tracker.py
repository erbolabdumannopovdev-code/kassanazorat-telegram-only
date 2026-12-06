from collections import OrderedDict
from typing import Dict, List, Tuple

import numpy as np


class CentroidTracker:
    """Lightweight centroid tracker assigning persistent IDs to moving blobs."""

    def __init__(self, max_disappeared: int = 12, max_distance: float = 80.0):
        self.next_object_id = 1
        self.objects: OrderedDict[int, Tuple[float, float]] = OrderedDict()
        self.disappeared: Dict[int, int] = {}
        self.max_disappeared = max_disappeared
        self.max_distance = max_distance

    def register(self, centroid: Tuple[float, float]) -> int:
        obj_id = self.next_object_id
        self.objects[obj_id] = centroid
        self.disappeared[obj_id] = 0
        self.next_object_id += 1
        return obj_id

    def deregister(self, obj_id: int) -> None:
        self.objects.pop(obj_id, None)
        self.disappeared.pop(obj_id, None)

    def update(self, rects: List[Tuple[int, int, int, int]]) -> Dict[int, Tuple[float, float]]:
        if len(rects) == 0:
            for obj_id in list(self.disappeared.keys()):
                self.disappeared[obj_id] += 1
                if self.disappeared[obj_id] > self.max_disappeared:
                    self.deregister(obj_id)
            return dict(self.objects)

        input_centroids = [((x1 + x2) / 2.0, (y1 + y2) / 2.0) for (x1, y1, x2, y2) in rects]
        if len(self.objects) == 0:
            for c in input_centroids:
                self.register(c)
            return dict(self.objects)

        obj_ids = list(self.objects.keys())
        obj_centroids = np.array(list(self.objects.values()), dtype=np.float32)
        inp_arr = np.array(input_centroids, dtype=np.float32)

        dists = np.linalg.norm(obj_centroids[:, None, :] - inp_arr[None, :, :], axis=2)
        rows = dists.min(axis=1).argsort()
        cols = dists.argmin(axis=1)[rows]

        used_rows = set()
        used_cols = set()

        for row, col in zip(rows, cols):
            if row in used_rows or col in used_cols:
                continue
            if dists[row, col] > self.max_distance:
                continue
            obj_id = obj_ids[row]
            self.objects[obj_id] = input_centroids[col]
            self.disappeared[obj_id] = 0
            used_rows.add(row)
            used_cols.add(col)

        for row in set(range(len(obj_ids))) - used_rows:
            obj_id = obj_ids[row]
            self.disappeared[obj_id] += 1
            if self.disappeared[obj_id] > self.max_disappeared:
                self.deregister(obj_id)

        for col in set(range(len(input_centroids))) - used_cols:
            self.register(input_centroids[col])

        return dict(self.objects)


def _bbox_iou(a: Tuple[float, float, float, float], b: Tuple[float, float, float, float]) -> float:
    x1 = max(a[0], b[0])
    y1 = max(a[1], b[1])
    x2 = min(a[2], b[2])
    y2 = min(a[3], b[3])
    inter = max(0.0, x2 - x1) * max(0.0, y2 - y1)
    if inter <= 0.0:
        return 0.0
    area_a = max(1.0, (a[2] - a[0]) * (a[3] - a[1]))
    area_b = max(1.0, (b[2] - b[0]) * (b[3] - b[1]))
    return inter / (area_a + area_b - inter)


class ByteTracker:
    """Two-stage ByteTrack-style IoU + velocity tracker (high-conf first, low-conf second)."""

    def __init__(self, track_thresh: float = 0.5, match_thresh: float = 0.25, max_lost: int = 15):
        self.track_thresh = track_thresh
        self.match_thresh = match_thresh
        self.max_lost = max_lost
        self.next_id = 1
        self.tracks: Dict[int, Dict[str, object]] = {}

    def update(self, detections: List[Tuple[int, int, int, int, float]]) -> Dict[int, Tuple[float, float]]:
        high = [d for d in detections if d[4] >= self.track_thresh]
        low = [d for d in detections if d[4] < self.track_thresh]

        # Predict next bbox using simple velocity
        for tr in self.tracks.values():
            bx = tr["bbox"]
            vx, vy = tr["vel"]  # type: ignore
            tr["pred_bbox"] = (bx[0] + vx, bx[1] + vy, bx[2] + vx, bx[3] + vy)  # type: ignore

        matched_ids = set()

        def _associate(pool: List[Tuple[int, int, int, int, float]], candidates: List[int]) -> List[Tuple[int, int, int, int, float]]:
            unmatched_dets = []
            used_tracks = set()
            for det in pool:
                best_tid = None
                best_iou = self.match_thresh
                db = (float(det[0]), float(det[1]), float(det[2]), float(det[3]))
                for tid in candidates:
                    if tid in used_tracks:
                        continue
                    iou = _bbox_iou(self.tracks[tid]["pred_bbox"], db)  # type: ignore
                    if iou >= best_iou:
                        best_iou = iou
                        best_tid = tid
                if best_tid is not None:
                    old = self.tracks[best_tid]["bbox"]  # type: ignore
                    ocx, ocy = (old[0] + old[2]) / 2.0, (old[1] + old[3]) / 2.0
                    ncx, ncy = (db[0] + db[2]) / 2.0, (db[1] + db[3]) / 2.0
                    self.tracks[best_tid]["vel"] = (ncx - ocx, ncy - ocy)
                    self.tracks[best_tid]["bbox"] = db
                    self.tracks[best_tid]["lost"] = 0
                    used_tracks.add(best_tid)
                    matched_ids.add(best_tid)
                else:
                    unmatched_dets.append(det)
            return unmatched_dets

        rem_high = _associate(high, list(self.tracks.keys()))
        unmatched_tracks = [tid for tid in self.tracks if tid not in matched_ids]
        _associate(low, unmatched_tracks)

        for tid in list(self.tracks.keys()):
            if tid not in matched_ids:
                self.tracks[tid]["lost"] = int(self.tracks[tid]["lost"]) + 1  # type: ignore
                if int(self.tracks[tid]["lost"]) > self.max_lost:  # type: ignore
                    self.tracks.pop(tid, None)

        for det in rem_high:
            db = (float(det[0]), float(det[1]), float(det[2]), float(det[3]))
            self.tracks[self.next_id] = {"bbox": db, "pred_bbox": db, "vel": (0.0, 0.0), "lost": 0}
            self.next_id += 1

        out: Dict[int, Tuple[float, float]] = {}
        for tid, tr in self.tracks.items():
            if int(tr["lost"]) == 0:  # type: ignore
                bx = tr["bbox"]  # type: ignore
                out[tid] = ((bx[0] + bx[2]) / 2.0, (bx[1] + bx[3]) / 2.0)
        return out
