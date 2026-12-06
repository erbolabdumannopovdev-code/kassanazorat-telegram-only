"""Edge-simulator mode: sends synthetic events without a camera (for docker-compose / demos)."""

import argparse
import time

from edge.client import EdgeEventClient
from edge.config import load_edge_config


def run_simulator(config_path: str, interval_sec: float = 10.0, cycles: int = 0) -> None:
    cfg = load_edge_config(config_path)
    client = EdgeEventClient(cfg)
    scenarios = [
        ("device_health", 0.99, ["green", "red"], None),
        ("bypass_scan", 0.88, ["red"], None),
        ("queue_long", 0.91, [], 6),
    ]
    step = 0
    while True:
        etype, conf, zpath, qcnt = scenarios[step % len(scenarios)]
        ev = client.build_event(etype, conf, zpath, queue_count=qcnt)
        ok = client.send_event(ev)
        print(f"[edge-simulator] {etype} -> sent={ok} (queue={client.queue_size()})")
        client.flush_offline_queue()
        step += 1
        if cycles > 0 and step >= cycles:
            break
        time.sleep(interval_sec)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="KassaNazorat Edge Simulator")
    parser.add_argument("--config", default="edge/config.example.yaml")
    parser.add_argument("--interval", type=float, default=10.0)
    parser.add_argument("--cycles", type=int, default=0)
    args = parser.parse_args()
    run_simulator(args.config, args.interval, args.cycles)
