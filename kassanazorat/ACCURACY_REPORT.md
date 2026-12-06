# KassaNazorat — Aniqlik va ML Tizimi Hisoboti (`ACCURACY_REPORT.md`)

## 1. Nima o'lchandi (Haqiqiy natijalar)
- **Joriy host benchmark (`edge/eval/benchmark.py`, 25 kadr, 640x360):**
  - **Joriy host (x86/Linux):** `25.54 FPS` (`>= 10 FPS` maqsadi bajarildi), `103.1%` CPU, `115.7 MB` RAM, harorat `o'lchanmagan` (`/sys/class/thermal` VM da yo'q).
  - Mini-PC (Intel N100), Raspberry Pi 5 va Jetson Nano: **`o'lchanmagan`** (qurilmalar VM da mavjud emas).
- **Avtomatik regressiya testlari:** `eval/` (store split leakage himoyasi, Wilson 95% CI, `"yetarli emas"` chegarasi, inter-annotator agreement, error analysis, `eval_report.md/pdf`), `ml/` (validation grid search, data sufficiency gate, model registry + shadow + canary auto-rollback + drift monitor), `edge/` (`ByteTracker`, `check_auto_exposure`, `QuietCalibrationMode`) to'liq testdan o'tdi.

## 2. Nima `o'lchanmagan` (Halol holat)
- Real do'kon videosida **Precision, Recall, F1, false alarm / kassa-soat**: **`o'lchanmagan`** (real do'kon videosi va ground truth hali yo'q).
- **ONNX INT8 vs FP32 aniqlik pasayishi**: **`o'lchanmagan`**.
- **YOLO11n custom item/bag fine-tune**: **`yetarli emas`** (kamida `500` ta rozilikli kadr va `3` ta do'kon talab qilinadi).
- **Mini-PC `>= 10 FPS` maqsadi**: Mini-PC da **`o'lchanmagan`** (erishilmasa yechim: ONNX INT8 kvantlash + `640x360` resize + `15 FPS` sampling).

## 3. Birinchi 3 pilotda ma'lumot yig'ish va yorliqlash qadamlari
1. **1-qadam (Rozilik):** Har do'konda kassirlardan rozilik imzosini olish (`consent_verified=true`); roziliksiz hech qanday kadr saqlanmaydi.
2. **2-qadam (3-kunlik jim rejim):** `QuietCalibrationMode` ni 3 kun yoqib, do'konning yorug'lik (`check_auto_exposure`) va ishonch taqsimotini yig'ish.
3. **3-qadam (Yozuv va ajratish):** 3 ta do'konning har biridan 10 soatdan (jami 30 soat) tanlab olish va `eval/split.py` bilan ajratish (1-do'kon train, 2-do'kon val, 3-do'kon test).
4. **4-qadam (2 kishilik yorliqlash):** `python3 -m eval.annotator` da 2 annotator belgilaydi, `inter_annotator_agreement >= 85%` tekshiriladi.
5. **5-qadam (Hisobot va tuzatish):** `eval/report_gen.py` orqali `eval_report.pdf` chiqarish, Top-5 xato sababini tuzatish va `ml/tune_params.py` ni faqat `val` to'plamida yurgizish.

## 4. Keyingi 10 qadam
1. 3 ta pilot do'kondan rozilikli 30 soatlik test kliplarini yig'ish.
2. `eval/annotator.py` yordamida ground-truth YAML larni yaratish va kelishuv foizini hisoblash.
3. `edge/eval/evaluate.py` va `eval/report_gen.py` orqali birinchi haqiqiy `eval_report.pdf` ni olish.
4. `eval/error_analysis.py` da Top-5 xato va ablation natijalarini tahlil qilish.
5. `ml/tune_params.py` bilan `val` to'plamida poligon/ByteTrack/debounce parametrlarini sozlash.
6. `500+` rozilikli kadr yig'ilgach `ml/train_custom_detector.py` orqali tovar/paket YOLO11n modelini o'qitish.
7. `edge/eval/quantize_onnx.py` bilan INT8 kvantlash va FP32 vs INT8 farqini o'lchash.
8. Real Intel N100 mini-PC da `edge/eval/benchmark.py` ni yurgizib `>= 10 FPS` ni tasdiqlash.
9. `ml/registry.py` orqali yangi modelni Shadow -> Canary (`1 do'kon -> 10% -> 100%`) rejimida chiqarish.
10. Tasdiqlangan raqamlarni `docs/accuracy.md` ga kiritib, landing va pitch deckni yangilash.
