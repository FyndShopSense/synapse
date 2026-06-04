#!/bin/bash
set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${YELLOW}========================================${NC}"
echo -e "${YELLOW}Synapse E2E Integration Test Runner${NC}"
echo -e "${YELLOW}========================================${NC}"
echo ""

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo -e "${RED}Error: Docker is not running${NC}"
    exit 1
fi

# Start infrastructure
echo -e "${YELLOW}Starting infrastructure...${NC}"
docker-compose -f docker-compose.test.yml up -d

# Wait for services to be ready
echo -e "${YELLOW}Waiting for services to be ready...${NC}"

# Wait for PostgreSQL
echo -n "  PostgreSQL: "
for i in {1..30}; do
    if docker-compose -f docker-compose.test.yml exec -T postgres pg_isready -U postgres > /dev/null 2>&1; then
        echo -e "${GREEN}ready${NC}"
        break
    fi
    sleep 1
    echo -n "."
done

# Wait for Redis
echo -n "  Redis: "
for i in {1..30}; do
    if docker-compose -f docker-compose.test.yml exec -T redis redis-cli ping > /dev/null 2>&1; then
        echo -e "${GREEN}ready${NC}"
        break
    fi
    sleep 1
    echo -n "."
done

# Wait for Temporal
echo -n "  Temporal: "
for i in {1..60}; do
    if nc -z localhost 7233 2>/dev/null; then
        echo -e "${GREEN}ready${NC}"
        break
    fi
    sleep 1
    echo -n "."
done

echo ""

# Run tests
echo -e "${YELLOW}Running tests...${NC}"
echo ""

# Set environment variables
export DATABASE_URL="postgresql+asyncpg://postgres:postgres@localhost:5432/synapse_test"
export REDIS_URL="redis://localhost:6379"
export TEMPORAL_HOST="localhost:7233"

# Run basic tests first
echo -e "${YELLOW}Running basic connectivity tests...${NC}"
python3 tests/integration/test_e2e_streaming.py --basic

if [ "$1" == "--full" ]; then
    echo ""
    echo -e "${YELLOW}Running full E2E tests with Temporal...${NC}"
    python3 tests/integration/test_e2e_streaming.py --full
fi

echo ""
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}All tests completed!${NC}"
echo -e "${GREEN}========================================${NC}"

# Optionally stop infrastructure
if [ "$2" == "--cleanup" ]; then
    echo ""
    echo -e "${YELLOW}Cleaning up infrastructure...${NC}"
    docker-compose -f docker-compose.test.yml down -v
    echo -e "${GREEN}Done${NC}"
fi
