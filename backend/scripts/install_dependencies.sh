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

# Activate virtual environment and install dependencies
source $VENV_DIR/bin/activate

echo "Installing Python dependencies..."
pip install --upgrade pip
pip install -r $APP_DIR/requirements.txt

echo "Running database migrations..."
cd $APP_DIR
$VENV_DIR/bin/alembic upgrade head

echo "=== Dependencies installed ==="
