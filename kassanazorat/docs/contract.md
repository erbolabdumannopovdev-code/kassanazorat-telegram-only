# KassaNazorat — Hodisa Shartnomasi (Event Contract v2.0)

Ushbu hujjat **Edge**, **Backend** va **Frontend** qismlari o'rtasidagi rasmiy ma'lumot almashinuvi shartnomasini belgilaydi.

## 1. Umumiy tamoyillar

1. **Maxfiylik:** Video oqimi faqat do'kon ichidagi Edge qurilmasida qayta ishlanadi. Bulutga xom video yuborilmaydi; `event_evidence` jadvalida faqat bitta xiralashtirilgan (`blurred: true`) kadr (`thumbnail_b64`) saqlanadi.
2. **Idempotentlik:** Edge har bir hodisa uchun UUIDv4 `event_id` yaratadi. Bir xil `event_id` qayta yuborilsa, Backend dublikat yozmaydi (`duplicate: true`).
3. **Replay himoyasi (`POST /ingest/events`):** `X-Timestamp` sarlavhasi (ISO8601 UTC yoki Unix epoch soniya) ±300 soniyalik oyna ichida bo'lishi shart.

## 2. HTTP Sarlavhalar va HMAC-SHA256 Imzo

- `Content-Type: application/json`
- `X-Device-Id: <device_id>`
- `X-Signature: <hex_digest>` — `HMAC-SHA256(raw_body_bytes, device_secret)`
- `X-Timestamp: <ISO8601_UTC | unix_ts>` (`POST /ingest/events` uchun majburiy)

## 3. Hodisa (Event) sxemasi (Single va Batch)

`POST /ingest/events` bitta `Event` obyektini, `Event[]` massivini yoki `{"events": [...]}` batch paketini qabul qiladi:

```json
{
  "events": [
    {
      "event_id": "550e8400-e29b-41d4-a716-446655440000",
      "device_id": "edge-tashkent-01",
      "store_id": "store-chilonzor-01",
      "register_id": "kassa-1",
      "cashier_id": "csh-01",
      "shift_id": "shf-01",
      "type": "bypass_scan",
      "ts_start": "2026-12-04T15:10:00Z",
      "ts_end": "2026-12-04T15:10:03Z",
      "confidence": 0.87,
      "zone_path": ["green", "red"],
      "queue_count": null,
      "evidence": {
        "thumbnail_b64": null,
        "blurred": true
      },
      "meta": {
        "fps": 15.0,
        "model_version": "yolo11n+mog2-v1",
        "config_hash": "a1b2c3d4"
      }
    }
  ]
}
```
