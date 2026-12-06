# KassaNazorat — Ishonchlilik, DR Rejasi va Pentest Checklist

## 1. RPO / RTO Maqsadlari
- **RPO (Recovery Point Objective):** 15 daqiqa (PostgreSQL WAL / muntazam snapshot).
- **RTO (Recovery Time Objective):** 60 daqiqa (Docker Compose + oxirgi backup'dan tiklash).

## 2. Xavfsizlik va Pentest Checklist
- [x] Barcha parollar `argon2` / `scrypt` bilan xeshlanadi.
- [x] Maxfiy maydonlar (`bot_token`, `device_secret`, `totp_secret`) Fernet bilan shifrlanadi.
- [x] `audit_log` SHA-256 hash zanjiri (`/api/v2/security/audit-verify`).
- [x] Edge so'rovlari `HMAC-SHA256` + `X-Timestamp` replay himoyasi bilan tekshiriladi.
- [x] CSV/XLSX eksportida formula-injection (`=,+,-,@,\t,\r`) escape qilinadi.
- [ ] Tashqi mustaqil pentest va 1 000 kassa yuklama sinovi (`o'lchanmagan`).
