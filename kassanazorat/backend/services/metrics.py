import asyncio
import json
import logging
from collections import defaultdict
from typing import Any, Dict, List


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%SZ"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        return json.dumps(payload, ensure_ascii=False)


def get_logger(name: str = "kassanazorat") -> logging.Logger:
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)
    return logger


class MetricsRegistry:
    def __init__(self) -> None:
        self.counters: Dict[str, int] = defaultdict(int)

    def inc(self, name: str, amount: int = 1) -> None:
        self.counters[name] += amount

    def render_prometheus(self) -> str:
        lines: List[str] = []
        for k, v in sorted(self.counters.items()):
            lines.append(f"# TYPE {k} counter")
            lines.append(f"{k} {v}")
        return "\n".join(lines) + "\n"


metrics = MetricsRegistry()


class EventBroadcaster:
    """In-memory pub/sub for SSE & WebSocket live event streaming."""

    def __init__(self) -> None:
        self.subscribers: List[asyncio.Queue] = []

    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=100)
        self.subscribers.append(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        if q in self.subscribers:
            self.subscribers.remove(q)

    def publish_sync(self, event_dict: Dict[str, Any]) -> None:
        for q in list(self.subscribers):
            try:
                q.put_nowait(event_dict)
            except asyncio.QueueFull:
                pass


broadcaster = EventBroadcaster()
