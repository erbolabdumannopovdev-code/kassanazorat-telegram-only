#!/usr/bin/env bash
set -euo pipefail
DB_PATH="${KASSANAZORAT_DB_PATH:-data/kassanazorat.db}"
BACKUP_DIR="data/backups"
mkdir -p "$BACKUP_DIR"
STAMP=$(date +%Y%m%d_%H%M%S)
cp "$DB_PATH" "$BACKUP_DIR/kassanazorat_$STAMP.db"
python3 -c "import sqlite3; c=sqlite3.connect('$BACKUP_DIR/kassanazorat_$STAMP.db'); print(c.execute('PRAGMA integrity_check').fetchone()[0])"
echo "Backup va tiklash tekshiruvi yakunlandi: $BACKUP_DIR/kassanazorat_$STAMP.db"
