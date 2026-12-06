# KassaNazorat — Ma'lum Cheklovlar va Tekshirilmagan Vositalar (KNOWN_ISSUES.md)

1. **Offline Sandbox muhitida o'rnatilmagan CLI vositalar:**
   - `ruff`, `mypy`, `pytest`, `bandit`, `pip-audit`, `tsc`, `playwright`, `next build`, `docker`, `gitleaks` ushbu offline VMda mavjud emas.
   - *Yechim:* Onlayn CI/CD yoki lokal kompyuterda `pip install -r backend/requirements.txt` va `npm install` bajarilgach `make e2e`, `ruff check .`, `mypy backend`, `docker-compose build` yurgizilishi kerak.
2. **Real kamera va POS o'lchovlari:**
   - Haqiqiy do'kon videosi va jonli 1C/Poster/iiko POS tizimi bilan aniqlik (`precision`/`recall`) va `1 000` kassa yuklama testi hali **`TEKSHIRILMAGAN`** / **`o'lchanmagan`**.
3. **Tashqi to'lov va Telegram HTTP:**
   - Payme/Click/Uzum `sandbox` rejimida; Telegram jonli HTTP yuborish `TELEGRAM_LIVE_SEND=1` va internetli serverda sinovdan o'tkazilishi kerak.
