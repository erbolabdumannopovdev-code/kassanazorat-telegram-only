# KassaNazorat — Pitch Da'volari va Manbalar Reyestri (`CLAIMS.md`)

> Har bir raqam va da'vo faqat 3 holatdan birida bo'ladi: **`o'lchangan`**, **`faraz`**, yoki **`tekshirilishi kerak`**.

| # | Pitch / Modeldagi da'vo yoki raqam | Manba | Holat |
|---|---|---|---|
| 1 | `37/37` avtomatik test (`make test`) va `eslint` o'tdi | `tests/` natijalari | `o'lchangan` |
| 2 | Joriy x86/Linux hostda `25.54 FPS`, `115.7 MB` RAM | `edge/eval/benchmark.py` | `o'lchangan` |
| 3 | Real do'kon Precision / Recall / F1 / FA-per-hour | `docs/accuracy.md` | `o'lchanmagan` (pilotda o'lchanadi) |
| 4 | Mini-PC (Intel N100) / RPi 5 / Jetson Nano FPS | `docs/accuracy.md` | `o'lchanmagan` |
| 5 | O'zbekistondagi jami kassa nuqtalari: `~100 000 kassa` | Dastlabki bozor bahosi | `tekshirilishi kerak` |
| 6 | TAM (`39 mlrd so'm/oy`), SAM (`25 000 do'kon`), SOM (`1 000–2 500 kassa`) | `KassaNazorat_Moliyaviy_Model_36oy.xlsx` | `faraz` |
| 7 | Tariflar: Lite `190k`, Starter `390k`, Pro `990k`, Chain `290k/kassa` | `backend/services/billing.py` | `o'lchangan` (tasdiqlangan narx) |
| 8 | Halol ROI: `6 mln` zarar x `60%` = `3.6 mln / 390k` = `~9x` (`4 mln` da `~6x`) | `KassaNazorat_Moliyaviy_Model_36oy.xlsx` | `faraz` (formula) |
| 9 | Blended ARPU `~450k`, Churn `4%`, CAC `600k`, LTV `~8.78M`, Payback `~1.7 oy` | `KassaNazorat_Moliyaviy_Model_36oy.xlsx` | `faraz` |
| 10 | Chet el raqobatchi tizimlari narxi: `$1 500–$5 000` | Bozor kuzatuvi | `tekshirilishi kerak` |
| 11 | Ijtimoiy dalil / mijoz logolari / sharhlar | Slayd #10 | `o'lchanmagan` (bo'sh) |

---

## Siz qo'lda to'ldirishingiz kerak bo'lgan joylar ro'yxati
1. **Slayd 1 va Slayd 12 (Jamoa):** Asoschi va hammuassislarning to'liq ismi, tajribasi, roli.
2. **Slayd 12 (Pul so'rovi / Ask):** Aniq investitsiya summasi (`$____`), baholash (valuation/cap) va `runway` oylari.
3. **Slayd 10 (Ijtimoiy dalil):** Birinchi 3–5 ta pilot tugagach haqiqiy do'kon nomlari (rozilik bilan) va `docs/accuracy.md` dan olingan real natijalar.
4. **Data Room (`04_Yuridik_va_Rozilik`, `06_Jamoa_va_Ask`):** Kompaniya guvohnomasi/ustavi, asoschilar CV/LinkedIn va SAFE/ulush shartnomasi.
5. **100 000 kassa raqami:** Soliq qo'mitasi / onlayn-NKM rasmiy statistikasi bilan tasdiqlash.
