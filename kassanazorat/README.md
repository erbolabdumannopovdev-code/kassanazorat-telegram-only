# KassaNazorat

O'zbekistondagi do'kon, minimarket va dorixonalar uchun **Edge-AI** asosidagi kassa xavfsizligi va navbat monitoringi tizimi.

## Imkoniyatlar
- **Edge tahlil (`edge/`):** OpenCV MOG2 yordamida yashil (skaner) va qizil (paket) zonalaridagi harakatni tahlil qilib, tovar skanerdan o'tmay paketga tushishini (`bypass_scan`) aniqlaydi; YOLO11n interfeysi (va OpenCV HOG zaxirasi) orqali 5+ kishilik navbatni (`queue_long`) sanaydi; dalil rasmlarini `GaussianBlur` bilan xiralashtiradi (`blurred: true`).
- **Xavfsiz Backend (`backend/`):** FastAPI + SQLite. `docs/contract.md` shartnomasi asosida `X-Signature` (HMAC-SHA256) va `X-Device-Id` tekshiruvi, `event_id` bo'yicha idempotentlik, POS chek webhook'i va `pos_mismatch` aniqlash, pilot arizalarini bazaga saqlash (`POST /api/v1/pilots`), smena reytingi, CSV/JSON eksport, ROI kalkulyator va Telegram xabarnoma jurnali.
- **Veb boshqaruv paneli (`web/` va `frontend-next/`):** 3 kassali monitor, 4 stsenariyli simulyator, hodisalar jurnali, smena reytingi, POS chek auditi, ROI kalkulyator, Telegram sozlamalari, pilotga ariza formasi va Presenter rejimi.

## Ishga tushirish va testlar

```bash
# Testlarni ishga tushirish (Backend + Edge + Veb)
python3 -m unittest discover -s tests -v

# FastAPI server va HTML/CSS/JS veb-panelni ishga tushirish
python3 -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Server ishga tushgach: `http://127.0.0.1:8000/` (veb panel) va `http://127.0.0.1:8000/docs` (Swagger API).

## Cheklovlar (ochiq va halol holat)
- **Real aniqlik: o'lchanmagan.** Do'kon/dorixona sharoitidagi real kamera yozuvlari ustida precision/recall hali o'lchanmagan.
- POS integratsiya hozircha standart webhook (`POST /api/v1/pos/receipts`) ko'rinishida; muayyan 1C/Poster/iiko konnektorlari hali ulanmagan.
- Telegram xabarnomalari `bot_token` kiritilmaganda xavfsiz simulyatsiya rejimida jurnalga yoziladi.


## Bepul hosting (Render) va Keep-Alive
- Render bepul tarifida servis 15 daqiqa harakatsizlikdan keyin uyquga ketadi (birinchi so'rov `~30–60` soniyada uyg'onadi).
- `web/auth.js` birinchi so'rov sekinlashsa avtomatik *"Server uyg'onmoqda..."* yuklanish holatini ko'rsatadi.
- Uyg'onib turish (keep-alive) uchun UptimeRobot'da har `10–14` daqiqada `GET /health` ga so'rov yuborishni sozlang.

## Qarorlar
- **Ma'lumotlar bazasi:** Tashqi DB server talab qilmasligi uchun SQLite (`data/kassanazorat.db`) tanlandi va `KASSANAZORAT_DB_PATH` orqali test izolyatsiyasi qo'shildi.
- **Veb interfeys:** Sandbox muhitida `npm install` cheklangani sababli ishlaydigan HTML/CSS/JS panel FastAPI orqali to'g'ridan-to'g'ri uzatildi, Next.js (Tailwind + Framer Motion) kodi esa `frontend-next/` papkasida alohida saqlandi.
- **Edge navbat detektori:** `ultralytics` og'irliklari bo'lmagan muhitda ham tizim ishlashi uchun `QueueDetector` sinfiga OpenCV HOG zaxira detektori qo'shildi.
- **POS nomuvofiqlik oynasi:** `bypass_scan` hodisasi qayd etilganda ±15 soniya ichida mos `register_id` bo'yicha POS chek topilmasa avtomatik `pos_mismatch` hodisasi yaratilishi belgilandi.
- **Qurilma kalitlari:** Demo va testlar darhol ishlashi uchun `kassa-1..3` qurilmalari standart dev kalitlar bilan (`EDGE_SECRET_1..3` orqali almashtiriladigan) bazaga seed qilindi.
- **Audio maxfiyligi (Bosqich A):** Skaner ovozi detektori faqat 2000–4500 Hz chastota energiyasini tekshiradi, audio/nutq diskka yozilmaydi.
- **POS-Only anomaliya (Bosqich B):** Tashqi ML kutubxonaga bog'liq bo'lmaslik uchun robust Z-score (Median + MAD) sof Python'da yozildi.
- **NL-to-SQL xavfsizligi (Bosqich C):** Foydalanuvchi savollaridan xavfsiz read-only `SELECT` shablonlariga xaritalash qo'llandi (erkin SQL bajarilmaydi).
- **2FA va Audit Log (Bosqich H):** TOTP RFC 6238 va SHA-256 hash-zanjiri tashqi kutubxonasiz stdlib (`hmac`/`hashlib`) orqali amalga oshirildi.
- **Promo-kod xavfsizligi:** Promo-kodlar SHA-256 hash sifatida saqlanadi, 5 ta noto'g'ri urinishda 5 daqiqalik bloklash qo'llanadi va `INTERNAL_TEST` obunalari MRR hisobidan chiqariladi.
- **Demo va Production ajratilishi:** `APP_MODE=demo|production` joriy qilindi; `APP_ENV=production` da `APP_MODE=demo` yoki `dev-` kalitlar bilan ishga tushish `RuntimeError` bilan bloklanadi.
- **Seed parollari xavfsizligi:** `backend/seed.py` da statik parollar olib tashlandi, har seed'da `secrets.token_urlsafe(12)` bilan tasodifiy parollar yaratilib bir marta konsolga chiqariladi.
- **Ishga tushirish va Pilot Operatsiyalari:** Caddy HTTPS (`docker-compose.prod.yml`), ochiq `/status` sahifasi, roziliksiz dataset eksportini `403` bilan bloklash va `3` kun faolsiz mijozlarni `churn-risks` orqali aniqlash tanlandi.
- **Investor materiallari:** 13 slaydli ikki tilli pitch deck (PPTX+PDF), 36 oylik to'liq formulali XLSX moliyaviy model (`CHOOSE` stsenariy kaliti bilan), 25 ta Q&A va `CLAIMS.md` tayyorlandi.
- **Auth va Bepul Hosting:** SMTP o'rniga HTTP API (`Resend`/`Brevo`) + Console `EmailSender`, birlamchi Telegram `/start` OTP tasdiqlash, `httpOnly` cookie refresh rotatsiyasi/reuse detection va Render cold-start UI holati qo'shildi.
- **Render Deploy:** `normalize_database_url` (`postgresql+psycopg://`), startda majburiy `alembic upgrade head`, Render uyqusidan uyg'onish uchun Telegram Webhook (`setWebhook`) va `sync: false` sirli `render.yaml` tanlandi.
