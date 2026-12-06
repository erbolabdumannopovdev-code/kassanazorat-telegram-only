# KassaNazorat — Tizim Auditi (AUDIT.md) — Yangilangan Holat

## 1. Avtomatik tekshiruv vositalari natijasi

| Tekshiruv | Holat | Natija / Izoh |
|---|---|---|
| `make test` (`unittest discover`) | **O'TDI** | Barcha testlar (1-bosqich, 2-bosqich, promo, demo/production rejimlar) o'tdi |
| `make audit` (`eslint` + sirlar skaneri) | **O'TDI** | `ESLINT OK`, kodda hardcode parol yo'q |
| `scripts/smoke.sh` (jonli uvicorn) | **O'TDI** | Barcha 8 ta endpoint `OTDI` |
| `backend/alembic/versions/` | **O'TDI** | 1 ta yagona head (`0001_initial_schema.py`) |
| `ruff`, `mypy`, `pytest`, `bandit`, `pip-audit`, `tsc`, `next build`, `playwright`, `docker`, `gitleaks` | **TEKSHIRILMAGAN** | Offline sandbox VMda o'rnatilmagan (`KNOWN_ISSUES.md` ga qarang) |

## 2. Topilgan muammolar va tuzatish holati

| ID | Fayl:qator | Og'irlik | Tavsif | Tuzatish holati |
|---|---|---|---|---|
| **AUD-01** | `backend/seed.py:20-23`, `docs/sdk/postman_collection.json:16` | **Kritik** | Hardcode demo parollar olib tashlandi; `secrets.token_urlsafe(12)` bilan tasodifiy generatsiya qilinib konsolga bir marta chiqariladi. | **TUZATILDI** |
| **AUD-02** | `backend/config.py`, `backend/main.py` | **Yuqori** | `APP_MODE=demo|production` va `validate_production_safety()` (production'da demo rejim yoki dev kalitni bloklash) qo'shildi. | **TUZATILDI** |
| **AUD-03** | `backend/main.py` | **Yuqori** | `/static/*`, `/`, `/health`, `/metrics` API rate limiter'dan ozod qilindi (`429` xatosi bartaraf etildi). | **TUZATILDI** |
| **AUD-04** | `web/i18n.js` | **O'rta** | `uz`, `ru`, `en` kalitlari to'liq tenglashtirildi va `test_i18n_keys_parity_uz_ru_en` testi qo'shildi. | **TUZATILDI** |
| **AUD-05** | `web/index.html`, `web/app.js` | **O'rta** | `DEMO REJIM: sintetik ma'lumot` banneri, 7 rolli `Demo kirish` va `Reset` tugmalari qo'shildi. | **TUZATILDI** |
| **AUD-06** | `docker-compose.yml`, `docker-compose.prod.yml`, `Makefile`, `scripts/` | **O'rta** | `edge-simulator` servisi, Caddy HTTPS compose, `make up/e2e/audit/smoke`, `gen-secrets.sh`, `smoke.sh`, `docs/deploy.md` qo'shildi. | **TUZATILDI** |
| **AUD-07** | `backend/main.py` | **Past** | `/api/v2/features`, `/api/v2/auth/demo-login`, `/api/v2/demo/reset` endpointlari qo'shildi. | **TUZATILDI** |
