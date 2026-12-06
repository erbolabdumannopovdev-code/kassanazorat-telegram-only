# KassaNazorat — Huquqiy Shablonlar, Ma'lumot Lokalizatsiyasi va SLA

> **MUHIM OGOHLANTIRISH:** Ushbu hujjat **yuridik maslahat emas**. Har qanday shartnoma, rozilik shakli va lokalizatsiya qarorini amaliyotga tatbiq etishdan oldin **yurist bilan tekshirilsin**.

## 1. Ma'lumot lokalizatsiyasi (O'zbekiston shaxsiy ma'lumotlar qonunchiligi)
Shaxsiy ma'lumotlarni mamlakat hududida saqlash talab qilinishi mumkinligi sababli ikki xil joylashtirish varianti taqdim etiladi:
- **(a) Mahalliy bulut (Toshkent):** `deploy/helm/kassanazorat/` Helm charti orqali O'zbekiston hududidagi Kubernetes/VPS serveriga joylashtirish.
- **(b) Mijoz serverida (On-Premise):** `deploy/on-prem/docker-compose.onprem.yml` orqali barcha ma'lumotlarni do'kon/tarmoqning o'z serverida saqlash.

## 2. DPA (Ma'lumotni qayta ishlash shartnomasi) shabloni (UZ / RU)
- **UZ:** Tomonlar (Mijoz va KassaNazorat) video oqim do'kon ichidagi Edge qurilmasida qayta ishlanishini, yuzni tanib olish (biometrik identifikatsiya) qo'llanilmasligini va bulutga faqat imzolangan hodisa metadata'si uzatilishini tasdiqlaydi.
- **RU:** Стороны подтверждают, что видеопоток обрабатывается локально на Edge-устройстве в магазине, биометрическая идентификация лиц не используется, а в облако передаются только подписанные метаданные событий.

## 3. Xizmat ko'rsatish darajasi (SLA)
- Maqsadli bulut mavjudligi (Uptime): **99.5%** (oylik).
- Edge oflayn chidamliligi: internet uzilganda lokal SQLite navbatda saqlash va tiklanganda avtomatik uzatish.
- Kassir huquqlari: har bir signal bo'yicha kassirning tushuntirish berish (due-process) huquqi kafolatlanadi; **"signal isbot emas"**.
