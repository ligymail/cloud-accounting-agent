#!/bin/bash
# 更新生产环境后端：允许删除当月凭证 + 保存发票原始文件
# 用法：在项目根目录执行 bash deploy_backend_update.sh
set -euo pipefail

HOST="root@117.72.9.215"
APP_DIR="/opt/cloud-accounting/backend"
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
PKG="/tmp/cloud-accounting-backend-update.tgz"

echo "==> 1/4 打包后端改动"
tar czf "$PKG" -C "$PROJECT_DIR/backend" \
  app/api/vouchers.py \
  app/api/documents.py \
  app/services/invoice_service.py

echo "==> 2/4 上传到服务器"
scp -o StrictHostKeyChecking=no "$PKG" "$HOST:/tmp/"

echo "==> 3/4 解压并重启服务"
ssh -o StrictHostKeyChecking=no "$HOST" bash -s <<EOF
set -e
tar xzf /tmp/cloud-accounting-backend-update.tgz -C "$APP_DIR"
pkill -f "uvicorn app.main" || true
sleep 1
cd "$APP_DIR"
source venv/bin/activate
nohup python -m uvicorn app.main:app --host 0.0.0.0 --port 8007 >> /var/log/cloud-accounting.log 2>&1 &
sleep 3
echo "==> 4/4 健康检查"
curl -s http://127.0.0.1:8007/health
echo
EOF

echo "部署完成"
