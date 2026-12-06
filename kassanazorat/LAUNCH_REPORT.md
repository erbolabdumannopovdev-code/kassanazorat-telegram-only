# KassaNazorat — Ishga tushirish va Pilotga chiqish hisoboti (LAUNCH_REPORT)

## 1. Tayyor bo'lgan qismlar (Tekshirilgan)
- **Backend & API (`backend/`):** FastAPI + SQLite/PostgreSQL (Alembic yagona head), JWT + 2FA, 7 RBAC rol, `APP_MODE=demo|production` himoyasi, HMAC + replay himoyali edge ingest, POS moslash + POS-only `Lite`, promo-kod tizimi, public `/status` va `/api/v2/status`, pilot ops (`/api/v2/superadmin/pilots-board`, `/api/v2/pilot/dataset/export`, `/api/v2/pilot/decision`, `/api/v2/pilot/convert-to-paid`, `/api/v2/superadmin/churn-risks`).
- **Avtomatik testlar:** `32/32` unittest (`make test`) va `eslint` + sirlar skaneri (`make audit`) muvaffaqiyatli o'tdi. Jonli `uvicorn` da `scripts/smoke.sh` (`8/8` endpoint `OTDI`).
- **Ishlab chiqarish hujjatlari (`docs/go-live.md`, `scripts/preflight.sh`):** VPS tanlash, Caddy HTTPS, zaxira nusxa, monitoring, uzilish shablonlari (UZ + RU).
- **Pilot paketi (`pilot/`):** 30 kunlik pilot shartnomasi, o'rnatish kuni checklist'i, kassir ogohlantirish va rozilik shabloni (`signal isbot emas`), 1 betlik egasi uchun qo'llanma, check-in skripti (UZ + RU).
- **Sotuv va investor materiallari (`sales/`, `investor/`):** Mijoz topish rejasi, sovuq xabarlar, halol e'tiroz javoblari, 7-daq/3-daq demo skriptlari, 1 betlik taklif PDF (`sales/KassaNazorat_Taklif_1bet.pdf`), 10 slaydli pitch deck PPTX (`sales/KassaNazorat_Pitch_Deck_10slayd.pptx`), data room va `FARAZ` unit-ekonomika.
- **Mijoz muvaffaqiyati (`success/`):** 1/3/7/14/30-kun onboarding xabarlari, SLA + 15 ta muammo bilimlar bazasi, referal va hamkorlik takliflari (UZ + RU).

## 2. TEKSHIRILMAGAN qismlar (VM muhiti cheklovi sababli)
- `docker compose build` / `docker compose up` (VM da Docker daemon yo'q).
- Haqiqiy RTSP kamera oqimi bilan jonli `edge/` sinovi (faqat sintetik va regressiya testlari o'tkazilgan).
- Haqiqiy do'kon aniqligi (precision/recall/false-positive) — hozircha **o'lchanmagan** (30 kunlik pilotda o'lchanadi).
- `ruff`, `mypy`, `bandit`, `pip-audit`, `gitleaks` (VM da o'rnatilmagan; foydalanuvchi lokal muhitida `requirements` orqali o'rnatib tekshirishi mumkin).

## 3. Qo'lda bajariladigan ishlar (Manual Checklist)
1. O'zbekiston/yaqin regionda VPS ijaraga olish va domen DNS `A` yozuvini ulash.
2. Serverda `bash scripts/gen-secrets.sh` yurgizish, `.env` da `APP_MODE=production`, haqiqiy `TELEGRAM_BOT_TOKEN` va `OWNER_EMAIL` kiritish.
3. `STRICT_PROD=1 bash scripts/preflight.sh https://kassanazorat.uz` orqali tekshirish.
4. Yuridik shartnoma va kassir rozilik blankalarini mahalliy yurist bilan ko'rib chiqish (*yuridik maslahat emas, yurist bilan tekshiring*).
5. Birinchi 5 ta pilot do'kon bilan uchrashuv belgilash va kameralar burchagini joyida tekshirish.

## 4. Keyingi 10 ta qadam
1. VPS va domenni sozlash, `docker-compose.prod.yml` bilan ishga tushirish.
2. `/status` sahifasini tekshirish va UptimeRobot monitoring ulash.
3. Telegram botni ichki test guruhida jonli tekshirish.
4. Toshkentdagi 20 ta minimarket/dorixona ro'yxatini tuzish (`sales/01_mijoz_topish_rejasi_uz_ru.md`).
5. Kuniga 10 ta sovuq tashrif/qo'ng'iroq qilish (`sales/02_sovuq_xabar_skriptlari_uz_ru.md`).
6. 1-betlik PDF taklifni chop etib (yoki Telegramda yuborib) 5 ta pilot uchrashuv olish.
7. 1-pilot do'konda `pilot/02_ornatish_kuni_checklist_uz_ru.md` bo'yicha ulash.
8. Kassirlarga `pilot/03_kassir_ogohlantirish_rozilik_uz_ru.md` ni tushuntirib imzo olish.
9. 3, 7, 14-kunlarda `success/01_onboarding_xabarlar_1_30_kun_uz_ru.md` bilan check-in qilish.
10. 30-kuni `/api/v2/pilot/decision` va PDF hisobot bilan pullik tarifga o'tkazish.

## 5. Birinchi hafta kunma-kun reja (1–7-kunlar)
- **1-kun (Dushanba):** VPS olish, domen ulash, `gen-secrets.sh` + `APP_MODE=production` bilan deploy, `preflight.sh` va `/status` tekshiruvi.
- **2-kun (Seshanba):** Telegram bot va zaxira nusxa (`backup_restore.sh`) ni jonli tekshirish; `sales/KassaNazorat_Taklif_1bet.pdf` ni tayyorlab 20 ta maqsadli do'kon ro'yxatini tuzish.
- **3-kun (Chorshanba):** 10 ta minimarket/dorixonaga tashrif va qo'ng'iroq; 2–3 ta jonli demo o'tkazish (`sales/04_demo_skript_7min_va_3min_uz_ru.md`).
- **4-kun (Payshanba):** Yana 10 ta do'kon + 2 ta POS/kamera o'rnatuvchi hamkorga taklif (`success/03_referal_va_partnyor_taklifi_uz_ru.md`).
- **5-kun (Juma):** Birinchi rozi bo'lgan 1–2 ta pilot do'kon bilan shartnoma imzolash va o'rnatish kunini belgilash.
- **6-kun (Shanba):** 1-pilot do'konda kamera/POS ulash, zonalarni chizish, test hodisa yuborish, kassirlarga tushuntirish.
- **7-kun (Yakshanba):** 1-pilotning dastlabki signallarini ko'rib chiqish, zona chiziqlarini nozik sozlash va 2-hafta uchun yana 3 ta pilot uchrashuvini rejalashtirish.
