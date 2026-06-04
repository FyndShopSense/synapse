#!/bin/bash
set -e

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

# Default database URL
DEFAULT_DB_URL="postgresql+asyncpg://postgres:postgres@localhost:5432/synapse"

# Use environment variable or default
DB_URL="${DATABASE_URL:-$DEFAULT_DB_URL}"

echo -e "${YELLOW}Synapse Database Migration Tool${NC}"
echo "=================================="
echo ""

# Check if alembic is installed
if ! command -v alembic &> /dev/null; then
    echo -e "${RED}Error: alembic is not installed${NC}"
    echo "Install with: pip install alembic"
    exit 1
fi

# Export for alembic
export DATABASE_URL="$DB_URL"

case "$1" in
    upgrade)
        TARGET="${2:-head}"
        echo -e "${YELLOW}Upgrading to: $TARGET${NC}"
        alembic upgrade "$TARGET"
        echo -e "${GREEN}✓ Migration complete${NC}"
        ;;
    downgrade)
        TARGET="${2:--1}"
        echo -e "${YELLOW}Downgrading to: $TARGET${NC}"
        alembic downgrade "$TARGET"
        echo -e "${GREEN}✓ Downgrade complete${NC}"
        ;;
    current)
        echo -e "${YELLOW}Current version:${NC}"
        alembic current
        ;;
    history)
        echo -e "${YELLOW}Migration history:${NC}"
        alembic history --verbose
        ;;
    revision)
        if [ -z "$2" ]; then
            echo -e "${RED}Error: Please provide a message${NC}"
            echo "Usage: $0 revision \"Add new field\""
            exit 1
        fi
        echo -e "${YELLOW}Creating new revision: $2${NC}"
        alembic revision --autogenerate -m "$2"
        echo -e "${GREEN}✓ Revision created${NC}"
        ;;
    heads)
        echo -e "${YELLOW}Available heads:${NC}"
        alembic heads
        ;;
    *)
        echo "Usage: $0 {upgrade|downgrade|current|history|revision|heads}"
        echo ""
        echo "Commands:"
        echo "  upgrade [target]     Upgrade to target (default: head)"
        echo "  downgrade [target]   Downgrade to target (default: -1)"
        echo "  current              Show current revision"
        echo "  history              Show migration history"
        echo "  revision \"message\"   Create new auto-generated revision"
        echo "  heads                Show available heads"
        echo ""
        echo "Environment:"
        echo "  DATABASE_URL         Database connection string"
        echo "                       Default: $DEFAULT_DB_URL"
        exit 1
        ;;
esac
