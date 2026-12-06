# KassaNazorat — Render.com (Bepul tarif) ga Deploy Yo'riqnomasi

## 1. GitHub'ga yuklash
1. Kompyuteringizda `.env`, `*.pem`, `*.key` fayllari `.gitignore` orqali chiqarilganini tekshiring (`git status` da `.env` ko'rinmasligi shart).
2. Loyihani GitHub'dagi shaxsiy (Private) repozitoriyga yuklang (`git push origin main`).

## 2. Render'da servis yaratish (`render.yaml` orqali)
1. [render.com](https://render.com) ga kiring -> **New +** -> **Blueprint**.
2. GitHub repozitoriyangizni tanlang — Render avtomatik `render.yaml` ni o'qiydi va 2 ta servis yaratadi:
   - `kassanazorat-backend` (Docker, `healthCheckPath: /health`, `free` plan)
   - `kassanazorat-web` (Next.js, `free` plan)
3. Shuningdek, Render'da **New + -> PostgreSQL (Free)** yarating va uning **Internal Database URL** ini nusxalang.

## 3. Environment o'zgaruvchilarini to'ldirish (`sync: false` sirlar)
`kassanazorat-backend` -> **Environment** bo'limiga kiring va quyidagilarni to'ldiring (hech qachon kodga yozmang!):
- `DATABASE_URL`: Render PostgreSQL'dan olingan `postgresql://...` havola (backend uni avtomatik `postgresql+psycopg://...` ga moslaydi).
- `JWT_SECRET` va `JWT_SECRET_KEY`: 32+ belgili tasodifiy kalit (`openssl rand -hex 32`).
- `DEVICE_HMAC_SECRET`: 32+ belgili tasodifiy kalit.
- `ENCRYPTION_KEY`: 32+ belgili tasodifiy kalit.
- `TELEGRAM_BOT_TOKEN`: `@BotFather` dan olingan token (ixtiyoriy, lekin `EMAIL_API_KEY` bo'lmasa majburiy).
- `TELEGRAM_ADMIN_CHAT_ID`: `@userinfobot` dan olingan admin chat ID.
- `EMAIL_API_KEY`: Resend/Brevo kaliti (ixtiyoriy; bo'lmasa Telegram tasdiqlash ishlaydi).
- `OWNER_EMAIL` va `PROMO_SEED_CODE`: o'z emailingiz va ichki sinov kodingiz.

`kassanazorat-web` -> **Environment**:
- `NEXT_PUBLIC_API_URL`: backend manzili (masalan, `https://kassanazorat-backend.onrender.com`). Bu faqat manzil, sir emas.

## 4. Birinchi deploy va `/health` tekshiruvi
1. **Manual Deploy -> Deploy latest commit** bosing.
2. Ishga tushishda `scripts/start.sh` avtomatik:
   - majburiy env o'zgaruvchilarini tekshiradi,
   - `alembic -c backend/alembic.ini upgrade head` migratsiyasini yurgizadi,
   - `RENDER_EXTERNAL_URL` + `TELEGRAM_BOT_TOKEN` bo'lsa Telegram `setWebhook` ni avtomatik o'rnatadi.
3. Tayyor bo'lgach `https://<backend-nomi>.onrender.com/health` ni oching (`{"status": "ok"}` qaytishi kerak).

## 5. Bepul tarifda uyquga ketish va uyg'onish
- Render bepul tarifida servis 15 daqiqa harakatsizlikdan keyin **uyquga ketadi**.
- Keyingi birinchi so'rovda uyg'onish **`~30–60 soniya`** vaqt oladi (frontendda yuklanish banneri ko'rsatiladi).
- Doimiy uyg'oq ushlab turish (keep-alive) uchun UptimeRobot'da har `10–14` daqiqada `GET https://<backend-nomi>.onrender.com/health` ga so'rov yuborishni sozlang.
- Telegram uchun **Webhook** tanlangan — xabar kelganda Render avtomatik uyg'onadi (long-polling uyquda to'xtab qolar edi).
