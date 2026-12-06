#!/bin/bash
# 云账 Cloud Accounting 部署脚本
# 用法: bash deploy.sh [端口，默认 8007]
set -euo pipefail

PORT="${1:-8007}"
APP_DIR="/opt/cloud-accounting"
BACKEND_DIR="$APP_DIR/backend"

echo "==> 1/5 检查环境"
command -v python3 >/dev/null || { echo "缺少 python3，请先安装"; exit 1; }
python3 --version

echo "==> 2/5 准备目录"
mkdir -p "$APP_DIR"
cd "$BACKEND_DIR"

echo "==> 3/5 创建虚拟环境并安装依赖"
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip -q
pip install -r requirements.txt -q

echo "==> 4/5 配置环境变量（.env）"
if [ ! -f .env ]; then
  SECRET=$(openssl rand -hex 32 2>/dev/null || python3 -c "import secrets;print(secrets.token_hex(32))")
  cat > .env <<EOF
DATABASE_URL=sqlite+aiosqlite:///./cloud_accounting.db
SECRET_KEY=${SECRET}
LLM_PROVIDER=deepseek
LLM_API_KEY=
LLM_BASE_URL=https://api.deepseek.com
LLM_MODEL=deepseek-chat
OCR_PROVIDER=mock
EOF
  echo "   已生成 .env —— 请编辑 $BACKEND_DIR/.env 填写 LLM_API_KEY"
else
  echo "   .env 已存在，跳过"
fi

echo "==> 5/5 启动服务（端口 $PORT）"
pkill -f "uvicorn app.main" 2>/dev/null || true
sleep 1
nohup python -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT" > /var/log/cloud-accounting.log 2>&1 &
sleep 3
echo "   健康检查: $(curl -s http://localhost:$PORT/health || echo '未响应')"
echo ""
echo "部署完成！访问 http://<服务器IP>:$PORT"
