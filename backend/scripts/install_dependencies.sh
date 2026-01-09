#!/bin/bash
set -e

echo "=== Installing dependencies ==="

APP_DIR="/opt/attendance-saas/app"
VENV_DIR="/opt/attendance-saas/venv"

# Ensure virtual environment exists
if [ ! -d "$VENV_DIR" ]; then
    echo "Creating virtual environment..."
    python3 -m venv $VENV_DIR
fi

# Install dependencies (running as root)
echo "Installing Python dependencies..."
$VENV_DIR/bin/pip install --upgrade pip
$VENV_DIR/bin/pip install -r $APP_DIR/requirements.txt

# Run database migrations
echo "Running database migrations..."
cd $APP_DIR
$VENV_DIR/bin/alembic upgrade head || echo "WARNING: Migrations failed (may be expected on first deploy)"

# Fix ownership so appuser can run the application
echo "Setting ownership to appuser..."
chown -R appuser:appuser /opt/attendance-saas

echo "=== Dependencies installed ==="
