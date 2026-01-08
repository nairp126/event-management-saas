#!/bin/bash
set -e

echo "=== Starting application ==="

APP_DIR="/opt/attendance-saas/app"

# Update systemd service file to point to the new app location
cat > /etc/systemd/system/attendance-saas.service << 'EOF'
[Unit]
Description=Attendance SaaS Application
After=network.target

[Service]
Type=exec
User=appuser
Group=appuser
WorkingDirectory=/opt/attendance-saas/app/app
Environment=PATH=/opt/attendance-saas/venv/bin
EnvironmentFile=/opt/attendance-saas/.env
ExecStart=/opt/attendance-saas/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
Restart=always
RestartSec=10

# Logging
StandardOutput=journal
StandardError=journal
SyslogIdentifier=attendance-saas

# Security
NoNewPrivileges=yes
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
EOF

# Reload systemd and start service
systemctl daemon-reload
systemctl enable attendance-saas
systemctl start attendance-saas

echo "=== Application started ==="
