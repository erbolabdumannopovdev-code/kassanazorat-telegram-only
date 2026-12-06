# KassaNazorat — VPS Serverga Joylashtirish Qo'llanmasi (docs/deploy.md)

1. **Server tayyorlash:** Ubuntu 22.04/24.04 VPS da Docker va Docker Compose o'rnating.
2. **Sirlarni generatsiya qilish:**
   ```bash
   bash scripts/gen-secrets.sh
   ```
   `.env` ichida `APP_ENV=production`, `APP_MODE=production`, `DOMAIN_NAME=panel.sizningdomen.uz` va `TELEGRAM_BOT_TOKEN` ni tekshiring.
3. **Production konteynerlarni ko'tarish (PostgreSQL + Backend + Caddy HTTPS):**
   ```bash
   docker-compose -f docker-compose.prod.yml up -d --build
   ```
4. **Migratsiya va tekshiruv:**
   ```bash
   docker-compose -f docker-compose.prod.yml exec backend alembic -c backend/alembic.ini upgrade head
   bash scripts/smoke.sh https://panel.sizningdomen.uz
   ```
5. **Zaxira nusxa (Cron):** Har kecha `bash deploy/ops/backup_restore.sh` ni ishga tushiring.
