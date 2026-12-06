#!/usr/bin/env bash
set -euo pipefail

if [ -f .env ]; then
  echo ".env allaqachon mavjud. Zaxira nusxa: .env.bak"
  cp .env .env.bak
fi

JWT_SEC=$(python3 -c "import secrets; print(secrets.token_hex(32))")
ENC_SEC=$(python3 -c "import secrets; print(secrets.token_hex(32))")
PG_PASS=$(python3 -c "import secrets; print(secrets.token_urlsafe(18))")

cp .env.example .env
python3 - << EOF
from pathlib import Path
p = Path(".env")
t = p.read_text(encoding="utf-8")
t = t.replace("dev-jwt-secret-change-in-production-32bytes", "$JWT_SEC")
t = t.replace("dev-fernet-seed-change-in-production-32b", "$ENC_SEC")
t = t.replace("kassanazorat_pass", "$PG_PASS")
p.write_text(t, encoding="utf-8")
EOF
echo "Yangi kriptografik sirlar .env ga yozildi."
