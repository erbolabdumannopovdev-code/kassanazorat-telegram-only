# Investorlarning 25 ta Qiyin Savoli va Halol Javoblar (UZ + EN)

1. **Aniqlik qancha? / What is your accuracy?**
   - *UZ:* Hozircha real do'kon videosida **o'lchanmagan** (`docs/accuracy.md`). Uni birinchi 3–5 ta 30 kunlik pilotda o'lchaymiz (muvaffaqiyat mezoni: `>= 70%` tasdiqlangan, `< 20%` noto'g'ri signal).
   - *EN:* Currently **unmeasured** on real store footage (`docs/accuracy.md`). We will measure it during our first 3–5 30-day pilots with a strict bar of `>= 70%` confirmed and `< 20%` false alarms.
2. **Nega kassir ayblanmaydi? / Why isn't the cashier automatically blamed?**
   - *UZ:* Qat'iy qoidamiz: **signal isbot emas**. Kamera va AI faqat tekshirish uchun ishora beradi; xato ayblov do'kondagi muhitni buzadi va huquqiy xavf tug'diradi.
   - *EN:* Our core rule is **a signal is not proof**. AI flags anomalies for owner review, preventing unfair accusations and labor disputes.
3. **Chet el tizimi kirib kelsa nima qilasiz? / What if foreign competitors enter?**
   - *UZ:* Ular `$1 500–$5 000` turadi va og'ir o'rnatiladi. Bizning ustunligimiz: `190k–390k` so'm/oy narx, mavjud kamerada ishlash, o'zbekcha Telegram UX va lokal POS integratsiyasi.
   - *EN:* Foreign systems cost `$1,500–$5,000` with heavy setup. We win on `10x` lower price, zero new hardware when cameras exist, Uzbek/Russian Telegram UX, and local POS integrations.
4. **100 000 kassa raqami qayerdan olingan? / Where does 100,000 registers come from?**
   - *UZ:* Bu **tekshirilishi kerak** bo'lgan dastlabki baho; rasmiy soliq/onlayn-NKM statistikasi bilan tasdiqlanmaguncha `tekshirilishi kerak` belgisi bilan yuritamiz.
   - *EN:* It is marked **needs verification** until cross-checked against official fiscal/online-KKM registry data.
5. **Nega do'konlar sizga rozilik beradi? / Why will stores consent to data collection?**
   - *UZ:* Doimiy video diskka va bulutga saqlanmaydi. Kadrlar faqat imzoli rozilik (`consent_records`) bo'lgandagina datasetga olinadi.
   - *EN:* No continuous video is stored or uploaded; frames enter training datasets strictly with signed consent (`consent_records`).
