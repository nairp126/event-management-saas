#!/bin/bash
set -e

echo "=============================================="
echo "=== Validating Service ==="
echo "=============================================="
echo "Timestamp: $(date)"

# Wait for service to be active
echo "Waiting 5 seconds for service to initialize..."
sleep 5

echo ""
echo "=== Pre-Check: .env File ==="
if [ -f /opt/attendance-saas/.env ]; then
    echo ".env file exists"
    echo "Contents (passwords hidden):"
    grep -v PASSWORD /opt/attendance-saas/.env 2>/dev/null || echo "Could not read .env"
else
    echo "ERROR: .env file NOT FOUND at /opt/attendance-saas/.env!"
fi

echo ""
echo "=== Service Check ==="
if systemctl is-active --quiet attendance-saas; then
    echo "Service is running."
else
    echo "ERROR: Service is not running!"
    echo ""
    echo "=== Service Status ==="
    systemctl status attendance-saas --no-pager 2>&1 || true
    echo ""
    echo "=== Recent Logs (last 100 lines) ==="
    journalctl -u attendance-saas -n 100 --no-pager 2>&1 || true
    echo ""
    echo "=== Python Import Test ==="
    cd /opt/attendance-saas/app
    /opt/attendance-saas/venv/bin/python3 -c "
import sys
print('Python:', sys.executable)
print('Path:', sys.path)
try:
    import app
    print('app module: OK')
except ImportError as e:
    print('app module FAILED:', e)
try:
    from app.config import settings
    print('settings: OK')
except Exception as e:
    print('settings FAILED:', e)
try:
    from app.config.database import DATABASE_URL
    print('database: OK')
except Exception as e:
    print('database FAILED:', e)
" 2>&1 || echo "Python import test failed"
    exit 1
fi

echo ""
echo "=== Health Check ==="
echo "Performing health check on http://localhost:8000/health ..."
for i in {1..10}; do
    HTTP_CODE=$(curl -sf -o /tmp/health_response.txt -w "%{http_code}" http://localhost:8000/health 2>/dev/null || echo "000")
    if [ "$HTTP_CODE" = "200" ]; then
        echo "Health check passed! (HTTP $HTTP_CODE)"
        echo "Response:"
        cat /tmp/health_response.txt 2>/dev/null || true
        echo ""
        echo "=============================================="
        echo "=== Service Validation PASSED ==="
        echo "=============================================="
        exit 0
    fi
    echo "Attempt $i/10: HTTP $HTTP_CODE - waiting..."
    sleep 3
done

echo ""
echo "ERROR: Health check failed after 10 attempts"
echo ""
echo "=== Last Health Response ==="
cat /tmp/health_response.txt 2>/dev/null || echo "No response captured"

echo ""
echo "=== Service Status ==="
systemctl status attendance-saas --no-pager 2>&1 || true

echo ""
echo "=== Recent Logs (last 150 lines) ==="
journalctl -u attendance-saas -n 150 --no-pager 2>&1 || true

echo ""
echo "=== Process Check ==="
ps aux | grep -E "(uvicorn|python|attendance)" 2>&1 || echo "No matching processes"

echo ""
echo "=== Port Check ==="
ss -tlnp 2>/dev/null | grep -E "(8000|LISTEN)" || netstat -tlnp 2>/dev/null | grep 8000 || echo "Port 8000 not listening"

echo ""
echo "=== Network Interfaces ==="
ip addr show 2>/dev/null | grep -E "(inet |eth|ens)" || ifconfig 2>/dev/null | grep -E "(inet |eth)" || echo "Could not get network info"

echo ""
echo "=== Memory Check ==="
free -m 2>/dev/null || echo "Could not get memory info"

echo ""
echo "=== Python Import Test ==="
cd /opt/attendance-saas/app
/opt/attendance-saas/venv/bin/python3 -c "
import sys
print('Python:', sys.executable)
print('Python version:', sys.version)
print('Working dir:', __import__('os').getcwd())
print()
print('Attempting imports...')
try:
    import app
    print('  app: OK')
except Exception as e:
    print('  app FAILED:', type(e).__name__, str(e)[:100])
try:
    from app.config.settings import get_settings
    settings = get_settings()
    print('  settings: OK')
    print('    ENVIRONMENT:', settings.ENVIRONMENT)
    print('    DATABASE_HOST:', settings.DATABASE_HOST)
except Exception as e:
    print('  settings FAILED:', type(e).__name__, str(e)[:200])
try:
    from app.main import app as fastapi_app
    print('  main.app: OK')
except Exception as e:
    print('  main.app FAILED:', type(e).__name__, str(e)[:200])
" 2>&1 || echo "Python import test failed completely"

echo ""
echo "=============================================="
echo "=== Service Validation FAILED ==="
echo "=============================================="
exit 1
