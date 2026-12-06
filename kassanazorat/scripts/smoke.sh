#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${1:-http://127.0.0.1:8000}"

python3 - << EOF
import httpx, sys

base = "$BASE_URL".rstrip("/")
checks = [
    ("GET", "/health", 200),
    ("GET", "/", 200),
    ("GET", "/api/v1/registers", 200),
    ("GET", "/api/v2/features", 200),
    ("POST", "/api/v2/auth/demo-login?role=owner", 200),
    ("POST", "/api/v1/simulator/trigger", 200),
    ("GET", "/api/v2/events", 200),
    ("GET", "/metrics", 200),
]

failed = 0
print(f"{'ENDPOINT':42s} | {'STATUS':6s} | NATIJA")
print("-" * 65)
for method, path, exp in checks:
    try:
        if method == "GET":
            r = httpx.get(base + path, timeout=5.0)
        elif path == "/api/v1/simulator/trigger":
            r = httpx.post(base + path, json={"scenario": "bypass_scan", "register_id": "kassa-1"}, timeout=5.0)
        else:
            r = httpx.post(base + path, timeout=5.0)
        ok = r.status_code == exp
        if not ok:
            failed += 1
        print(f"{method + ' ' + path:42s} | {r.status_code:<6d} | {'OTDI' if ok else 'YIQILDI'}")
    except Exception as exc:
        failed += 1
        print(f"{method + ' ' + path:42s} | ERR    | YIQILDI ({exc})")

sys.exit(1 if failed else 0)
EOF
