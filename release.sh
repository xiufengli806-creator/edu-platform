#!/bin/bash
# ============================================
# 大版本发布脚本
#
# 用法:
#   ./release.sh 1.0.0 "新功能描述"           # 设置新版本并发布
#   ./release.sh 1.0.0 "新功能描述" --force    # 强制更新
#
# 功能:
#   1. 设置 VERSION 文件为新版本号
#   2. 编译 APK
#   3. 打 git tag
#   4. 上传 APK 到 git release（gitee）
#   5. 发布版本到后端 API
# ============================================

set -e
set -o pipefail

SERVER="root@60.205.216.41"
REMOTE_DIR="/opt/edu-platform"
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

# 参数解析
if [ $# -lt 2 ]; then
  echo "用法: $0 <version> <changelog> [--force]"
  echo "示例: $0 1.0.0 \"新增数学功能\" --force"
  exit 1
fi

NEW_VERSION="$1"
CHANGELOG="$2"
IS_FORCE=false

if [ "$3" = "--force" ]; then
  IS_FORCE=true
fi

# 验证版本号格式
if ! echo "$NEW_VERSION" | grep -qE '^[0-9]+\.[0-9]+\.[0-9]+$'; then
  echo "❌ 版本号格式错误，应为 major.minor.patch，如 1.0.0"
  exit 1
fi

echo "=========================================="
echo "  🚀 大版本发布: v$NEW_VERSION"
echo "=========================================="
echo ""
echo "  更新日志: $CHANGELOG"
echo "  强制更新: $IS_FORCE"
echo ""

# 1. 更新 VERSION 文件
echo "▶ [1/6] 更新版本号..."
echo "$NEW_VERSION" > "$PROJECT_DIR/VERSION"
echo "   ✓ VERSION 文件已更新为 $NEW_VERSION"

# 2. 编译 APK
echo ""
echo "▶ [2/6] 编译 APK..."
cd "$PROJECT_DIR/frontend"

# 校验 .env.app
ENV_APP_URL=$(grep -E "^VITE_API_BASE_URL=" .env.app | cut -d= -f2- | tr -d ' ')
SERVER_IP="60.205.216.41"
if [ "$ENV_APP_URL" != "http://$SERVER_IP" ]; then
  echo "❌ .env.app 的 VITE_API_BASE_URL 不是生产地址"
  exit 1
fi

# capacitor-android 要求 JDK 21；探测顺序同 deploy-all.sh（已导出 → Android Studio JBR → Homebrew openjdk@21）
if [ -z "${JAVA_HOME:-}" ] || [ ! -x "$JAVA_HOME/bin/java" ]; then
  for cand in "/Applications/Android Studio.app/Contents/jbr/Contents/Home" \
              "/opt/homebrew/opt/openjdk@21" \
              "/opt/homebrew/opt/openjdk"; do
    [ -x "$cand/bin/java" ] && { JAVA_HOME="$cand"; break; }
  done
fi
export JAVA_HOME
[ -x "${JAVA_HOME:-}/bin/java" ] || { echo "❌ 找不到 JDK（需 JDK 21），请 export JAVA_HOME 后重试"; exit 1; }
# 同 deploy-all.sh：带管道的 tail 会吞掉构建退出码，失败时下面 [ -f ] 会命中旧包
npm run app:apk > /tmp/apk-release-build.log 2>&1 || { tail -20 /tmp/apk-release-build.log; echo "❌ APK 构建失败"; exit 1; }
tail -3 /tmp/apk-release-build.log
# 用绝对路径，避免后续 cd 回仓库根后相对路径失效（scp 报 No such file）
APK_PROD="$PROJECT_DIR/frontend/android/app/build/outputs/apk/debug/app-debug.apk"
[ -f "$APK_PROD" ] || { echo "❌ APK 构建失败"; exit 1; }
echo "   ✓ APK 构建成功: $(du -h "$APK_PROD" | cut -f1)"

# 3. 保存带版本号的 APK
echo ""
echo "▶ [3/6] 保存版本 APK..."
mkdir -p "$PROJECT_DIR/releases"
cp "$APK_PROD" "$PROJECT_DIR/releases/edu-app-v${NEW_VERSION}.apk"
cp "$APK_PROD" "$PROJECT_DIR/AI学习平台.apk"
echo "   ✓ 已保存: releases/edu-app-v${NEW_VERSION}.apk"

# 4. 打 git tag
echo ""
echo "▶ [4/6] 创建 git tag..."
cd "$PROJECT_DIR"
# 只提交发版自己的两个文件。不要写 `git add -A`：并行会话常常把几十个未完成的
# 内容文件留在暂存区，`add -A` 会把它们一起做成“release”提交并推到远端。
git add VERSION CHANGELOG.md
git commit -m "release: v$NEW_VERSION - $CHANGELOG" --quiet || true
git tag -a "v$NEW_VERSION" -m "$CHANGELOG" 2>/dev/null || {
  echo "   ⚠️ tag v$NEW_VERSION 已存在，跳过"
}
# 显式推当前分支与 tag；失败不再吞掉（set -e 会中止并暴露真实错误，避免本地领先远端而无人察觉）
BRANCH=$(git rev-parse --abbrev-ref HEAD)
git push --quiet origin "HEAD:$BRANCH" || { echo "❌ 推送分支 $BRANCH 失败，请手动执行: git push origin HEAD:$BRANCH"; exit 1; }
git push --quiet origin "v$NEW_VERSION" || { echo "❌ 推送 tag v$NEW_VERSION 失败，请手动执行: git push origin v$NEW_VERSION"; exit 1; }
echo "   ✓ 分支 $BRANCH 与 tag v$NEW_VERSION 已推送"

# 5. 上传 APK 到服务器
echo ""
echo "▶ [5/6] 上传 APK 到服务器..."
ssh "$SERVER" "mkdir -p $REMOTE_DIR/download"
scp -q "$APK_PROD" "$SERVER:$REMOTE_DIR/download/edu-app.apk"
echo "   ✓ APK 已上传到服务器"

# 6. 发布版本到 API
echo ""
echo "▶ [6/6] 发布版本到 API..."
BUILD_NUM=$(date +%Y%m%d%H%M)
VERSION_CODE="$BUILD_NUM"
FORCE_FLAG=$IS_FORCE

PUBLISH_RESULT=$(ssh "$SERVER" "
  TOKEN=\$(/opt/edu-platform/backend/venv/bin/python3 -c \"from jose import jwt; from datetime import datetime, timedelta; print(jwt.encode({'sub': 'afa2704e-ab4d-43c8-883d-cfba0f912ed6', 'exp': datetime.utcnow() + timedelta(hours=1)}, '\$(grep JWT_SECRET /opt/edu-platform/backend/.env | cut -d= -f2)', algorithm='HS256'))\")
  curl -s -X POST 'http://127.0.0.1:8000/api/v1/app-version/publish' \
    -H 'Content-Type: application/json' \
    -H \"Authorization: Bearer \$TOKEN\" \
    -d '{\"version_code\": $VERSION_CODE, \"version_name\": \"$NEW_VERSION\", \"changelog\": \"$CHANGELOG\", \"is_force_update\": $FORCE_FLAG}'
" 2>/dev/null)
echo "   📋 发布结果: $PUBLISH_RESULT"

echo ""
echo "=========================================="
echo "  ✅ 版本 v$NEW_VERSION 发布完成！"
echo ""
echo "  📦 APK 位置:"
echo "     本地: releases/edu-app-v${NEW_VERSION}.apk"
echo "     服务器: http://$SERVER_IP/download/edu-app.apk"
echo "  🏷️  Git tag: v$NEW_VERSION"
echo "  📋 更新日志: $CHANGELOG"
echo "  🔥 强制更新: $IS_FORCE"
echo "=========================================="
