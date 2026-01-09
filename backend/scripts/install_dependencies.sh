#!/bin/bash
set -e

echo "=== Installing dependencies ==="
echo "Current user: $(whoami)"
echo "Current directory: $(pwd)"

APP_DIR="/opt/attendance-saas/app"
VENV_DIR="/opt/attendance-saas/venv"

# Ensure base directory exists
mkdir -p /opt/attendance-saas
chown -R appuser:appuser /opt/attendance-saas

# Check for python3
echo "Checking for Python3..."
if ! command -v python3 &> /dev/null; then
    echo "ERROR: python3 not found. Installing..."
    dnf install -y python3 python3-pip || yum install -y python3 python3-pip
fi

echo "Python version: $(python3 --version)"

# Ensure virtual environment exists
if [ ! -f "$VENV_DIR/bin/pip" ]; then
    echo "Creating virtual environment at $VENV_DIR..."
    rm -rf "$VENV_DIR"  # Clean up any partial venv
    python3 -m venv "$VENV_DIR"
    if [ ! -f "$VENV_DIR/bin/pip" ]; then
        echo "ERROR: Failed to create virtual environment!"
        ls -la "$VENV_DIR" || true
        exit 1
    fi
    echo "Virtual environment created successfully"
fi

echo "Pip location: $VENV_DIR/bin/pip"
ls -la "$VENV_DIR/bin/" | head -5

# Install dependencies (running as root)
echo "Installing Python dependencies..."
"$VENV_DIR/bin/pip" install --upgrade pip
"$VENV_DIR/bin/pip" install -r "$APP_DIR/requirements.txt"

# Run database migrations (allow failure on first deploy)
echo "Running database migrations..."
cd "$APP_DIR"
"$VENV_DIR/bin/alembic" upgrade head || echo "WARNING: Migrations failed (may be expected on first deploy)"

# Fix ownership so appuser can run the application
echo "Setting ownership to appuser..."
chown -R appuser:appuser /opt/attendance-saas

echo "=== Dependencies installed ==="
