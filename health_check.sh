#!/bin/bash
# ==============================================================
# Voice Resume Backend - Health Check Script
# ==============================================================
# Use this script to verify the deployment is working correctly
# Usage: ./health_check.sh [domain]
# ==============================================================

DOMAIN=${1:-"server.voiceresume.xyz"}
PROTOCOL="https"

echo "================================================"
echo "  Voice Resume - Health Check"
echo "  Domain: $DOMAIN"
echo "================================================"
echo ""

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Track results
PASSED=0
FAILED=0

# Function to test endpoint
test_endpoint() {
    local name=$1
    local url=$2
    local expected=$3
    
    echo -n "Testing $name... "
    
    response=$(curl -s -o /dev/null -w "%{http_code}" --max-time 10 "$url")
    
    if [ "$response" == "$expected" ]; then
        echo -e "${GREEN}✓ PASSED${NC} (HTTP $response)"
        ((PASSED++))
    else
        echo -e "${RED}✗ FAILED${NC} (Expected $expected, got $response)"
        ((FAILED++))
    fi
}

# Function to test endpoint with content
test_endpoint_content() {
    local name=$1
    local url=$2
    local search=$3
    
    echo -n "Testing $name... "
    
    response=$(curl -s --max-time 10 "$url")
    
    if echo "$response" | grep -q "$search"; then
        echo -e "${GREEN}✓ PASSED${NC}"
        ((PASSED++))
    else
        echo -e "${RED}✗ FAILED${NC} (Expected content not found)"
        ((FAILED++))
    fi
}

echo "1. Basic Connectivity Tests"
echo "----------------------------"

# Test health endpoint
test_endpoint "Health Endpoint" "${PROTOCOL}://${DOMAIN}/health" "200"

# Test home page
test_endpoint "Home Page" "${PROTOCOL}://${DOMAIN}/" "200"

# Test admin login page
test_endpoint "Admin Login" "${PROTOCOL}://${DOMAIN}/admin/login" "200"

echo ""
echo "2. API Endpoint Tests"
echo "----------------------------"

# Test session start
echo -n "Testing API: Start Session... "
response=$(curl -s -X POST "${PROTOCOL}://${DOMAIN}/api/start-session" \
    -H "Content-Type: application/json" \
    --max-time 15)

if echo "$response" | grep -q "session_id"; then
    echo -e "${GREEN}✓ PASSED${NC}"
    ((PASSED++))
else
    echo -e "${RED}✗ FAILED${NC}"
    echo "  Response: $response"
    ((FAILED++))
fi

echo ""
echo "3. Health Check Content"
echo "----------------------------"

# Test health endpoint content
test_endpoint_content "Health Status" "${PROTOCOL}://${DOMAIN}/health" "healthy"

echo ""
echo "4. SSL Certificate Test"
echo "----------------------------"

echo -n "Testing SSL Certificate... "
if curl -s -I "https://${DOMAIN}" 2>&1 | grep -q "HTTP/2 200\|HTTP/1.1 200"; then
    echo -e "${GREEN}✓ PASSED${NC}"
    ((PASSED++))
else
    echo -e "${YELLOW}! WARNING${NC} (HTTPS may not be configured)"
    ((FAILED++))
fi

echo ""
echo "5. WebSocket Test"
echo "----------------------------"
echo -n "Testing Socket.IO endpoint... "
response=$(curl -s -o /dev/null -w "%{http_code}" --max-time 5 "${PROTOCOL}://${DOMAIN}/socket.io/?EIO=4&transport=polling")
if [ "$response" == "200" ] || [ "$response" == "400" ]; then
    echo -e "${GREEN}✓ PASSED${NC} (Socket.IO responding)"
    ((PASSED++))
else
    echo -e "${YELLOW}! Check${NC} (HTTP $response)"
    ((FAILED++))
fi

echo ""
echo "================================================"
echo "  Results: $PASSED passed, $FAILED failed"
echo "================================================"

if [ $FAILED -eq 0 ]; then
    echo -e "${GREEN}All tests passed! Deployment is healthy.${NC}"
    exit 0
else
    echo -e "${YELLOW}Some tests failed. Please check the logs.${NC}"
    echo "Run: sudo journalctl -u voiceresume -n 50"
    exit 1
fi
