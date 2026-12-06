# KassaNazorat — Kamera va Edge O'rnatish Qo'llanmasi

Ushbu qo'llanma do'kon, minimarket va dorixonalarda Edge qurilmasini hamda kamerani to'g'ri o'rnatish bo'yicha amaliy tavsiyalarni beradi.

## 1. Kamera o'rnatish parametrlari
- **Balandlik:** Kassadan **2.2 – 2.8 metr** balandlikda (shift yoki devor kronshteyni).
- **Burchak:** Kassa stoliga **45° – 60°** pastga qaratilgan; skaner oynasi va paket solish joyi kadrda to'liq ko'rinishi shart.
- **Yoritish:** Kamida **300–500 lyuks** tekis yoritish; to'g'ridan-to'g'ri deraza yoki proyektor shu'lasini kamera linzasiga tushirmang (glare va soya noto'g'ri Optical Flow signallarini ko'paytiradi).
- **Navbat ko'rinishi:** Agar navbat ham shu kameradan sanalsa, kassa ortidagi **2.5 – 4 metr** navbat yo'lagi kadrga sig'ishi kerak (yoki alohida umumiy zal kamerasi ishlatiladi).

## 2. Zonalarni belgilash (`green_polygon` va `red_polygon`)
- **Yashil zona (skaner):** Faqat shtrix-kod skaneri ustidagi **25×25 sm** atrofida ixcham poligon chizing. Kassir qo'li doimiy turadigan bo'sh joyni qo'shmang.
- **Qizil zona (paket):** Xaridor yoki kassir tovarni paketga soladigan hududni qamrab oling; yashil zona bilan kamida **10–15 sm** oraliq qoldiring.
- Zonalar `edge/config.yaml` da ko'rsatiladi yoki `sync_zones_from_backend()` orqali backend'dan tortiladi.

## 3. Maxfiylik va xavfsizlik
- Video hech qachon diskka yozilmaydi va bulutga yuborilmaydi.
- `privacy.send_thumbnail` standart holatda `false`. Yoqilganda ham `blur_faces: true` bilan yuboriladi.
- `EDGE_DEVICE_SECRET` ni hech qachon YAML faylga yozmang, faqat `.env` yoki `systemd` Environment orqali bering.

## 4. Sinov va o'lchash buyruqlari
```bash
# Regressiya testi (sintetik video bilan)
python3 -m edge.eval.regression_test

# Benchmark (FPS, CPU, RAM)
python3 -m edge.eval.benchmark

# Yorliqlangan videolar bo'yicha aniqlikni o'lchash
python3 -m edge.eval.evaluate --eval-dir edge/eval/videos

# Kamerasiz simulyator rejimi
python3 -m edge.simulator --config edge/config.example.yaml --cycles 3
```
