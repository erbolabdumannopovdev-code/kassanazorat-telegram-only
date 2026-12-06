# KassaNazorat — Qo'shilgan Funksiyalar Asosnomasi (ADDITIONS.md)

| Funksiya / Modul | Nega kerak? | Qancha ish? | Xavfi va yumshatish |
|---|---|---|---|
| **Skaner ovozi (beep) FFT detektori (`edge/audio_beep.py`)** | Skaner ovozi eshitilmasa, bypass ehtimoli keskin oshadi (moat #1). | O'rta (1–2 kun) | Mikrofon shovqini noto'g'ri signal berishi mumkin; nutq yozilmaydi, sozlamada o'chiriladi. |
| **Ko'p belgili tushuntiriladigan ball (`edge/explainable_score.py`)** | Egasi signal nega chiqqanini tushunsa ishonch ortadi. | Kichik (0.5 kun) | Og'irliklar boshlang'ich evristika; faol o'rganish sikli bilan moslanadi. |
| **POS-Only Lite paket (`backend/pos/anomalies.py`)** | Kamerasiz do'konlarga ham tez sotiladigan arzon kirish nuqtasi. | O'rta (2 kun) | Kassirga nohaq ayb qo'yish xavfi; `"signal isbot emas"` ogohlantirishi majburiy. |
| **Kassir due-process & Toza smena bonusi (`backend/routers/fairness_legal.py`)** | Kassirlar qarshiligini kamaytiradi va huquqiy himoya beradi. | O'rta (1.5 kun) | Egasi murojaatlarni vaqtida ko'rmasligi mumkin; status nazorati qo'shilgan. |
| **Hash-zanjirli audit log & TOTP 2FA (`backend/routers/reliability_security.py`)** | Korporativ tarmoqlar va audit uchun o'zgarmas jurnal. | Kichik (1 kun) | TOTP kaliti yo'qolsa kirish bloklanishi; `encrypt_secret` va zaxira nazarda tutilgan. |
| **Safe Read-Only NL-to-SQL & Haftalik xulosa (`backend/routers/bi_admin_growth.py`)** | Egasi 5 soniyada tushunarli javob va grafik oladi. | O'rta (1.5 kun) | SQL injection xavfi; faqat oldindan belgilangan `SELECT` shablonlariga ruxsat berilgan. |
| **5s "Kun xulosasi" + `Cmd+K` + Katta shrift (`web/`)** | Kechqurun telefon/kompyuterda tezkor boshqaruv. | Kichik (0.5 kun) | Qo'shimcha UI murakkabligi; minimalistik karta va ARIA yorliqlari saqlangan. |
