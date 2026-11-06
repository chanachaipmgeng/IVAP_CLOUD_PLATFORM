#!/bin/bash
# ============================================
# IVAP Backup Script - Linux Server
# Backup ไฟล์ sensitive ไว้ใน .backup/
# ============================================
# Usage:
#   chmod +x scripts/backup-env.sh
#   ./scripts/backup-env.sh

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$SCRIPT_DIR")"
BACKUP="$ROOT/.backup"

echo -e "${CYAN}=== IVAP Backup Script ===${NC}"
echo -e "Backup to: ${BACKUP}"
echo ""

mkdir -p "$BACKUP/env" "$BACKUP/db" "$BACKUP/models"

# --- Backup ENV files ---
echo -e "${YELLOW}[ENV Files]${NC}"

backup_env() {
    local src="$1"
    local dst="$2"
    if [ -f "$ROOT/$src" ]; then
        cp "$ROOT/$src" "$BACKUP/$dst"
        echo -e "  ${GREEN}OK${NC}: $src"
    else
        echo -e "  ${RED}SKIP${NC}: $src (not found)"
    fi
}

backup_env ".env.prod"         "env/.env.prod"
backup_env ".env.local"        "env/.env.local"
backup_env "IVAP_SERVICE/.env" "env/IVAP_SERVICE.env"

# --- Backup DB dump ---
echo ""
echo -e "${YELLOW}[Database]${NC}"
if [ -f "$ROOT/backup_data.sql" ]; then
    cp "$ROOT/backup_data.sql" "$BACKUP/db/backup_data.sql"
    echo -e "  ${GREEN}OK${NC}: backup_data.sql"
else
    echo -e "  ${RED}SKIP${NC}: backup_data.sql (not found)"
fi

# --- Backup Model Weights ---
echo ""
echo -e "${YELLOW}[Model Weights]${NC}"
PT_COUNT=0
find "$ROOT" -name "*.pt" -not -path "*/.backup/*" -not -path "*/node_modules/*" | while read -r pt; do
    REL="${pt#$ROOT/}"
    SAFE_NAME=$(echo "$REL" | tr '/' '_')
    cp "$pt" "$BACKUP/models/$SAFE_NAME"
    echo -e "  ${GREEN}OK${NC}: $REL"
    PT_COUNT=$((PT_COUNT + 1))
done

if [ "$PT_COUNT" = "0" ]; then
    # Check if find found anything by counting
    ACTUAL=$(find "$ROOT" -name "*.pt" -not -path "*/.backup/*" -not -path "*/node_modules/*" | wc -l)
    if [ "$ACTUAL" = "0" ]; then
        echo -e "  ${RED}SKIP${NC}: No .pt files found"
    fi
fi

echo ""
echo -e "${CYAN}=== Backup Complete ===${NC}"
echo -e "Location: $BACKUP"
echo ""
ls -lhR "$BACKUP" 2>/dev/null | head -30
