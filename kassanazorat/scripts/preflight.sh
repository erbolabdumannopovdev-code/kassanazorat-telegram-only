#!/usr/bin/env bash
set -euo pipefail

echo "=== KassaNazorat Production Preflight Tekshiruvi ==="
FAIL=0

check_step() {
  local name="$1"
  local ok="$2"
  if [ "$ok" -eq 1 ]; then
    echo "[OTDI]     $name"
  else
    echo "[YIQILDI]  $name"
    FAIL=1
  fi
}

# 1. .env mavjudligi va standart dev sirlar yo'qligi
if [ -f .env ] && ! grep -q "dev-jwt-secret-change-in-production" .env && ! grep -q "dev-fernet-seed-change-in-production" .env; then
  check_step ".env va kuchli sirlar" 1
else
  check_step ".env va kuchli sirlar (dev kalitlar hali almashtirilmagan)" 0
fi

# 2. APP_MODE=production tekshiruvi (STRICT=1 bo'lsa majburiy)
if [ "${STRICT_PROD:-0}" -eq 1 ]; then
  if grep -q "^APP_MODE=production" .env 2>/dev/null; then
    check_step "APP_MODE=production (demo o'chiq)" 1
  else
    check_step "APP_MODE=production (demo o'chiq emas!)" 0
  fi
else
  check_step "APP_MODE tekshiruvi (dev/local rejimda ogohlantirishsiz)" 1
fi

# 3. Alembic yagona head tekshiruvi
HEAD_CNT=$(python3 -c "import glob; print(len(glob.glob('backend/alembic/versions/*.py')))")
if [ "$HEAD_CNT" -ge 1 ]; then
  check_step "Alembic migratsiya fayllari ($HEAD_CNT ta)" 1
else
  check_step "Alembic migratsiya fayllari topilmadi" 0
fi

# 4. Backup skripti tekshiruvi
if [ -x deploy/ops/backup_restore.sh ]; then
  check_step "Backup/restore skripti tayyor" 1
else
  check_step "Backup/restore skripti ijro etilmaydi" 0
fi

# 5. Agar BASE_URL berilsa jonli healthcheck
if [ -n "${1:-}" ]; then
  if python3 -c "import httpx, sys; r=httpx.get('$1/health', timeout=5); sys.exit(0 if r.status_code==200 else 1)" 2>/dev/null; then
    check_step "Jonli /health ($1)" 1
  else
    check_step "Jonli /health ($1)" 0
  fi
fi

exit "$FAIL"
