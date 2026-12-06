# KassaNazorat — Aniqlik Metodologiyasi va Halol Natijalar (`docs/accuracy.md`)

> **Qat'iy qoida:** Landing sahifasi, pitch deck va sotuv materiallarida **faqat** ushbu hujjatdagi tasdiqlangan da'volar va raqamlar ishlatilishi mumkin. Real yorliqlangan videoda o'lchanmagan har qanday ko'rsatkich **`o'lchanmagan`** deb qoladi.

## 1. Joriy ma'lumot hajmi va o'lchangan natijalar
- **Haqiqiy do'konlar soni:** `0` ta (hali pilot yig'ilmagan)
- **Haqiqiy video soatlari:** `0` soat
- **Haqiqiy yorliqlangan hodisalar (`bypass_scan` / `queue_long`):** `0` ta
- **Precision / Recall / F1 (95% ishonch oralig'i):** `o'lchanmagan`
- **Soxta signal / kassa-soat:** `o'lchanmagan`
- **Inter-annotator agreement:** `o'lchanmagan`
- **ONNX INT8 aniqlik pasayishi:** `o'lchanmagan` (model va real eval video yo'q)

## 2. Metodologiya
1. **Do'konlar bo'yicha ajratish (`eval/split.py`):** Train, validatsiya va test to'plamlari qat'iy `store_id` bo'yicha ajratiladi — bir do'kon ham train'da, ham test'da bo'lmaydi.
2. **Metrikalar (`eval/metrics.py`):** Har hodisa turi (`bypass_scan`, `queue_long`) uchun alohida Precision, Recall, F1, false alarm / kassa-soat, o'rtacha kechikish va **95% Wilson ishonch oralig'i** hisoblanadi. Namuna `< 5` bo'lsa `"yetarli emas"` deb chiqadi.
3. **Ikki kishilik yorliqlash (`eval/annotator.py`):** Har bir klip kamida 2 annotator tomonidan belgilanadi va kelishuv foizi hisoblanadi.
4. **Maxfiylik:** Doimiy video diskka saqlanmaydi; faqat rozilik (`consent_verified=true`) bo'lgan kadrlargina `eval` va datasetga olinadi.
5. **Ablation va xato tahlili (`eval/error_analysis.py`):** Zona ketma-ketligi, qo'l treki, beep va POS moslash hissasi alohida o'lchanadi; FP/FN kadrlar `yoruglik`, `tosilish`, `burchak`, `tirbandlik` teglari bilan guruhlanadi.

## 3. Cheklovlar
- Hozirgi kod bazasida avtomatik testlar faqat **sintetik** (`SINTETIK`) kadrlar va holat mashinasi ustida o'tgan.
- `ultralytics` YOLO11n og'irliklari bo'lmagan muhitda `BaselineCVPlugin` OpenCV HOG + Optical Flow zaxira usulida ishlaydi.
- Kassa ustidagi soya, kamera burchagi siljishi va kuchli tirbandlikda aniqlik pasayishi mumkin (buning uchun 3-kunlik jim kalibrlash va avto-ekspozitsiya tekshiruvi qo'shilgan).

## 4. Birinchi 3 ta pilotda ma'lumot yig'ish rejasi (Ma'lumot yo'qligi sababli)
1. **Hajm maqsadi:** 3 ta do'kon (2 ta minimarket, 1 ta dorixona), har biridan tig'iz va tinch soatlardan **kamida 10 soat** (jami `30` soat) rozilikli yozuv, kamida `500+` yorliqlangan kadr/hodisa.
2. **Ajratish:** 1-do'kon (`train`), 2-do'kon (`val` — parametr sozlash), 3-do'kon (`test` — yakuniy halol baho).
3. **Yorliqlash:** `python3 -m eval.annotator --port 8095` orqali 2 kishi parallel belgilaydi, kelishuv `>= 85%` bo'lgach `eval/eval_report.pdf` yaratiladi.

## 5. Tasdiqlangan da'volar ro'yxati (Landing & Pitch uchun)
Faqat quyidagi iboralarni tashqarida ishlatishga ruxsat etiladi:
- *"KassaNazorat signal beradi, lekin yakuniy qarorni egasi chiqaradi — signal isbot emas."*
- *"Doimiy video bulutga yuklanmaydi va nutq yozilmaydi."*
- *"Real do'kon aniqligi 30 kunlik pilotda sizning kassangizda o'lchanadi (mezon: >= 70% tasdiqlangan, < 20% noto'g'ri signal)."*
- *"Kamerasiz ham POS-only (Lite) rejimida bekor qilingan cheklar va chegirma anomaliyalarini ko'rsatadi."*
- *(Haqiqiy Precision/Recall raqamlari faqat 3 ta pilot o'lchovi yakunlangach bu ro'yxatga qo'shiladi.)*
