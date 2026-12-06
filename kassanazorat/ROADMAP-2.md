# KassaNazorat — 2-Bosqich Yo'l Xaritasi (ROADMAP-2.md)

Maqsad: KassaNazorat'ni 1-bosqich MVP/pilot holatidan **masshtablanadigan SaaS + raqobat to'siqi (moat)** darajasiga olib chiqish.

## Bosqichlar va Bog'liqliklar

1. **D — Adolatli muhit va huquqiy himoya (Asos)**
   - Kassirning "javob berish" (due-process) oqimi, "toza smena" seriyasi va bonus, raqamli rozilik/xabardorlik jurnali, ma'lumot lokalizatsiyasi (bulut va on-prem deploy), DPA/SLA shablonlari.
   - *Bog'liqlik:* Keyingi barcha ML va BI funksiyalari shu adolat va rozilik qoidalariga tayanadi.
2. **A — Aniqlikni oshirish (Moat #1)**
   - Skaner ovozi (beep) chastota detektori, MediaPipe Hands plug-in, ko'p belgili tushuntiriladigan ishonch balli (`explainable score`), faol o'rganish sikli (dataset -> retrain -> model registry -> shadow -> canary), sintetik trening generatori, kamera avto-kalibrlash va tamper (to'sish/burish) detektori.
   - *Bog'liqlik:* D bosqichidagi egasi tasdiqlashi va rozilik mexanizmiga tayanadi.
3. **B — POS-Only Anomaliyalar ("Lite" paket)**
   - Void, qaytarish, chegirma suiste'moli, narx o'zgartirish, sotuvsiz kassa ochilishi, kech tahrirlash, robust z-score anomaliya aniqlash (`3.2x` tushuntirish bilan) va ombor qoldig'i farqi (`shrinkage`).
   - *Bog'liqlik:* Mavjud `pos_receipts` va `events` infratuzilmasini kengaytiradi.
4. **F & E — Onboarding va Enterprise / Partnyorlar**
   - 10 daqiqalik onboarding wizard, do'kon ichidagi jonli skan sinovi, tiket/yordam, Telegram Mini App endpointi, o'zbekcha ovozli ogohlantirish stub'i; multi-tenant RLS/izolyatsiya testlari, reseller/partnyor portali (white-label + komissiya), referal dasturi, Ochiq API v1 + Python/JS SDK + Postman, OTA qurilmalar parki boshqaruvi, hardware kit sahifasi.
5. **C & G — Biznes Intellekti, Super-Admin va Growth**
   - Navbat bashorati, mijoz oqimi/konversiya, o'zbekcha haftalik aqlli xulosa (faqat real ma'lumotdan), xavfsiz read-only NL-to-SQL sandbox, anonim benchmark (`min_stores` chegarasi bilan), Dorixona rejimi; Super-admin MRR/churn/marja, pilot natija PDF hisoboti, SEO/blog/sitemap, A/B narx tajribalari, Payme/Click/Uzum to'liq sandbox lifecycle + soliq/fiskal chek hujjati.
6. **H & I — Ishonchlilik, Xavfsizlik va UX**
   - Backup/restore skripti + DR rejasi, Grafana dashboard + SLO, hash-zanjirli o'zgarmas `audit_log`, TOTP 2FA, sessiya va IP cheklash, k6/locust yuklama skripti (`o'lchanmagan`), chaos testlar; Web UX ("Kun xulosasi" 5s kartasi, `Cmd+K`, katta shrift, ARIA, reduced-motion).

## Asosiy Xavflar va Yumshatish
- **Kassirga nohaq bosim xavfi:** Barcha kassir ko'rsatkichlarida `"signal isbot emas"`, due-process izohi va ijobiy "toza smena" balansi majburiy.
- **Yolg'on aniqlik / soxta metrika xavfi:** Real video yoki yetarli namuna bo'lmaganda tizim qat'iy `"o'lchanmagan"` qaytaradi; sintetik ma'lumotlar `"SINTETIK"` bilan belgilanadi.
- **Orqaga moslik buzilishi xavfi:** Har bosqichdan keyin `make test` va `eslint` yurgizilib, 1-bosqichning barcha 18 ta testi saqlab qolinadi.
