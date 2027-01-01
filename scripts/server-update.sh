#!/bin/bash
# ============================================
# 服务器一键更新部署脚本（在公网服务器上运行）
#
# 用法:
#   cd /opt/edu-platform && bash scripts/server-update.sh
#
# 流程: git pull → 后端依赖 → 前端构建 → 重启服务 → 自检
#
# 环境变量:
#   SKIP_FRONTEND=1  跳过前端构建（本机内存不足时，改由开发机构建后上传 dist）
# ============================================

set -e

APP_DIR="${APP_DIR:-/opt/edu-platform}"
BACKEND_SVC="${BACKEND_SVC:-edu-backend}"

cd "$APP_DIR"

echo "=========================================="
echo "  AI学习平台 · 服务器更新部署"
echo "=========================================="

# 1. 拉取最新代码
echo ""
echo "📥 [1/5] 拉取最新代码..."
BEFORE=$(git rev-parse --short HEAD)
if [ -n "${DEPLOY_REPO:-}" ]; then
  git fetch "$DEPLOY_REPO" "refs/heads/${DEPLOY_BRANCH:?}"
  if [ "$(git rev-parse FETCH_HEAD)" != "${DEPLOY_COMMIT:?}" ]; then
    echo "❌ GitHub 分支已更新，请重新部署"
    exit 1
  fi
  git merge --ff-only "$DEPLOY_COMMIT"
else
  git pull --ff-only
fi
AFTER=$(git rev-parse --short HEAD)
if [ "$BEFORE" = "$AFTER" ]; then
  echo "   代码无变化 ($BEFORE)，继续执行以确保服务一致性"
else
  echo "   已更新: $BEFORE → $AFTER"
  git log --oneline "$BEFORE..$AFTER" | head -10
fi

# 2. 后端依赖（requirements.txt 有变化才装）
echo ""
echo "🐍 [2/5] 检查后端依赖..."
cd "$APP_DIR/backend"
source venv/bin/activate
if git diff --name-only "$BEFORE" "$AFTER" 2>/dev/null | grep -q "backend/requirements.txt"; then
  echo "   requirements.txt 有变化，重新安装..."
  pip install -r requirements.txt -q
else
  echo "   无变化，跳过"
fi

# 3. 数据库迁移（如有 alembic 变更）
if git diff --name-only "$BEFORE" "$AFTER" 2>/dev/null | grep -q "backend/alembic/"; then
  echo "   检测到数据库迁移文件，执行 alembic upgrade..."
  alembic upgrade head || echo "   ⚠️ 迁移失败，请人工检查"
fi
deactivate

# 4. 前端构建（frontend/ 有变化才构建）
echo ""
echo "🌐 [3/5] 检查前端..."
cd "$APP_DIR/frontend"
if [ "$SKIP_FRONTEND" = "1" ]; then
  echo "   已跳过（SKIP_FRONTEND=1，dist 由开发机构建上传）"
  [ -f dist/index.html ] && echo "   现有 dist 时间: $(date -r dist/index.html '+%Y-%m-%d %H:%M')" || echo "   ⚠️ dist 不存在，请从开发机上传"
elif [ "$BEFORE" = "$AFTER" ] || git diff --name-only "$BEFORE" "$AFTER" 2>/dev/null | grep -q "^frontend/"; then
  if git diff --name-only "$BEFORE" "$AFTER" 2>/dev/null | grep -q "frontend/package.json"; then
    echo "   package.json 有变化，npm install..."
    npm install --silent
  fi
  echo "   构建生产版本..."
  npm run build
else
  echo "   前端无变化，跳过构建"
fi

# 5. 重启后端
echo ""
echo "🔄 [4/5] 重启后端服务..."
systemctl restart "$BACKEND_SVC"
systemctl is-active "$BACKEND_SVC" >/dev/null || {
  echo "   ❌ 后端启动失败！最近日志:"
  journalctl -u "$BACKEND_SVC" -n 20 --no-pager
  exit 1
}
# 等待应用真正就绪（启动需加载模型/建连，约需 5-15 秒）
printf "   等待服务就绪"
for i in $(seq 1 30); do
  if curl -s -o /dev/null --connect-timeout 2 http://127.0.0.1:8000/docs; then
    echo " ✅ (耗时 ${i}s)"
    break
  fi
  printf "."
  sleep 1
  [ "$i" = "30" ] && { echo " ❌ 超时30s未就绪"; journalctl -u "$BACKEND_SVC" -n 20 --no-pager; exit 1; }
done

# 6. 自检
echo ""
echo "🔍 [5/5] 部署自检..."
printf "   后端API  http://127.0.0.1:8000/docs -> "
curl -s -o /dev/null -w "%{http_code}\n" --connect-timeout 5 http://127.0.0.1:8000/docs
printf "   前端页面 http://127.0.0.1/          -> "
curl -s -o /dev/null -w "%{http_code}\n" --connect-timeout 5 http://127.0.0.1/
printf "   API反代  http://127.0.0.1/api/v1/auth/login -> "
curl -s -o /dev/null -w "%{http_code}\n" --connect-timeout 5 -X POST http://127.0.0.1/api/v1/auth/login

echo ""
echo "=========================================="
echo "  ✅ 部署完成 (版本: $AFTER)"
echo "  如有异常请运行: bash scripts/server-report.sh"
echo "=========================================="
