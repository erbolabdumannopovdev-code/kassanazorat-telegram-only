# KassaNazorat API Hujjati (v2.0)

Barcha xato javoblari yagona formatda qaytadi:
```json
{
  "error": { "code": "http_403", "message": "...", "details": null },
  "request_id": "..."
}
```

## 1. Auth va RBAC
Rollar: `owner`, `manager`, `auditor`, `viewer`.
- `POST /api/v2/auth/login` — `{ email, password }` -> `{ access_token, refresh_token, user }`
- `POST /api/v2/auth/refresh` — `{ refresh_token }` -> `{ access_token }`
- `GET /api/v2/auth/me` — Joriy foydalanuvchi profili

## 2. Edge Ingest & Jonli Oqim
- `POST /ingest/events` — Batch/single hodisalar (`X-Device-Id`, `X-Signature`, `X-Timestamp`)
- `POST /api/v1/events` — Orqaga mos (legacy) bitta hodisa endpointi
- `GET /api/v2/events/stream` — Server-Sent Events (SSE) jonli oqimi
- `WS /ws/events` — WebSocket jonli oqimi

## 3. Hodisalar, Tekshirish va Eksport
- `GET /api/v2/events` — Filtr (`register_id`, `type`, `review_status`, `verdict`, `q`), pagination (`page`, `page_size`)
- `POST /api/v2/events/{event_id}/review` (`owner`, `manager`, `auditor`) — `{ verdict: "tasdiqlandi" | "notogri_signal", comment, assigned_to }` (`audit_log` ga yoziladi)
- `POST /api/v2/events/bulk-review` (`owner`, `manager`, `auditor`) — Ommaviy tasdiqlash
- `GET/POST /api/v2/saved-filters` — Saqlangan filtrlar
- `GET /api/v2/events/export?format=csv|json|xlsx` — CSV (formula-injection himoyasi bilan), JSON va XLSX eksport

## 4. POS Integratsiya
- `POST /api/v1/pos/receipts` — Universal JSON chek webhook
- `POST /api/v2/pos/upload` (`owner`, `manager`, `auditor`) — CSV/XLSX cheklar yuklash
- `POST /api/v2/pos/mock` (`owner`, `manager`) — Sintetik cheklar generatori
- `POST /api/v2/pos/reconcile` (`owner`, `manager`, `auditor`) — Sof moslashtirish (`Mos`, `Chekda yo'q`, `Chek bor, video yo'q`, `Summa farqi`)
- `GET /api/v2/pos/matches` — Moslashtirish natijalari

## 5. Baholash, Tavsiyalar, Kassirlar va PDF Hisobotlar
- `GET /api/v2/evaluation/accuracy` — Precision, FPR, tasdiqlash foizi (namuna < `min_eval_samples` bo'lsa `"o'lchanmagan"`)
- `GET /api/v2/evaluation/pilot-criteria` — Pilot mezoni (`tasdiqlangan >= 70%`, `notogri < 20%`)
- `GET /api/v2/evaluation/recommendations` — Qoidaga asoslangan sozlash tavsiyalari
- `GET /api/v2/cashiers/stats` — Kassir statistikasi (`"warning": "signal isbot emas"` maydoni bilan)
- `GET /api/v2/reports/summary.pdf?period=weekly|monthly` — Haftalik/oylik PDF hisobot
- `GET /api/v2/reports/shift.pdf` — Smena hisoboti PDF
- `GET /api/v2/reports/invoice.pdf` (`owner`) — Hisob-faktura PDF

## 6. Telegram, Pilot, Billing, Sozlamalar va Ops
- `POST /api/v2/telegram/webhook` — `/today`, `/top`, `/last`, inline `confirm:<id>` / `false:<id>`
- `GET/POST /api/v2/alert-rules` — Ogohlantirish qoidalari (`active_hours`, `quiet_hours`, `dedup_window_sec`)
- `POST /api/v1/pilots` — Pilot arizasi (bazaga saqlanadi + Telegram bildirishnoma)
- `GET /api/v2/pilots`, `PATCH /api/v2/pilots/{id}/status` (`owner`, `manager`) — `yangi|aloqada|pilot|rad`
- `GET /api/v2/billing/plans`, `POST /api/v2/billing/checkout` (`owner`) — Starter/Pro/Chain, yillikda 2 oy bepul, Payme/Click/Uzum `sandbox`
- `GET/PUT /api/v2/settings`, `POST /api/v2/retention/run`, `GET /api/v2/organization/export`, `DELETE /api/v2/organization/data` (`owner`)
- `GET /api/v2/audit-log` (`owner`, `auditor`)
- `GET /health`, `GET /metrics` (Prometheus)
