# KassaNazorat — Auth, Xavfsizlik va Bepul Hosting Hisoboti (`AUTH_REPORT.md`)

## 1. Nima qo'shildi
- **SMTP siz `EmailSender` (`backend/services/email_sender.py`):**
  - `HttpApiEmailSender`: `EMAIL_PROVIDER=resend | brevo` va `EMAIL_API_KEY` orqali HTTP API bilan yuboradi.
  - `ConsoleEmailSender`: dev rejimida havolalarni logga chiqaradi.
  - Kalit yo'q bo'lsa email o'chiq bo'ladi, ro'yxatdan o'tish va parol tiklash **Telegram** (`/start` -> bir martalik 6 xonali kod) orqali ishlaydi. Production'da `EMAIL_API_KEY` ham, `TELEGRAM_BOT_TOKEN` ham bo'lmasa server ishga tushmay xato beradi.
- **To'liq Auth Router (`backend/routers/auth_full.py`):**
  - `/api/v2/auth/register` (ism, email/`+998` tel, 10+ belgili parol + zaif parollar rad etiladi, do'kon turi, shartlar roziligi vaqti, promo/referal, anti-enumeration).
  - `/api/v2/auth/verify-email`, `/api/v2/auth/telegram/request-code`, `/api/v2/auth/telegram/verify-code`, `/api/v2/auth/telegram-widget` (HMAC-SHA256).
  - `/api/v2/auth/login-v2` (5 xatodan keyin 15 daqiqa blok, Turnstile CAPTCHA tayyor, `remember_me` 30 kun, `httpOnly` + `SameSite=Lax` cookie, `kn_csrf`).
  - `/api/v2/auth/refresh-v2` (rotatsiya + **reuse detection** — eski token qayta ishlatilsa butun oila bekor qilinadi).
  - `/api/v2/auth/logout`, `/logout-all`, `/sessions`, `/forgot-password`, `/reset-password` (barcha sessiyalarni bekor qiladi), `/2fa/enable`, `/2fa/confirm` (QR URI + 8 zaxira kod), `/change-password`, `/change-email`.
  - `/api/v2/team/invite`, `/accept-invite`, `/members`, `PATCH /role`, `DELETE` (oxirgi `owner` o'chirilmaydi, tashkilotlar izolyatsiyasi), `/api/v2/cashier/my-events`.
- **Frontend (`web/auth.html`, `web/auth.js`, `backend/main.py`):**
  - `/register`, `/login`, `/verify-email`, `/forgot-password`, `/reset-password`, `/accept-invite`, `/account` sahifalari (bo'lingan ekran, bo'sh ijtimoiy dalil, parol kuchi, ko'rsatish/yashirish, 3 til `uz/ru/en`, `light/dark`, Render bepul tarifi uyg'onish banneri `~30–60s`).
  - Xavfsizlik sarlavhalari (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`, `Permissions-Policy`).

## 2. Haqiqiy test natijalari (VM muhitida o'lchangan)
- `make test` (`unittest`): **`43/43` test OK** (shu jumladan `tests/test_auth_full.py` dagi barcha auth, lockout, reuse detection, 2FA, Telegram widget, team invite va tashkilot izolyatsiyasi testlari).
- `make audit`: `eslint` (JS) va sirlar skaneri OK.

## 3. TEKSHIRILMAGAN narsalar
- **Real Resend / Brevo API** bilan jonli email yuborish (VM da tashqi internet va haqiqiy API kalit yo'q).
- **Real Telegram Login Widget** haqiqiy domen bilan brauzerda bosib tekshirish.
- **Cloudflare Turnstile** real kalit bilan jonli tekshirish.
- **`ruff`, `mypy`, `pytest`, `playwright`, `tsc`, `next build`** (VM da o'rnatilmagan).

## 4. Siz qo'lda qiladigan sozlamalar
1. `.env` da `EMAIL_PROVIDER=resend` (yoki `brevo`) + `EMAIL_API_KEY=...` **yoki** haqiqiy `TELEGRAM_BOT_TOKEN=...` kiriting.
2. Agar CAPTCHA kerak bo'lsa, Cloudflare'dan `TURNSTILE_SITE_KEY` va `TURNSTILE_SECRET_KEY` olib `.env` ga qo'ying.
3. Telegram Login Widget uchun `@BotFather` da `/setdomain` orqali domeningizni ulang va `.env` da `TELEGRAM_LOGIN_ENABLED=true` qiling.
4. Render bepul tarifida uyquga ketishini kamaytirish uchun UptimeRobot orqali har 10–14 daqiqada `GET /health` ni ping qiling.
