# KassaNazorat — Risklar Matritsasi va Kamaytirish Rejasi (UZ + EN)

| # | Risk toifasi | Tavsif (UZ / EN) | Ehtimollik / Ta'sir | Kamaytirish rejasi (Mitigation) |
|---|---|---|---|---|
| 1 | **Aniqlik riski** (Accuracy) | Real do'kon yorug'ligi va to'silishda FP ko'payishi mumkin. / *Lighting & occlusion may raise false positives in real stores.* | Yuqori / Yuqori | `docs/accuracy.md` asosida 30 kunlik pilotda o'lchash (`>=70%` tasdiqlangan, `<20%` FP), 3-kunlik jim kalibrlash, avto-ekspozitsiya va `ByteTracker`. |
| 2 | **Mijoz roziligi va huquq** (Consent & Legal) | Kassirlarning shaxsiy hayoti va mehnat nizolari. / *Cashier privacy & labor disputes.* | O'rta / Yuqori | "Signal isbot emas" qoidasi, majburiy imzoli rozilik (`consent_records`), roziliksiz dataset eksportini `403` bilan bloklash, nutq yozmaslik. |
| 3 | **Sotuv sikli va ishonch** (Sales cycle) | Do'kon egalari "xodimlarimga ishonaman" yoki "kamera qimmat" deyishi. / *Owner skepticism or hardware cost.* | Yuqori / O'rta | Kamerasiz `Lite` (`190k` so'm) bilan boshlash, 30 kunlik bepul pilot, mavjud IP-kameradan foydalanish. |
| 4 | **Raqobat** (Competition) | Chet el tizimlari (`$1 500–$5 000`) yoki mahalliy kassa dasturlari. / *Foreign CV vendors or local POS clones.* | O'rta / O'rta | Mahalliy narx (10x arzon), o'zbek/rus Telegram boshqaruvi, rozilikli lokal dataset moat'i va POS hamkorlik tarmog'i. |
| 5 | **Ma'lumot lokalizatsiyasi** (Data localization) | O'zbekiston shaxsiy ma'lumotlar qonunchiligi talablari. / *Uzbekistan personal data residency rules.* | O'rta / Yuqori | Edge-first arxitektura (video do'kon ichida qoladi, bulutga chiqmaydi) + O'zbekiston/yaqin region VPS (`docs/go-live.md`) + yurist tekshiruvi. |
