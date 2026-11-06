#!/bin/bash
# ============================================
# IVAP Safe Pull Script - Linux Server
# ใช้บน server ก่อน git pull เพื่อ backup ไฟล์ sensitive
# ============================================
# Usage:
#   chmod +x scripts/safe-pull.sh
#   ./scripts/safe-pull.sh
# ============================================

set -e

# สี
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

# ไปที่ root ของ IVAP_SERVICE
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR/.."
ROOT="$(pwd)"

echo -e "${CYAN}=== IVAP Safe Pull Script ===${NC}"
echo -e "Directory: ${ROOT}"
echo ""

# ============================================
# Step 1: Backup ก่อน pull
# ============================================
echo -e "${YELLOW}[Step 1] Backup sensitive files...${NC}"

BACKUP_DIR="${ROOT}/.pull-backup"
mkdir -p "$BACKUP_DIR"

# Backup .env
if [ -f ".env" ]; then
    cp .env "$BACKUP_DIR/.env"
    echo -e "  ${GREEN}OK${NC}: .env"
else
    echo -e "  ${RED}SKIP${NC}: .env (not found)"
fi

# Backup runs/ (model weights)
if [ -d "runs" ]; then
    cp -r runs "$BACKUP_DIR/runs"
    echo -e "  ${GREEN}OK${NC}: runs/ (model weights)"
else
    echo -e "  ${RED}SKIP${NC}: runs/ (not found)"
fi

# Backup models/ ถ้ามี
if [ -d "models" ]; then
    cp -r models "$BACKUP_DIR/models"
    echo -e "  ${GREEN}OK${NC}: models/"
else
    echo -e "  ${RED}SKIP${NC}: models/ (not found)"
fi

echo ""

# ============================================
# Step 2: Git Pull
# ============================================
echo -e "${YELLOW}[Step 2] Git pull...${NC}"
git pull
echo ""

# ============================================
# Step 3: Restore files
# ============================================
echo -e "${YELLOW}[Step 3] Restore sensitive files...${NC}"

# Restore .env
if [ -f "$BACKUP_DIR/.env" ]; then
    cp "$BACKUP_DIR/.env" .env
    echo -e "  ${GREEN}OK${NC}: .env restored"
fi

# Restore runs/
if [ -d "$BACKUP_DIR/runs" ]; then
    cp -r "$BACKUP_DIR/runs" runs
    echo -e "  ${GREEN}OK${NC}: runs/ restored"
fi

# Restore models/
if [ -d "$BACKUP_DIR/models" ]; then
    cp -r "$BACKUP_DIR/models" models
    echo -e "  ${GREEN}OK${NC}: models/ restored"
fi

echo ""

# ============================================
# Step 4: Cleanup temp backup
# ============================================
echo -e "${YELLOW}[Step 4] Cleanup temp backup...${NC}"
rm -rf "$BACKUP_DIR"
echo -e "  ${GREEN}OK${NC}: .pull-backup/ removed"

echo ""

# ============================================
# Step 5: Verify
# ============================================
echo -e "${YELLOW}[Step 5] Verify files...${NC}"

check_file() {
    if [ -f "$1" ] || [ -d "$1" ]; then
        echo -e "  ${GREEN}EXISTS${NC}: $1"
    else
        echo -e "  ${RED}MISSING${NC}: $1"
    fi
}

check_file ".env"
check_file "runs"
check_file "models"

echo ""
echo -e "${CYAN}=== Safe Pull Complete ===${NC}"
echo -e "git status:"
git status --short | head -5
echo ""
echo -e "${GREEN}Server is ready!${NC}"
