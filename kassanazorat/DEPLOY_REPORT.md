# KassaNazorat — Render Deploy Hisoboti (`DEPLOY_REPORT.md`)

## 1. Tayyor qilingan qismlar (Tekshirilgan)
- **`DATABASE_URL` moslash (`backend/config.py`, `backend/alembic/env.py`):** Render beradigan `postgres://` va `postgresql://` manzillarini avtomatik `postgresql+psycopg://` (yoki `postgresql+asyncpg://`) ga aylantiruvchi `normalize_database_url` yozildi va testlandi.
- **Startup tekshiruvi (`backend/config.py`):** `validate_required_env()` production muhitida `DATABASE_URL`, `JWT_SECRET`, `DEVICE_HMAC_SECRET`, `ENCRYPTION_KEY` borligini tekshiradi va faqat yetishmayotgan **nomlarni** chiqarib to'xtaydi (qiymatlar hech qachon logga chiqmaydi).
- **Avtomatik migratsiya (`scripts/start.sh`, `backend/Dockerfile`):** Ishga tushishda `alembic -c backend/alembic.ini upgrade head` bajariladi; yiqilsa server to'xtaydi.
- **Telegram Webhook (`backend/services/telegram.py`, `backend/main.py`):** Render bepul tarifida uyqudan uyg'onish uchun **Webhook** tanlandi; startda `RENDER_EXTERNAL_URL` + `TELEGRAM_BOT_TOKEN` bo'lsa `setWebhook` avtomatik chaqiriladi.
- **`render.yaml`:** Backend (Docker, `healthCheckPath: /health`, `PORT`, `CORS_ORIGINS`) va Next.js web (`NEXT_PUBLIC_API_URL`, sir emas) servislari, barcha sirlar `sync: false` bilan.
- **Skriptlar va hujjatlar:** `scripts/check-env.sh` (qiymatlarsiz tekshiruv), `docs/render-deploy.md`, `.gitignore` (`.env`, `.env.*`, `*.pem`, `*.key`, `*.p12`, `*.pfx`).
- **Testlar:** `make test` (`47/47` unittest OK) va `make audit` (`eslint` + sirlar skaneri OK).

## 2. TEKSHIRILMAGAN narsalar
- **`gitleaks`:** VM da `gitleaks` o'rnatilmagan va loyiha papkasida `.git` tarixi yo'q (`git` bilan lokalda `gitleaks detect` yurgizish tavsiya etiladi).
- **`next build` (`frontend-next/`):** VM da `node_modules` va tashqi `npm install` cheklangani uchun `next build` bajarilmadi.
- **Jonli Render deploy va PostgreSQL migratsiyasi:** Render'ning haqiqiy serverida deploy qilib `/health` va `setWebhook` jonli tekshirilmagan.

## 3. Siz qo'lda qiladigan ishlar
1. Loyihani GitHub repozitoriyga yuklang (`.env` kirmaganini `git status` da tekshiring).
2. Render'da **Blueprint** orqali `render.yaml` ni ulang va PostgreSQL (Free) yarating.
3. Render Dashboard -> Environment'da barcha `sync: false` sirlarni (`DATABASE_URL`, `JWT_SECRET`, `JWT_SECRET_KEY`, `DEVICE_HMAC_SECRET`, `ENCRYPTION_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ADMIN_CHAT_ID`) kiriting.
4. Deploy tugagach `/health` ni tekshiring va UptimeRobot'da har `10–14` daqiqada ping sozlang.
