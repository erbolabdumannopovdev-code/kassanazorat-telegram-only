# KassaNazorat — 1 Betlik Executive Summary (UZ + EN)

## O'ZBEK TILI (LOTIN)
- **Kompaniya:** KassaNazorat — O'zbekistondagi do'kon, minimarket va dorixonalar uchun Edge-AI kassa xavfsizligi va navbat nazorati tizimi.
- **Muammo:** Kassada tovar skanerdan o'tmay paketga tushishi (bypass-scan), chek bekor qilish suiste'moli va tig'iz soatlardagi navbatlar savdo foydasini kamaytiradi. Egalari kuniga 8–12 soatlik videoni qo'lda ko'rib chiqa olmaydi.
- **Yechim:** Mavjud RTSP kamera va POS ustiga ulanadigan Edge-AI tizim (yoki kamerasiz POS-only `Lite` paket). Faqat shubhali hodisada Telegram va veb-panelga 1 ta kadr + tushuntiriladigan ishonch balli yuboriladi. **Qoida: signal isbot emas** — yakuniy qarorni egasi chiqaradi.
- **Mahsulot holati:** Backend, Edge pipeline (`25.54 FPS` joriy Linux hostda), Web/PWA panel, POS-Lite va 37/37 avtomatik test tayyor. **Real do'kon aniqligi: `o'lchanmagan` (pilotda o'lchanadi, `docs/accuracy.md`).**
- **Bozor (`FARAZ`):** O'zbekistonda ~100 000 kassa (`tekshirilishi kerak`). SAM (`FARAZ`): 25 000 zamonaviy do'kon/dorixona. 36 oylik SOM maqsadi (`FARAZ`): 1 000–2 500 kassa.
- **Biznes-model va Halol ROI (`FARAZ`):** Lite `190 000`, Starter `390 000`, Pro `990 000`, Chain `290 000` so'm/kassa/oy. Starter (`390k`) misolida: `6 mln` so'm zarar va `60%` qaytarishda **~9x ROI**; `4 mln` so'm zararda **~6x ROI**.
- **Jamoa va Pul so'rovi:** Asoschi/CTO Erbol Abdumannopov + `[to'ldirish uchun joy]`. Pul so'rovi: `[$____ — to'ldirish uchun joy]`.

---

## ENGLISH COPY (FOR INVESTORS)
- **Company:** KassaNazorat — Edge-AI checkout security and queue monitoring SaaS for retail stores and pharmacies in Uzbekistan.
- **Problem:** Sweethearting/bypass-scan shrinkage, POS void/discount abuse, and checkout queue abandonment erode store margins; owners cannot manually review 8–12 hours of daily CCTV.
- **Solution:** Connects to existing RTSP cameras and POS (or camera-free POS-only `Lite`). Sends only 1-frame alerts with explainable confidence to Telegram and web dashboard. **Fairness rule: a signal is not proof** — the owner always makes the final decision.
- **Traction & Status:** Production-ready backend, edge pipeline (`25.54 FPS` on current Linux host), web/PWA dashboard, and `37/37` passing tests. **Real-store accuracy: `unmeasured` (to be measured in 30-day pilots per `docs/accuracy.md`).**
- **Market (`ASSUMPTION`):** ~100,000 checkout registers in Uzbekistan (`needs verification`). SAM (`ASSUMPTION`): 25,000 modern minimarkets/pharmacies. 36-mo SOM target (`ASSUMPTION`): 1,000–2,500 registers.
- **Business Model & Honest ROI (`ASSUMPTION`):** `190k–390k–990k UZS/mo` (`~$15–$77`). At `6M UZS` monthly loss & `60%` recovery vs `390k` Starter: **~9x ROI**; at `4M UZS` loss: **~6x ROI**.
- **Team & Ask:** Founder/CTO Erbol Abdumannopov + `[placeholder]`. Ask: `[$____ — placeholder]`.
