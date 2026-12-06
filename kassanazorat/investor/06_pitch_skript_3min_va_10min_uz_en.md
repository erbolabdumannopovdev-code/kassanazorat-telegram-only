# KassaNazorat — Pitch Aytish Skripti: 3 Daqiqa va 10 Daqiqa (UZ + EN)

---

## A) 3 DAQIQALIK PITCH SKRIPTI (UZ / EN)

### O'zbekcha (3 daqiqa)
1. **(0:00–0:35) Muammo:** "O'zbekistondagi minimarket va dorixonalarda eng katta yashirin zarar — kassada tovarning skanerdan o'tmay paketga tushishi va navbat sabab xaridorning ketib qolishi. Egasi kuniga 10 soatlik videoni ko'rib chiqa olmaydi."
2. **(0:35–1:15) Yechim:** "KassaNazorat mavjud kassa kamerasi va POS tizimiga ulanadi. Yashil skaner zonasini chetlab qizil paket zonasiga tushgan tovar, skaner 'pip' ovozi va POS chek birga tekshiriladi. Shubhali holatda Telegramga 1 ta kadr keladi. Muhim qoidamiz: **signal isbot emas** — yakuniy qarorni egasi chiqaradi."
3. **(1:15–1:55) Mahsulot va Halol holat:** "Backend, POS-Lite (`190k`), veb-panel va edge tizimimiz tayyor (`25.54 FPS` Linux hostda, `37/37` test OK). Real do'kon aniqligini yashirmaymiz: u hali **pilotda o'lchanadi** (`docs/accuracy.md`)."
4. **(1:55–2:35) Bozor va Biznes-model:** "O'zbekistonda ~100 ming kassa bor (`tekshirilishi kerak`). Bizning oylik narximiz `190k–390k–990k` so'm (`10x` arzonroq chet el `$1 500–$5 000` tizimlaridan). Agar do'konda oylik zarar 6 mln so'm bo'lsa va 60% qaytarilsa, `390k` tarifga nisbatan **~9x ROI** (4 mln da **~6x**)."
5. **(2:35–3:00) So'rov:** "Hozir birinchi 5 ta pilot do'konni ulash bosqichidamiz. Maqsad — 30 kunda real aniqlikni isbotlash va pullik kassalarni o'stirish."

### English (3 minutes)
"In Uzbekistan's minimarkets and pharmacies, owners lose margin every day to bypass-scans and checkout queues, yet nobody can watch 10 hours of CCTV. KassaNazorat plugs into existing IP cameras and POS systems—or runs camera-free on POS logs—sending only 1-frame explainable alerts to Telegram. Our fairness rule: **a signal is not proof**. The platform is built and verified (`37/37` tests), and real-store precision/recall will be measured transparently in our first 5 30-day pilots (`docs/accuracy.md`). Priced at `$15–$77/mo` vs `$1,500–$5,000` foreign systems, a store losing `6M UZS/mo` recovering `60%` sees `~9x ROI` (`~6x` at `4M UZS`)."

---

## B) 10 DAQIQALIK PITCH SKRIPTI (UZ + EN)
- **0:00–1:30 (Slayd 1–2 Muammo):** O'zbekiston chakana savdosidagi kassa yo'qotishlari, void/chegirma suiste'moli va navbat muammosi.
- **1:30–3:30 (Slayd 3–4 Yechim va Zona Diagrammasi):** Yashil zona -> Qizil zona, qo'l treki (`MediaPipe`), skaner `pip` ovozi (nutqsiz FFT), POS `±15s` moslash.
- **3:30–5:00 (Slayd 5–6 Nega hozir va Bozor):** Fiskalizatsiya, mavjud IP-kameralar, `100 000` kassa (`tekshirilishi kerak`), TAM/SAM/SOM (`FARAZ`).
- **5:00–6:30 (Slayd 7–8 Mahsulot holati va Biznes-model):** Nima ishlaydi (`37/37` test, `25.54 FPS` host) vs `pilotda o'lchanadi`; Lite/Starter/Pro/Chain narxlari va `~9x / ~6x` halol ROI.
- **6:30–8:00 (Slayd 9–10 Unit-economics, Raqobat va Moat):** `FARAZ` LTV/CAC, `$1 500–$5 000` chet el yechimlari bilan farq, rozilikli dataset moat'i.
- **8:00–9:15 (Slayd 11–12 Ijtimoiy dalil va Yo'l xaritasi):** Ijtimoiy dalil slaydi bo'sh (halol yondashuv), 12 oylik reja.
- **9:15–10:00 (Slayd 13 Jamoa va Ask):** Jamoa, mablag' taqsimoti va savol-javobga o'tish.
