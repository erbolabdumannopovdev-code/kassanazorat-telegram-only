#!/usr/bin/env bash
set -euo pipefail

echo "[START] KassaNazorat ishga tushmoqda..."

# 1. Majburiy startup tekshiruvi (qiymatlar logga chiqmaydi)
python3 -c "from backend.config import settings; settings.validate_production_safety()"

# 2. Alembic migratsiya (agar alembic mavjud bo'lsa)
if command -v alembic >/dev/null 2>&1; then
  echo "[START] Alembic migratsiya bajarilmoqda..."
 if ! python3 -m alembic -c backend/alembic.ini upgrade head; then
    echo "[XATO] Alembic migratsiyasi muvaffaqiyatsiz tugadi! Server to'xtatildi." >&2
    exit 1
  fi
else
  echo "[OGOHLANTIRISH] alembic topilmadi, ichki init_db() ishlatiladi."
fi

# 3. Uvicorn ishga tushirish (Render PORT env dan o'qiydi)
exec python3 -m uvicorn backend.main:app --host 0.0.0.0 --port "${PORT:-8000}"
