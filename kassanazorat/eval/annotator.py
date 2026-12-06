"""Simple web-based timeline event annotation tool + YAML ground-truth saver."""

import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Dict, List

import yaml


ANNOTATOR_HTML = """<!DOCTYPE html>
<html lang="uz">
<head>
  <meta charset="utf-8" />
  <title>KassaNazorat — Video Yorliqlash Vositasi</title>
  <style>
    body{font-family:sans-serif;max-width:860px;margin:30px auto;padding:0 16px;background:#F4F6FA;color:#0F172A}
    .card{background:#fff;border:1px solid #CBD5E1;border-radius:10px;padding:18px;margin-bottom:14px}
    input,select,button{padding:8px 10px;margin:4px;border-radius:6px;border:1px solid #94A3B8}
    button{background:#0F766E;color:#fff;border:none;cursor:pointer}
    table{width:100%;border-collapse:collapse;margin-top:10px}
    th,td{border-bottom:1px solid #E2E8F0;padding:8px;text-align:left}
  </style>
</head>
<body>
  <h2>KassaNazorat — Timeline Yorliqlash</h2>
  <div class="card">
    <label>Do'kon ID: <input id="store_id" value="store-pilot-01"></label>
    <label>Kassa: <input id="reg_id" value="kassa-1"></label>
    <label>Yorliqlovchi: <input id="annotator_id" value="annotator-1"></label>
    <label><input type="checkbox" id="consent" checked> Rozilik tasdiqlangan</label>
  </div>
  <div class="card">
    <input id="ts_start" type="number" step="0.5" placeholder="Boshlanish (sek)" value="10">
    <input id="ts_end" type="number" step="0.5" placeholder="Tugash (sek)" value="13">
    <select id="ev_type"><option value="bypass_scan">bypass_scan</option><option value="queue_long">queue_long</option></select>
    <select id="reason_tag">
      <option value="none">Sabab tegi (ixtiyoriy)</option>
      <option value="yoruglik">yoruglik</option>
      <option value="tosilish">tosilish</option>
      <option value="burchak">burchak</option>
      <option value="tirbandlik">tirbandlik</option>
    </select>
    <button onclick="addEv()">Hodisa qo'shish</button>
    <button onclick="saveYaml()">YAML saqlash</button>
  </div>
  <div class="card">
    <table><thead><tr><th>Vaqt</th><th>Tur</th><th>Sabab</th></tr></thead><tbody id="rows"></tbody></table>
    <pre id="out"></pre>
  </div>
<script>
const events = [];
function addEv(){
  events.push({
    ts_start: Number(document.getElementById('ts_start').value),
    ts_end: Number(document.getElementById('ts_end').value),
    type: document.getElementById('ev_type').value,
    reason_tag: document.getElementById('reason_tag').value
  });
  document.getElementById('rows').innerHTML = events.map(e => `<tr><td>${e.ts_start}-${e.ts_end}s</td><td>${e.type}</td><td>${e.reason_tag}</td></tr>`).join('');
}
async function saveYaml(){
  const res = await fetch('/save', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({
      store_id: document.getElementById('store_id').value,
      register_id: document.getElementById('reg_id').value,
      annotator_id: document.getElementById('annotator_id').value,
      consent_verified: document.getElementById('consent').checked,
      events
    })
  });
  document.getElementById('out').textContent = await res.text();
}
</script>
</body>
</html>"""


def save_ground_truth_yaml(payload: Dict[str, Any], out_dir: str = "eval/datasets") -> Path:
    if not payload.get("consent_verified", False):
        raise ValueError("Rozilik (consent_verified=true) bo'lmasa ground truth saqlanmaydi")
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    store_id = payload.get("store_id", "store-unknown")
    ann_id = payload.get("annotator_id", "ann-1")
    out_path = Path(out_dir) / f"{store_id}_{ann_id}.yaml"
    out_path.write_text(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return out_path


class AnnotatorHandler(BaseHTTPRequestHandler):
    out_dir = "eval/datasets"

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(ANNOTATOR_HTML.encode("utf-8"))

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length).decode("utf-8"))
        try:
            saved = save_ground_truth_yaml(body, self.out_dir)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"saved": str(saved)}).encode("utf-8"))
        except Exception as exc:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(exc)}).encode("utf-8"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="KassaNazorat Web Video Annotator")
    parser.add_argument("--port", type=int, default=8095)
    parser.add_argument("--out-dir", default="eval/datasets")
    args = parser.parse_args()
    AnnotatorHandler.out_dir = args.out_dir
    print(f"Yorliqlash vositasi: http://127.0.0.1:{args.port}/")
    HTTPServer(("127.0.0.1", args.port), AnnotatorHandler).serve_forever()
