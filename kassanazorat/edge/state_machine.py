from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


def point_in_polygon(point: Tuple[float, float], polygon: List[Tuple[int, int]]) -> bool:
    """Ray-casting point-in-polygon check (pure Python, camera-independent)."""
    x, y = point
    n = len(polygon)
    if n < 3:
        return False
    inside = False
    p1x, p1y = polygon[0]
    for i in range(1, n + 1):
        p2x, p2y = polygon[i % n]
        if min(p1y, p2y) < y <= max(p1y, p2y) and x <= max(p1x, p2x):
            if p1y != p2y:
                xinters = (y - p1y) * (p2x - p1x) / (p2y - p1y) + p1x
            else:
                xinters = p1x
            if p1x == p2x or x <= xinters:
                inside = not inside
        p1x, p1y = p2x, p2y
    return inside


@dataclass
class TrackObservation:
    track_id: int
    centroid: Tuple[float, float]
    confidence: float = 0.85


@dataclass
class StateMachineEvent:
    event_type: str
    confidence: float
    zone_path: List[str]
    track_id: int
    ts_sec: float


@dataclass
class _TrackMemory:
    last_green_ts: Optional[float] = None
    visited_green: bool = False
    emitted_bypass: bool = False


class ZoneStateMachine:
    """Pure state machine for 'green (scanner) -> red (bag)' sequence & bypass_scan detection."""

    def __init__(
        self,
        green_polygon: List[Tuple[int, int]],
        red_polygon: List[Tuple[int, int]],
        scan_window_seconds: float = 3.0,
        debounce_seconds: float = 2.5,
    ):
        self.green_polygon = green_polygon
        self.red_polygon = red_polygon
        self.scan_window_seconds = scan_window_seconds
        self.debounce_seconds = debounce_seconds
        self.tracks: Dict[int, _TrackMemory] = {}
        self.last_global_green_ts: Optional[float] = None
        self.last_emitted_ts: Optional[float] = None

    def update(self, observations: List[TrackObservation], ts_sec: float) -> List[StateMachineEvent]:
        emitted: List[StateMachineEvent] = []
        for obs in observations:
            mem = self.tracks.setdefault(obs.track_id, _TrackMemory())
            in_green = point_in_polygon(obs.centroid, self.green_polygon)
            in_red = point_in_polygon(obs.centroid, self.red_polygon)

            if in_green:
                mem.last_green_ts = ts_sec
                mem.visited_green = True
                self.last_global_green_ts = ts_sec

            if in_red and not mem.emitted_bypass:
                track_scanned = (
                    mem.visited_green
                    and mem.last_green_ts is not None
                    and (ts_sec - mem.last_green_ts) <= self.scan_window_seconds
                )
                global_scanned = (
                    self.last_global_green_ts is not None
                    and (ts_sec - self.last_global_green_ts) <= self.scan_window_seconds
                )

                if not track_scanned and not global_scanned:
                    # Debounce: avoid emitting duplicate bypass events too close in time
                    if self.last_emitted_ts is None or (ts_sec - self.last_emitted_ts) >= self.debounce_seconds:
                        mem.emitted_bypass = True
                        self.last_emitted_ts = ts_sec
                        emitted.append(
                            StateMachineEvent(
                                event_type="bypass_scan",
                                confidence=round(min(0.99, max(0.5, obs.confidence)), 2),
                                zone_path=["red"],
                                track_id=obs.track_id,
                                ts_sec=ts_sec,
                            )
                        )
        return emitted
