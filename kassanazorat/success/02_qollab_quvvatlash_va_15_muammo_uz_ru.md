# Qo'llab-quvvatlash tizimi, SLA va 15 ta asosiy muammo bilimlar bazasi (UZ + RU)

## 1. Tiket toifalari va SLA (javob berish vaqti)

| Toifa | Tavsif | Birinchi javob (SLA) | Hal qilish maqsadi |
|---|---|---|---|
| **P1 — Kritik** | Backend/API ishlamayapti, kamera butunlay uzildi | 30 daqiqa (ish vaqti) / 2 soat | 4 soat |
| **P2 — Yuqori** | Telegram xabari kelmayapti, POS sinxronlashmayapti | 2 soat | 1 ish kuni |
| **P3 — O'rta** | Noto'g'ri signal ko'p, zona chizig'ini o'zgartirish | 4 soat | 2 ish kuni |
| **P4 — Past** | Yangi hisobot, tarif savoli, foydalanuvchi qo'shish | 1 ish kuni | 3 ish kuni |

## 2. Qo'llab-quvvatlash javob shablonlari (UZ + RU)

- **UZ (Qabul qilindi):** "Assalomu alaykum! Murojaatingiz qabul qilindi (`#[Ticket-ID]`). [Toifa] bo'yicha tekshirishni boshladik, `[vaqt]` ichida javob beramiz."
- **RU (Принято):** "Здравствуйте! Ваше обращение принято (`#[Ticket-ID]`). Мы начали проверку по категории [Категория], ответим в течение `[время]`."
- **UZ (Hal qilindi):** "Muammo bartaraf etildi: [qisqa sabab va yechim]. Iltimos, panelda tekshirib ko'ring. Yana savol bo'lsa shu yerga yozing."
- **RU (Решено):** "Проблема устранена: [краткая причина и решение]. Пожалуйста, проверьте в панели. Если останутся вопросы — пишите."

---

## 3. Eng ko'p uchraydigan 15 ta muammo va yechimi

1. **Kamera oflayn ("Kamera uzildi" xabari)**
   - *Sabab:* Wi-Fi/LAN uzilgan yoki kamera elektrdan o'chgan.
   - *Yechim (UZ):* Kamera quvvat adapterini va router chiroqlarini tekshiring; edge qurilmani qayta yoqing. *RU:* Проверьте питание камеры и роутер; перезагрузите edge-устройство.
2. **Telegramga signal kelmayapti**
   - *Sabab:* `TELEGRAM_BOT_TOKEN` yoki guruh `chat_id` noto'g'ri, yoki bot guruhda admin emas.
   - *Yechim (UZ):* `/status` sahifasidan Telegram holatini tekshiring, botni guruhga qo'shib test xabar yuboring. *RU:* Проверьте статус Telegram на `/status`, убедитесь, что бот добавлен в группу.
3. **Noto'g'ri signal (`notogri_signal`) ko'p chiqyapti**
   - *Sabab:* Skaner va paket zonalari bir-birining ustiga tushib qolgan.
   - *Yechim (UZ):* Panel -> Zonalar muharririda skaner va paket zonalari orasida bo'shliq qoldiring. *RU:* В редакторе зон оставьте зазор между зоной сканера и зоной пакета.
4. **POS cheklari bilan hodisalar moslashmayapti**
   - *Sabab:* Kassa kompyuteri va edge qurilma soati farq qiladi (UTC / Asia/Tashkent).
   - *Yechim (UZ):* Soat sinxronizatsiyasini (NTP) yoqing va vaqt oynasini `±15` soniyaga qo'ying. *RU:* Включите синхронизацию времени NTP и проверьте окно `±15` сек.
5. **Kechqurun kamera xira ko'ryapti**
   - *Sabab:* Kassa ustida soya yoki yorug'lik yetarli emas.
   - *Yechim (UZ):* Kassa ustiga qo'shimcha LED chiroq qo'ying yoki kamera IR rejimini tekshiring. *RU:* Добавьте локальное освещение над кассой или проверьте ИК-подсветку камеры.
