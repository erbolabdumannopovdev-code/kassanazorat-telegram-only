# KassaNazorat — POS Adapterlar Hujjati

Barcha POS adapterlar `backend/pos/adapters.py` ichidagi `POSAdapter` abstrakt sinfidan meros oladi va cheklarni yagona `NormalizedReceipt` formatiga keltiradi.

## 1. Qo'llab-quvvatlanadigan adapterlar
1. **Universal Webhook (`UniversalWebhookPOSAdapter`):** `POST /api/v1/pos/receipts` orqali JSON chek qabul qiladi.
2. **CSV / Excel Yuklash (`CSVExcelPOSAdapter`):** `POST /api/v2/pos/upload` orqali `.csv` yoki `.xlsx` fayl qabul qiladi. Majburiy ustunlar: `receipt_id`, `register_id`, `ts`, `items_count`, `total_uzs` (ixtiyoriy: `store_id`).
3. **Mock Generator (`MockPOSGenerator`):** `POST /api/v2/pos/mock` orqali `synthetic=true` belgili test cheklar yaratadi.
4. **iiko Skeleti (`IikoPOSAdapter`):** `eventInfo.order` (`id`, `terminalGroupId`, `whenClosed`, `sum`) maydonlarini moslaydi.
5. **Poster Skeleti (`PosterPOSAdapter`):** `object_id`, `spot_id`, `payed_sum` (tiyindan so'mga bo'linadi) maydonlarini moslaydi.
6. **1C:Roznitsa / 1C:Apteka Skeleti (`OneCPOSAdapter`):** `ChekUID`, `MagazinID`, `KassaID`, `DataVremya`, `KolichestvoTovarov`, `SummaCheka` maydonlarini moslaydi.

## 2. Moslashtirish (Reconciliation) Mantiqi
`backend/pos/matcher.py` ichidagi sof `match_events_with_receipts(...)` funksiyasi tashkilot sozlamalaridagi `pos_time_window_sec` (standart 15s) va `pos_amount_tolerance_uzs` (standart 1000 UZS) bo'yicha 4 xil natija qaytaradi:
- `Mos` — Hodisa va chek vaqt oynasi va summa tolerantligi ichida mos keldi.
- `Chekda yo'q` — Kamera hodisasi bor, lekin vaqt oynasi ichida POS chek topilmadi.
- `Chek bor, video yo'q` — POS chek mavjud, lekin unga bog'liq kamera hodisasi yo'q.
- `Summa farqi` — Kutilgan summa va chek summasi o'rtasidagi farq tolerantlikdan katta.
