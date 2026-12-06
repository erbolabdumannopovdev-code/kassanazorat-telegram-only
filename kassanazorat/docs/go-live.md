# KassaNazorat — Ishlab Chiqarishga Chiqarish Qo'llanmasi (Go-Live)

> **Eslatma:** Ushbu qo'llanma do'kon/tarmoq serverini ishlab chiqarish (`production`) rejimiga chiqarish tartibini belgilaydi.

---

## 1. VPS Server Tanlash (O'zbekiston yoki yaqin hudud)
- **Tavsiya etiladigan hudud:** Toshkent (O'zbekiston lokal buluti — ma'lumot lokalizatsiyasi uchun eng qulay) yoki eng yaqin region (Qozog'iston / Yevropa).
- **Minimal resurs:** 2 vCPU, 4 GB RAM, 40 GB SSD, Ubuntu 22.04 / 24.04 LTS.
- **Portlar:** Faqat `80`, `443` (HTTPS/Caddy) va `22` (SSH) ochiq bo'lsin; `5432` (PostgreSQL) tashqariga ochilmasin.

## 2. Qadamba-qadam Deploy (`APP_MODE=production`)
1. **Sirlarni generatsiya qilish:**
   ```bash
   bash scripts/gen-secrets.sh
   ```
2. **`.env` ni production holatiga keltirish:**
   - `APP_ENV=production`
   - `APP_MODE=production` *(demo kirish avtomatik o'chiriladi)*
   - `DOMAIN_NAME=panel.sizningdomen.uz`
   - `TELEGRAM_BOT_TOKEN=<@BotFather tokeni>`
3. **Production oldi tekshiruvini yurgizish:**
   ```bash
   bash scripts/preflight.sh
   ```
4. **Caddy + HTTPS + PostgreSQL + Backend'ni ko'tarish:**
   ```bash
   docker-compose -f docker-compose.prod.yml up -d --build
   docker-compose -f docker-compose.prod.yml exec backend alembic -c backend/alembic.ini upgrade head
   ```
5. **Jonli tekshiruv:**
   ```bash
   bash scripts/smoke.sh https://panel.sizningdomen.uz
   ```

## 3. Zaxira Nusxa (Backup) va Monitoring
- **Kunlik backup (Cron, har kuni 03:00):** `bash deploy/ops/backup_restore.sh`
- **Monitoring:** `/status` (ochiq holat sahifasi), `/health` va Prometheus `/metrics` (`deploy/ops/grafana-dashboard.json`).

---

## 4. Xato va Uzilish Paytida Egasiga Yuboriladigan Matn Shablonlari (UZ / RU)

### Kamera uzilganda (`camera_disconnected`)
- **UZ:** *"Assalomu alaykum! KassaNazorat tizimi [Kassa nomi] kamerasidan video signal olmayapti. Iltimos, kamera quvvati va internet kabelini tekshirib ko'ring. Muammo saqlansa, qo'llab-quvvatlashga yozing."*
- **RU:** *"Здравствуйте! Система KassaNazorat не получает видеосигнал с камеры [Название кассы]. Пожалуйста, проверьте питание камеры и сетевой кабель. Если проблема сохраняется, напишите в поддержку."*

### Server / Bulut vaqtincha uzilganda
- **UZ:** *"Hurmatli mijoz, serverda qisqa texnik ishlar ketmoqda. Do'kondagi Edge qurilmalari hodisalarni lokal xotirada saqlab turibdi — hech qanday ma'lumot yo'qolmaydi."*
- **RU:** *"Уважаемый клиент, на сервере проводятся краткие технические работы. Edge-устройства в магазине сохраняют события локально — данные не будут потеряны."*

---

## Краткая инструкция по запуску в Production (RU)
1. Выберите VPS в Узбекистане (Ташкент) или ближайшем регионе (минимум 2 vCPU, 4 GB RAM).
2. Сгенерируйте ключи командой `bash scripts/gen-secrets.sh`, установите `APP_ENV=production` и `APP_MODE=production` в `.env`.
3. Запустите проверку `bash scripts/preflight.sh`.
4. Поднимите сервисы с автоматическим HTTPS (Caddy): `docker-compose -f docker-compose.prod.yml up -d --build`.
5. Проверьте состояние системы на `/status` и `bash scripts/smoke.sh`.
