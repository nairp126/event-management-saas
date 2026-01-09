#!/bin/bash
set -e

echo "=== Validating service ==="

# Wait for service to be active
sleep 5

# Check if service is running
if systemctl is-active --quiet attendance-saas; then
    echo "Service is running."
else
    echo "ERROR: Service is not running!"
    echo "=== Service Status ==="
    systemctl status attendance-saas --no-pager || true
    echo "=== Recent Logs ==="
    journalctl -u attendance-saas -n 50 --no-pager || true
    exit 1
fi

# Health check
echo "Performing health check..."
for i in {1..10}; do
    if curl -sf http://localhost:8000/health > /dev/null 2>&1; then
        echo "Health check passed!"
        exit 0
    fi
    echo "Waiting for application to be ready... ($i/10)"
    sleep 3
done

echo "ERROR: Health check failed after 10 attempts"
echo "=== Service Status ==="
systemctl status attendance-saas --no-pager || true
echo "=== Recent Logs (last 100 lines) ==="
journalctl -u attendance-saas -n 100 --no-pager || true
echo "=== Process Check ==="
ps aux | grep -E "(uvicorn|python)" || true
echo "=== Port Check ==="
ss -tlnp | grep 8000 || netstat -tlnp | grep 8000 || echo "Port 8000 not listening"
exit 1
