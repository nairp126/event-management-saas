#!/bin/bash
set -e

echo "=== Stopping application ==="

# Stop the application service if running
if systemctl is-active --quiet attendance-saas; then
    echo "Stopping attendance-saas service..."
    systemctl stop attendance-saas
    echo "Service stopped."
else
    echo "Service not running, nothing to stop."
fi

echo "=== Stop complete ==="
