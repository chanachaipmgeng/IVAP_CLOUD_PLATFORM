#!/bin/bash
# ============================================
# IVAP Restore Script - Linux Server
# Restore ไฟล์ sensitive จาก .backup/ กลับที่เดิม
# ============================================
# Usage:
#   chmod +x scripts/restore-env.sh
#   ./scripts/restore-env.sh

set -e

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$SCRIPT_DIR")"
BACKUP="$ROOT/.backup"

echo -e "${CYAN}=== IVAP Restore Script ===${NC}"
echo -e "Restore from: ${BACKUP}"
echo ""

if [ ! -d "$BACKUP" ]; then
    echo -e "${RED}ERROR: .backup/ folder not found!${NC}"
    echo "Run backup-env.sh first."
    exit 1
fi

# --- Restore ENV files ---
echo -e "${YELLOW}[ENV Files]${NC}"

restore_env() {
    local src="$1"
    local dst="$2"
    if [ -f "$BACKUP/$src" ]; then
        mkdir -p "$(dirname "$ROOT/$dst")"
        cp "$BACKUP/$src" "$ROOT/$dst"
        echo -e "  ${GREEN}OK${NC}: $dst"
    else
        echo -e "  ${RED}SKIP${NC}: $src (not in backup)"
    fi
}

restore_env "env/.env.prod"         ".env.prod"
restore_env "env/.env.local"        ".env.local"
restore_env "env/IVAP_SERVICE.env"  "IVAP_SERVICE/.env"

# --- Restore DB dump ---
echo ""
echo -e "${YELLOW}[Database]${NC}"
if [ -f "$BACKUP/db/backup_data.sql" ]; then
    cp "$BACKUP/db/backup_data.sql" "$ROOT/backup_data.sql"
    echo -e "  ${GREEN}OK${NC}: backup_data.sql"
else
    echo -e "  ${RED}SKIP${NC}: backup_data.sql (not in backup)"
fi

echo ""
echo -e "${CYAN}=== Restore Complete ===${NC}"
echo ""
echo -e "${YELLOW}NOTE:${NC} Model weights (.pt) need to be copied manually from:"
echo -e "  $BACKUP/models/"