6. **Kamerasiz do'konlarga nima sotasiz? / What about stores without cameras?**
   - *UZ:* POS-only **Lite** paket (`190 000` so'm/oy): bekor qilingan cheklar, chegirma suiste'moli va ombor farqini aniqlaydi.
   - *EN:* Our camera-free **Lite** tier (`190k UZS/mo`) detects void abuse, discount anomalies, and inventory shrinkage from POS logs.
7. **Internet o'chsa tizim to'xtaydimi? / What happens when internet drops?**
   - *UZ:* Yo'q. Edge qurilma mahalliy SQLite navbatda hodisalarni saqlaydi va aloqa qaytganda yuboradi.
   - *EN:* No. The edge node buffers events in a local SQLite queue and flushes automatically upon reconnection.
8. **Mini-PC qancha FPS beradi? / What FPS do you get on a mini-PC?**
   - *UZ:* Joriy Linux hostda `25.54 FPS` o'lchandi; real Intel N100 mini-PC da hali **o'lchanmagan** (maqsad `>= 10 FPS`, INT8 kvantlash bilan).
   - *EN:* `25.54 FPS` measured on current Linux host; real Intel N100 hardware is currently **unmeasured** (target `>= 10 FPS` via INT8).
9. **Kassir kamerani to'sib qo'ysa-chi? / What if a cashier blocks the camera?**
   - *UZ:* `detect_camera_tamper` moduli kamera yopilishi yoki burilishini darhol aniqlab Telegramga ogohlantirish yuboradi.
   - *EN:* `detect_camera_tamper` immediately detects occlusion or camera rotation and alerts the owner.
10. **Audio "pip" detektori xodimlar gapini yozib oladimi? / Does audio beep detection record speech?**
    - *UZ:* Yo'q. FFT faqat `2000–4500 Hz` chastota energiyasini tekshiradi, nutq yozilmaydi va saqlanmaydi.
    - *EN:* No. FFT checks only `2000–4500 Hz` energy; speech is never recorded or stored.
11. **O'rnatish qancha vaqt oladi? / How long does installation take?**
    - *UZ:* Mavjud kamerada `~30–60` daqiqa (`pilot/02_ornatish_kuni_checklist_uz_ru.md` bo'yicha).
    - *EN:* `~30–60` minutes on existing IP cameras.
12. **Nega LTV/CAC buncha yuqori ko'rinadi? / Why does LTV/CAC look high?**
    - *UZ:* Barcha unit-ekonomika raqamlari hozircha **FARAZ**; real churn va CAC birinchi 50 ta pullik kassadan keyin aniqlanadi.
    - *EN:* All unit economics are **ASSUMPTIONS** today; real churn and CAC will be calibrated after our first 50 paying registers.
13. **Qanday qilib churn'ni past ushlaysiz? / How will you keep churn low?**
    - *UZ:* 1/3/7/14/30-kunlik onboarding, 3 kun faolsiz mijozlarni `churn-risks` orqali aniqlash va haftalik PDF/Telegram qiymat hisoboti.
    - *EN:* Structured Day 1–30 onboarding, automated 3-day inactivity `churn-risks` alerts, and weekly ROI/summary reports.
14. **1C, Poster, iiko bilan tayyor integratsiya bormi? / Do you have ready 1C/Poster/iiko connectors?**
    - *UZ:* Standart POS webhook va CSV adapter tayyor; muayyan 1C/Poster konnektorlari pilot do'konlarning POS tizimiga qarab ulanadi.
    - *EN:* Standard POS webhook and CSV adapters are live; vendor-specific 1C/Poster plugins are built per pilot store demand.
15. **Moat (raqobat to'sig'i) nimada? / What is your moat?**
    - *UZ:* 3 qatlam: (1) rozilikli lokal kassa dataseti + active learning, (2) 30 daqiqada o'rnatish, (3) POS + kamera + Telegram birlashmasi.
    - *EN:* Consented local checkout dataset + active learning loop, 30-min deployment, and unified POS + CV + Telegram workflow.
16. **Nega katta tarmoqlar o'zlari qilmaydi? / Why won't large chains build this in-house?**
    - *UZ:* Ichki ML jamoa saqlash qimmat; KassaNazorat esa kassa boshiga `290 000` so'm/oyga tayyor xizmat beradi.
    - *EN:* Maintaining an internal CV/MLOps team is expensive compared to `290k UZS/register/month`.
17. **Soxta signallar ko'p bo'lsa mijoz o'chirib qo'ymaydimi? / Won't false alarms cause owners to mute alerts?**
    - *UZ:* Birinchi 3 kun `QuietCalibrationMode` (jim rejim) ishlaydi va faqat egasi sozlagan `cooldown` va ishonch chegarasidan oshgan signallar yuboriladi.
    - *EN:* A 3-day `QuietCalibrationMode` tunes store thresholds before alerts go live, paired with cooldowns.
18. **Train va test ma'lumotlari aralashib ketmaydimi? / How do you prevent train/test leakage?**
    - *UZ:* `eval/split.py` qat'iy `store_id` bo'yicha ajratadi — bir do'kon ham train'da, ham test'da bo'lmaydi.
    - *EN:* `eval/split.py` enforces strict store-level splitting with leakage assertions.
19. **Yangi model eski modeldan yomon chiqsa nima bo'ladi? / What if a new model degrades in production?**
    - *UZ:* Shadow rejimda jonli hodisaga ta'sir qilmay solishtiriladi, Canary bosqichida esa metrika tushsa **avto-rollback** ishlaydi.
    - *EN:* Shadow mode evaluates without affecting alerts, and Canary auto-rolls back if FP spikes or recall drops.
20. **Huquqiy javobgarlik kimda? / Who bears legal liability?**
    - *UZ:* Tizim maslahatchi/signal vositasi ("signal isbot emas"); barcha shartnomalar *"yuridik maslahat emas, yurist bilan tekshiring"* eslatmasi bilan beriladi.
    - *EN:* The system is decision-support only ("signal is not proof"), with legal templates reviewed by local counsel.
21. **Tarqatish kanali qaysi? / What is your primary distribution channel?**
    - *UZ:* Dala sotuv (bozor va minimarketlar) + POS/videokuzatuv o'rnatuvchi hamkorlar (`20%` rev-share).
    - *EN:* Direct field sales to minimarkets/pharmacies + channel partners (POS & CCTV installers at `20%` rev-share).
22. **Qancha pul kerak va qayerga ketadi? / How much are you raising and for what?**
    - *UZ:* `[Slayd 12 da to'ldiriladi]` — asosiy ulush ML/muhandislik (`40%`) va pilot/sotuvga (`35%`) yo'naltiriladi.
    - *EN:* `[Placeholder on Slide 12]` — allocated primarily to ML/engineering (`40%`) and pilot acquisition/sales (`35%`).
23. **Exit strategiyasi qanday? / What is the exit path?**
    - *UZ:* Markaziy Osiyodagi yirik POS ekotizimlari, bank/fintex ekvayringlari yoki xalqaro retail-tech o'yinchilariga strategik sotuv (`FARAZ`).
    - *EN:* Strategic acquisition by regional POS ecosystems, fintech/banking acquirers, or international retail-tech platforms (`ASSUMPTION`).
24. **Hozir nechta mijoz pul to'layapti? / How many paying customers today?**
    - *UZ:* `0` ta — mahsulot hozirgina pilotga tayyor bo'ldi; hech qanday soxta raqam ko'rsatilmaydi.
    - *EN:* `0` today — we are launching our first 5 pilot stores now, with zero fabricated traction.
25. **Keyingi 90 kunda eng muhim ko'rsatkich nima? / What is your #1 KPI for the next 90 days?**
    - *UZ:* 5 ta pilot do'konni ulash, `docs/accuracy.md` da real aniqlikni o'lchash va kamida 2–3 tasini pullik tarifga o'tkazish.
    - *EN:* Deploying 5 pilot stores, publishing real measured accuracy in `docs/accuracy.md`, and converting 2–3 to paid plans.
