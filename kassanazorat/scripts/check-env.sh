#!/usr/bin/env bash
set -euo pipefail

# Faqat o'zgaruvchi nomini va holatini ko'rsatadi; QIYMATLAR HECH QACHON CHIQARILMAYDI!
if [ -f .env ]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

check_var() {
  local name="$1"
  local req="$2"
  local val="${!name:-}"
  if [ -n "$val" ]; then
    echo "[TO'LDIRILGAN] $name"
  else
    if [ "$req" = "required" ]; then
      echo "[YO'Q - MAJBURIY] $name"
    else
      echo "[YO'Q - IXTIYORIY] $name"
    fi
  fi
}

echo "=== KassaNazorat Environment Tekshiruvi (qiymatlarsiz) ==="
check_var "DATABASE_URL" "required"
check_var "JWT_SECRET" "required"
check_var "JWT_SECRET_KEY" "required"
check_var "DEVICE_HMAC_SECRET" "required"
check_var "ENCRYPTION_KEY" "required"
check_var "APP_ENV" "optional"
check_var "APP_MODE" "optional"
check_var "CORS_ORIGINS" "optional"
check_var "TELEGRAM_BOT_TOKEN" "optional"
check_var "TELEGRAM_ADMIN_CHAT_ID" "optional"
check_var "EMAIL_PROVIDER" "optional"
check_var "EMAIL_API_KEY" "optional"
check_var "RENDER_EXTERNAL_URL" "optional"
check_var "NEXT_PUBLIC_API_URL" "optional"