6. **Edge qurilma internet o'chganda ma'lumot yo'qotyaptimi?**
   - *Sabab:* Foydalanuvchi oflayn rejimni bilmaydi.
   - *Yechim (UZ):* Yo'q, edge'da mahalliy SQLite navbat bor; internet qaytgach avtomatik yuboradi. *RU:* Нет, на edge есть локальная очередь SQLite; при появлении сети события дошлются автоматически.
7. **Skaner ovozi (beep) ishlamayapti**
   - *Sabab:* Mikrofon uzoq yoki ovoz detektori sozlamada o'chiq.
   - *Yechim (UZ):* Sozlamalarda audio beep detektorini yoqing va mikrofonni skaner yoniga yaqinlashtiring. *RU:* Включите детектор писка в настройках и разместите микрофон ближе к сканеру.
8. **Kamera burchagi siljib qolgan (`tamper` ogohlantirishi)**
   - *Sabab:* Farrosh yoki xodim kameraga tegib ketgan.
   - *Yechim (UZ):* Kamerani asl joyiga qaytaring va zona chegarasini tasdiqlang. *RU:* Верните камеру в исходное положение и перепроверьте границы зон.
9. **Kassirlar tizimdan norozi**
   - *Sabab:* Tizim "josuslik" deb tushunilgan.
   - *Yechim (UZ):* Kassirlarga `signal isbot emas` qoidasini tushuntiring va xatosiz smena uchun rag'batlantirish tizimini yoqing. *RU:* Объясните кассирам принцип «сигнал — не доказательство» и включите поощрение за чистые смены.
10. **Panel sekin ochilyapti**
    - *Sabab:* Do'kondagi internet tezligi past yoki ko'p kadr bir vaqtda yuklanmoqda.
    - *Yechim (UZ):* Kadr o'lchamini `640x360` ga tushiring; panelda faqat oxirgi hodisalarni yuklang. *RU:* Уменьшите разрешение превью до `640x360`.
11. **Parolni unutdim / Tizimga kira olmayapman**
    - *Sabab:* Parol xato yoki 2FA kodi mos kelmayapti.
    - *Yechim (UZ):* Admin orqali parolni yangilang, telefon soati avtomatik ekanini tekshiring (TOTP 2FA uchun). *RU:* Сбросьте пароль через администратора и проверьте точное время на телефоне для 2FA.
12. **Promo-kod ishlamayapti**
    - *Sabab:* Kod boshqa emailga bog'langan, muddati o'tgan yoki urinish limiti tugagan.
    - *Yechim (UZ):* Emailingizni va muddatni tekshiring; 5 marta xato kiritsangiz 15 daqiqa kutish kerak. *RU:* Проверьте email и срок действия; после 5 неверных попыток действует блокировка на 15 минут.
13. **PDF hisobotda ba'zi kadrlar ko'rinmayapti**
    - *Sabab:* Hodisalar hali egasi tomonidan ko'rib chiqilmagan yoki kadr saqlash muddati (retention) o'tgan.
    - *Yechim (UZ):* Saqlash muddatini (7/30 kun) sozlamadan tekshiring. *RU:* Проверьте срок хранения кадров (7/30 дней) в настройках.
14. **2-kassa qo'shmoqchimiz, nima qilish kerak?**
    - *Sabab:* Yangi kassa uchun `register_id` va edge kaliti kerak.
    - *Yechim (UZ):* Panel -> Sozlamalar -> Yangi kassa qo'shish va `edge_config.yaml` ga yangi kamerani kiritish. *RU:* Добавьте кассу в настройках панели и пропишите RTSP-поток в `edge_config.yaml`.
15. **POS-only Lite rejimiga qanday o'tamiz?**
    - *Sabab:* Hozircha kamera o'rnatish imkoni yo'q.
    - *Yechim (UZ):* Billing bo'limidan `Lite` paketni tanlang va POS webhook/CSV ulanishini yoqing. *RU:* Выберите тариф `Lite` и настройте выгрузку чеков через CSV или webhook.
