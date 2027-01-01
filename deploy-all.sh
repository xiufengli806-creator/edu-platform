#!/bin/bash
# ============================================
# AI学习平台 · 一键部署（在开发机 Mac 上运行）
#
# 用法:
#   ./deploy-all.sh                      # 提交+推送+构建前端+上传+服务器更新+打包APK
#   ./deploy-all.sh -m "修复登录问题"      # 指定提交信息
#   ./deploy-all.sh -c "修复阅读进度报错;语法页逐级后退"  # 指定本次更新说明（写进 changelog，App 检查更新时展示）
#   ./deploy-all.sh --skip-git           # 不提交推送，只重新部署当前代码
#   ./deploy-all.sh --add-paths a b      # 额外把指定未跟踪文件纳入本次提交（默认只提交已跟踪文件的改动）
#   ./deploy-all.sh --skip-apk           # 只部署代码（提交+构建前端+上传+服务器重启），不打包 APK
#   ./deploy-all.sh --allow-regression   # 跳过"功能回退防护"（确认是有意下线线上功能时才用）
#
# 说明:
#   前端在本机构建（服务器仅 2G 内存，vite 构建会被 OOM 杀掉），
#   构建产物 dist 打包上传，服务器端只做拉代码+依赖+重启后端。
#   APK会自动打包并上传到服务器。
# ============================================

set -e
set -o pipefail

SERVER="root@60.205.216.41"
SERVER_IP="60.205.216.41"
REMOTE_DIR="/opt/edu-platform"
NGINX_ROOT="/opt/edu-platform/dist"   # nginx 站点根（应为指向 frontend/dist 的软链）
BRANCH="001-ai-learning-platform"
GITHUB_REPO="https://github.com/xiufengli806-creator/edu-platform.git"
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"

MSG="deploy: $(date '+%Y-%m-%d %H:%M')"
DEFAULT_MSG="$MSG"
CHANGELOG_NOTE=""   # 本次更新说明（-c 传入，逐行写入 CHANGELOG 并随版本发布）
BUILD_APK=true
SKIP_GIT=false
ALLOW_REGRESSION=false
ADD_PATHS=()        # 需要额外纳入提交的未跟踪路径（--add-paths 传入；默认不提交未跟踪文件）

while [ $# -gt 0 ]; do
  case "$1" in
    -m) MSG="$2"; shift 2 ;;
    -c) CHANGELOG_NOTE="$2"; shift 2 ;;
    --skip-git) SKIP_GIT=true; shift ;;
    --add-paths)
      shift
      while [ $# -gt 0 ] && [ "${1#-}" = "$1" ]; do ADD_PATHS+=("$1"); shift; done ;;
    --skip-apk) BUILD_APK=false; shift ;;
    --allow-regression) ALLOW_REGRESSION=true; shift ;;
    -h|--help) sed -n '2,18p' "$0"; exit 0 ;;
    *) echo "未知参数: $1（用 -h 查看用法）"; exit 1 ;;
  esac
done

cd "$PROJECT_DIR"
STEP=0
total=7
$BUILD_APK && total=$((total+1))
$ALLOW_REGRESSION || total=$((total+1))

step() { STEP=$((STEP+1)); echo ""; echo "▶ [$STEP/$total] $1"; }

echo "=========================================="
echo "  AI学习平台 · 一键部署 → $SERVER_IP"
echo "=========================================="

# ---------- 前置检查 ----------
ssh -o BatchMode=yes -o ConnectTimeout=10 "$SERVER" "exit" 2>/dev/null || {
  echo "❌ 无法免密登录 $SERVER"
  echo "   请先执行: ssh-copy-id $SERVER"
  exit 1
}

# 未提交的前端改动提醒：其他会话从干净 worktree（只含已提交代码）构建发布时，
# 这些改进会被旧代码覆盖（识字页进度按钮曾两次因此丢失）。部署完成后务必提交。
DIRTY_FE=$(git status --porcelain -- frontend/src 2>/dev/null)
if [ -n "$DIRTY_FE" ]; then
  echo ""
  echo "⚠️  frontend/src 有未提交改动（本次构建会包含它们，但其他会话的干净构建不会）："
  printf '%s\n' "$DIRTY_FE" | head -10 | sed 's/^/     /'
  echo "   → 部署完成后请尽快 git commit 这些改动，防止下次发布被旧代码覆盖"
fi

# ---------- 1. 提交并推送 ----------
step "提交并推送代码"
if $SKIP_GIT; then
  # 硬规则：每次部署必须先提交代码。带着未提交的前端改动 --skip-git 发布，
  # 改进只存在于本机工作区，下次任何干净构建都会把它冲掉（识字页按钮曾两次因此丢失）
  if [ -n "$(git status --porcelain -- frontend/src 2>/dev/null)" ]; then
    echo "❌ frontend/src 有未提交改动，禁止 --skip-git 部署。"
    echo "   请先 git commit（或去掉 --skip-git 让脚本自动提交）后重新部署"
    exit 1
  fi
  echo "   已跳过（--skip-git，前端无未提交改动）"
else
  # 只提交「已跟踪文件的改动」：git add -A 会把临时脚本、备份目录、dist 快照、
  # 以及同仓库其他终端的并行改动一并吞进发布提交，事后无法从提交里区分。
  # 确需纳入新文件时显式传 --add-paths <路径…>。
  if [ -n "$(git status --porcelain)" ]; then
    if [ ${#ADD_PATHS[@]} -gt 0 ]; then
      git add "${ADD_PATHS[@]}"
      echo "   已纳入指定路径: ${ADD_PATHS[*]}"
    fi
    git add -u
    UNTRACKED=$(git ls-files --others --exclude-standard | wc -l | tr -d ' ')
    if git diff --cached --quiet; then
      echo "   无已跟踪文件的改动（未跟踪文件 ${UNTRACKED} 个不自动提交）"
    else
      echo "   将提交 $(git diff --cached --name-only | wc -l | tr -d ' ') 个文件："
      git diff --cached --name-status | sed 's/^/     /' | head -20
      [ "$(git diff --cached --name-only | wc -l | tr -d ' ')" -gt 20 ] && echo "     …（已截断，完整清单：git diff --cached --name-only）"
      git commit -m "$MSG" --quiet
      echo "   已提交: $(git log -1 --format='%h %s')"
    fi
    [ "$UNTRACKED" -gt 0 ] && echo "   ℹ️  ${UNTRACKED} 个未跟踪文件未提交（确需纳入用 --add-paths）"
  else
    echo "   无新变更"
  fi
  git push "$GITHUB_REPO" "HEAD:refs/heads/$BRANCH"
fi

# 在上传前确认 GitHub 上的代码与本地一致，且生产检出可快进。
DEPLOY_COMMIT=$(git rev-parse HEAD)
REMOTE_REF=$(git ls-remote --exit-code "$GITHUB_REPO" "refs/heads/$BRANCH")
if [ "${REMOTE_REF%%$'\t'*}" != "$DEPLOY_COMMIT" ]; then
  echo "❌ GitHub 分支提交与本地 HEAD 不一致"
  exit 1
fi
ssh "$SERVER" "cd $REMOTE_DIR && git fetch '$GITHUB_REPO' 'refs/heads/$BRANCH' && test \"\$(git rev-parse FETCH_HEAD)\" = '$DEPLOY_COMMIT' && git merge-base --is-ancestor HEAD FETCH_HEAD" || {
  echo "❌ 生产检出无法从 GitHub 快进到 $DEPLOY_COMMIT"
  exit 1
}

# ---------- 2. 本机构建前端 ----------
step "本机构建前端（生产模式）"
cd "$PROJECT_DIR/frontend"
grep -q "$SERVER_IP" .env.production 2>/dev/null || {
  echo "VITE_API_BASE_URL=http://$SERVER_IP" > .env.production
  echo "   已写入 .env.production"
}
npx vite build 2>&1 | tail -3
[ -f dist/index.html ] || { echo "❌ 构建失败，dist/index.html 不存在"; exit 1; }
echo "   产物大小: $(du -sh dist | cut -f1)"

# ---------- 2.5 功能回退防护 ----------
# 上传前对比线上产物与新构建的中文文案，防止"干净 worktree 构建的旧代码"覆盖已上线功能
if ! $ALLOW_REGRESSION; then
  step "功能回退防护（线上文案对比）"
  if bash "$PROJECT_DIR/scripts/check-ui-regression.sh" "$PROJECT_DIR/frontend/dist"; then
    :
  else
    rc=$?
    if [ "$rc" -eq 1 ]; then
      echo "❌ 部署已阻断：本次构建会造成功能回退。"
      echo "   先把丢失的改进提交入库再重新部署；确认是有意下线功能时加 --allow-regression"
      exit 1
    fi
    echo "   （检查未能执行，放行本次部署）"
  fi
fi

# ---------- 3. 上传构建产物 ----------
step "上传 dist 到服务器"
tar czf /tmp/edu-dist.tgz -C dist . 2>/dev/null
echo "   压缩包: $(du -h /tmp/edu-dist.tgz | cut -f1)"
scp -q /tmp/edu-dist.tgz "$SERVER:/tmp/"
ssh "$SERVER" "D=$REMOTE_DIR/frontend/dist; rm -rf \$D && mkdir -p \$D && tar xzf /tmp/edu-dist.tgz -C \$D 2>/dev/null; echo \"   服务器 dist: \$(find \$D -type f | wc -l | tr -d ' ') 个文件, \$(du -sh \$D | cut -f1)\""
# 确保 nginx 站点根指向本次构建产物（软链自愈：若为旧实体目录则备份后改为软链）
ssh "$SERVER" "NG=$NGINX_ROOT; SRC=$REMOTE_DIR/frontend/dist; if [ \"\$(readlink -f \$NG)\" != \"\$(readlink -f \$SRC)\" ]; then ts=\$(date +%Y%m%d_%H%M%S); [ -e \$NG ] && mv \$NG \${NG}.bak_\$ts; ln -s \$SRC \$NG; echo \"   ✓ nginx 根 \$NG 已重指向 \$SRC (旧版备份 \${NG}.bak_\$ts)\"; else echo \"   ✓ nginx 根已指向构建产物\"; fi; nginx -t >/dev/null 2>&1 && systemctl reload nginx"
rm -f /tmp/edu-dist.tgz

# ---------- 4. 服务器端更新 ----------
step "服务器拉取代码并重启后端"
if ! ssh "$SERVER" "cd $REMOTE_DIR && set -o pipefail && git show '$DEPLOY_COMMIT:scripts/server-update.sh' | DEPLOY_REPO='$GITHUB_REPO' DEPLOY_BRANCH='$BRANCH' DEPLOY_COMMIT='$DEPLOY_COMMIT' SKIP_FRONTEND=1 bash" 2>&1 | sed 's/^/   /'; then
  echo ""
  echo "❌ 服务器更新失败，请查看上方输出"
  echo "   详细诊断: ssh $SERVER \"cd $REMOTE_DIR && bash scripts/server-report.sh\""
  exit 1
fi

# ---------- 5. 打包并上传 APK（生产版+本地测试版） ----------
if $BUILD_APK; then
  step "打包 APK（生产版 + 本地测试版）并上传"
  cd "$PROJECT_DIR/frontend"

  # 打包前校验：.env.app 必须指向生产服务器（防止真机调试的局域网 IP 被打进发布包）
  ENV_APP_URL=$(grep -E "^VITE_API_BASE_URL=" .env.app | cut -d= -f2- | tr -d ' ')
  if [ "$ENV_APP_URL" != "http://$SERVER_IP" ]; then
    echo "❌ 打包前校验失败: frontend/.env.app 的 VITE_API_BASE_URL=$ENV_APP_URL"
    echo "   发布包必须指向生产服务器: http://$SERVER_IP"
    echo "   （真机局域网调试后忘了改回来？修改 .env.app 后重新执行）"
    exit 1
  fi
  echo "   ✓ .env.app 地址校验通过: $ENV_APP_URL"

  # Capacitor 7 的 capacitor-android 模块要求 JDK 21（source/targetCompatibility=VERSION_21），
  # 用 JDK 17 会在 :capacitor-android:compileDebugJavaWithJavac 报「错误：无效的源发行版：21」。
  # 探测顺序：已导出的 JAVA_HOME → Android Studio 自带 JBR → Homebrew openjdk@21
  if [ -z "${JAVA_HOME:-}" ] || [ ! -x "$JAVA_HOME/bin/java" ]; then
    for cand in "/Applications/Android Studio.app/Contents/jbr/Contents/Home" \
                "/opt/homebrew/opt/openjdk@21" \
                "/opt/homebrew/opt/openjdk"; do
      [ -x "$cand/bin/java" ] && { JAVA_HOME="$cand"; break; }
    done
  fi
  export JAVA_HOME
  JAVA_VER=$("$JAVA_HOME/bin/java" -version 2>&1 | head -1)
  echo "   ✓ JAVA_HOME: $JAVA_HOME"
  echo "     $JAVA_VER"
  case "$JAVA_VER" in
    *\"21*|*\"2[3-9]*) ;;
    *) echo "   ⚠️  当前 JDK 不是 21，Capacitor 模块可能报「无效的源发行版：21」" ;;
  esac

  # ===== 版本号管理 =====
  # 从 VERSION 文件读取当前版本号
  VERSION_FILE="$PROJECT_DIR/VERSION"
  if [ ! -f "$VERSION_FILE" ]; then
    echo "0.0.0" > "$VERSION_FILE"
  fi
  CURRENT_VERSION=$(cat "$VERSION_FILE" | tr -d '[:space:]')
  # 剥离 v/V 前缀（历史上 VERSION 被写入过带 v 的值，会让 MAJOR 变成 "v0" 进而产生 vv0.1.86 双 v）
  CURRENT_VERSION="${CURRENT_VERSION#v}"
  CURRENT_VERSION="${CURRENT_VERSION#V}"
  # 解析 major.minor.patch（纯数字 semver，与 release.sh 约定一致）
  MAJOR=$(echo "$CURRENT_VERSION" | cut -d. -f1)
  MINOR=$(echo "$CURRENT_VERSION" | cut -d. -f2)
  PATCH=$(echo "$CURRENT_VERSION" | cut -d. -f3)
  # 自动递增 patch
  PATCH=$((PATCH + 1))
  NEW_VERSION="${MAJOR}.${MINOR}.${PATCH}"
  # 构建号用精确时间戳（保证唯一）
  BUILD_NUM=$(date +%Y%m%d%H%M)
  VERSION_NAME="${NEW_VERSION}"
  VERSION_CODE="$BUILD_NUM"
  echo "   📌 版本号: $CURRENT_VERSION → $NEW_VERSION (build: $BUILD_NUM)"
  # 写回 VERSION 文件
  echo "$NEW_VERSION" > "$VERSION_FILE"
  
  # ===== 自动更新 CHANGELOG.md =====
  # 若 CHANGELOG.md 无新版本条目则插入：优先用 -c 传入的真实说明，其次用 -m 提交信息，都没有才占位
  CHANGELOG_FILE="$PROJECT_DIR/CHANGELOG.md"
  if [ -f "$CHANGELOG_FILE" ]; then
    if ! grep -q "^## v*${NEW_VERSION}" "$CHANGELOG_FILE"; then
      TEMP_FILE=$(mktemp)
      echo "# 更新日志" > "$TEMP_FILE"
      echo "" >> "$TEMP_FILE"
      echo "## v${NEW_VERSION} ($(date '+%Y-%m-%d'))" >> "$TEMP_FILE"
      if [ -n "$CHANGELOG_NOTE" ]; then
        echo "### 本次更新" >> "$TEMP_FILE"
        echo "$CHANGELOG_NOTE" | while IFS= read -r note_line; do
          [ -n "$note_line" ] && echo "- $note_line" >> "$TEMP_FILE"
        done
      elif [ "$MSG" != "$DEFAULT_MSG" ]; then
        echo "### 本次更新" >> "$TEMP_FILE"
        echo "- $MSG" >> "$TEMP_FILE"
      else
        echo "### 优化改进" >> "$TEMP_FILE"
        echo "- 版本维护更新" >> "$TEMP_FILE"
      fi
      echo "" >> "$TEMP_FILE"
      echo "---" >> "$TEMP_FILE"
      # 跳过原文件的标题行，追加其余内容
      tail -n +3 "$CHANGELOG_FILE" >> "$TEMP_FILE"
      mv "$TEMP_FILE" "$CHANGELOG_FILE"
      echo "   📝 已添加 v${NEW_VERSION} 更新条目到 CHANGELOG.md"
    fi
  fi

  # 5.1 打包公网正式版 APK（手机安装用）
  echo "   📦 打包公网正式版 APK（手机安装）..."
  # 注：不要写成 `npm run … | tail -3`，管道会把退出码变成 tail 的，
  # 构建失败时下面的 [ -f ] 依旧命中上一次的旧包，整个发布就拿着过期 APK 当成功
  npm run app:apk > /tmp/apk-prod-build.log 2>&1 || { tail -20 /tmp/apk-prod-build.log; echo "❌ 公网版 APK 构建失败"; exit 1; }
  tail -3 /tmp/apk-prod-build.log
  APK_PROD="android/app/build/outputs/apk/debug/app-debug.apk"
  [ -f "$APK_PROD" ] || { echo "❌ 公网版 APK 构建失败"; exit 1; }

  # 上传前复核：解包 APK，确认实际打进去的后端地址只有公网服务器
  APK_CHECK_DIR=$(mktemp -d)
  unzip -o -q "$APK_PROD" "assets/public/assets/*.js" -d "$APK_CHECK_DIR"
  BAKED_URLS=$(grep -rEoh "https?://[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+(:[0-9]+)?" "$APK_CHECK_DIR" 2>/dev/null | sort -u | grep -v "^http://$SERVER_IP$" || true)
  rm -rf "$APK_CHECK_DIR"
  if [ -n "$BAKED_URLS" ]; then
    echo "❌ APK 内嵌地址复核失败，发现非公网地址:"
    echo "$BAKED_URLS" | sed 's/^/     /'
    echo "   请检查 frontend/.env.app 后重新打包"
    exit 1
  fi
  echo "   ✓ 公网版 APK 内嵌地址复核通过: http://$SERVER_IP"

  # 5.2 保存带版本号的 APK 到本地
  mkdir -p "$PROJECT_DIR/releases"
  cp "$APK_PROD" "$PROJECT_DIR/releases/edu-app-v${NEW_VERSION}.apk"
  cp "$APK_PROD" "$PROJECT_DIR/AI学习平台.apk"
  echo "   ✓ 带版本 APK 已保存: releases/edu-app-v${NEW_VERSION}.apk ($(du -h "$APK_PROD" | cut -f1))"

  # 上传到服务器
  ssh "$SERVER" "mkdir -p $REMOTE_DIR/download"
  scp -q "$APK_PROD" "$SERVER:$REMOTE_DIR/download/edu-app.apk"
  echo "   ✓ 公网版 APK 已上传到服务器"

  # 5.2.1 发布新版本到版本管理 API
  APK_SIZE=$(stat -f%z "$APK_PROD" 2>/dev/null || stat -c%s "$APK_PROD" 2>/dev/null || echo 0)
  echo "    发布版本: $VERSION_NAME (code: $VERSION_CODE)"
  
  # 从 CHANGELOG.md 读取当前版本的更新内容
  CHANGELOG_FILE="$PROJECT_DIR/CHANGELOG.md"
  CHANGELOG=""
  if [ -f "$CHANGELOG_FILE" ]; then
    # 提取当前版本的更新内容（## v/## vv 标题都兼容；过滤分隔线 --- 与空行）
    CHANGELOG=$(awk -v ver="$NEW_VERSION" '
      /^## v/ { if (found) exit; if (index($0, "## v" ver) || index($0, "## vv" ver) || index($0, "## " ver)) { found=1; next } }
      found && /^---/ { next }
      found && NF { print }
    ' "$CHANGELOG_FILE" | head -15)
    if [ -n "$CHANGELOG" ]; then
      echo "   📋 更新内容:"
      echo "$CHANGELOG" | head -5 | sed 's/^/      /'
    fi
  fi
  
  # 在服务器上生成 JWT token 并调用发布 API
  # changelog 序列化为 JSON 字符串：转义引号，换行保留为 \n（不再压成空格，前端才能渲染成列表）
  CHANGELOG_JSON=$(printf '%s' "$CHANGELOG" | sed 's/"/\\"/g' | awk 'NR>1{printf "\\n"} {printf "%s", $0}' | head -c 600)
  PUBLISH_RESULT=$(ssh "$SERVER" "
    TOKEN=\$(/opt/edu-platform/backend/venv/bin/python3 -c \"from jose import jwt; from datetime import datetime, timedelta; print(jwt.encode({'sub': 'afa2704e-ab4d-43c8-883d-cfba0f912ed6', 'exp': datetime.utcnow() + timedelta(hours=1)}, '\$(grep JWT_SECRET /opt/edu-platform/backend/.env | cut -d= -f2)', algorithm='HS256'))\")
    curl -s -X POST 'http://127.0.0.1:8000/api/v1/app-version/publish' \
      -H 'Content-Type: application/json' \
      -H \"Authorization: Bearer \$TOKEN\" \
      -d '{\"version_code\": $VERSION_CODE, \"version_name\": \"$VERSION_NAME\", \"changelog\": \"$CHANGELOG_JSON\", \"is_force_update\": false}'
  " 2>/dev/null)
  echo "    发布结果: $PUBLISH_RESULT"
  echo "   ✓ 版本 $VERSION_NAME 已发布"

  # 5.2.2 提交版本号变更到 git（显式 refspec，避免无上游时静默失败）
  cd "$PROJECT_DIR"
  git add VERSION CHANGELOG.md
  git commit -m "chore: bump version to v${NEW_VERSION}" --quiet 2>/dev/null || true
  git push "$GITHUB_REPO" "HEAD:refs/heads/$BRANCH" --quiet
  echo "   ✓ 版本号 v${NEW_VERSION} 已提交到 git"

  # 5.2.2b 补一次服务器代码同步：服务器是在版本号 bump 之前 pull 的，
  # 不补则服务器 VERSION/CHANGELOG 永远落后一个版本（下次发布靠它推算版本号）
  ssh -o ConnectTimeout=10 "$SERVER" "cd $REMOTE_DIR && git pull --ff-only --quiet '$GITHUB_REPO' 'refs/heads/$BRANCH' && echo \"   服务器 VERSION: \$(cat VERSION)\"" || echo "   ⚠️ 服务器 VERSION 同步失败（不影响本次发布，下次发布前手动 git pull）"
  
  # 5.3 打包模拟器测试版 APK（本地调试用）
  echo "   📦 打包模拟器测试版 APK（本地调试）..."
  cd "$PROJECT_DIR/frontend"
  npm run app:apk:local > /tmp/apk-local-build.log 2>&1 || { tail -20 /tmp/apk-local-build.log; echo "❌ 模拟器版 APK 构建失败"; exit 1; }
  tail -3 /tmp/apk-local-build.log
  APK_LOCAL="android/app/build/outputs/apk/debug/app-debug.apk"
  [ -f "$APK_LOCAL" ] || { echo "❌ 模拟器版 APK 构建失败"; exit 1; }
  cp "$APK_LOCAL" "$PROJECT_DIR/AI学习平台-模拟器.apk"
  echo "   ✓ 模拟器版 APK 已保存: $(du -h "$APK_LOCAL" | cut -f1)"
fi

# ---------- 6. 外网验证 ----------
step "外网访问验证"
printf "   网页首页        "
curl -s -o /dev/null -w "%{http_code}\n" --connect-timeout 10 "http://$SERVER_IP/"
printf "   登录接口        "
curl -s -o /dev/null -w "%{http_code}\n" --connect-timeout 10 -X POST "http://$SERVER_IP/api/v1/auth/login" -d "username=student1&password=student123"
printf "   APK 下载        "
curl -s -o /dev/null -w "%{http_code}\n" --connect-timeout 10 -r 0-100 "http://$SERVER_IP/download/edu-app.apk"

# ---------- 7. 内容数据对比 ----------
# 讲解/题库/知识点等内容数据常在本地生成，代码部署不携带数据；
# 漏同步会导致线上功能"看起来不可用"（如讲解列表为空），此处只告警不阻断
step "本地↔服务器内容数据对比"
bash "$PROJECT_DIR/scripts/check-data-sync.sh" || true

step "服务器内容数据自检"
# 内容数据不随代码发布，漏同步会造成“代码已修、线上仍错”（语法错句、坏题仍可抽）。
# 只读校验，失败仅告警不阻断；需要修时到服务器执行同一脚本加 --fix。
ssh "$SERVER" "cd $REMOTE_DIR && bash scripts/server-content-check.sh" \
  || echo "   ⚠️ 内容自检未通过：ssh $SERVER \"cd $REMOTE_DIR && bash scripts/server-content-check.sh --fix\"（不阻断本次部署）"

echo ""
echo "=========================================="
echo "  ✅ 部署完成"
echo ""
echo "  网页版: http://$SERVER_IP"
echo "  手机安装版（公网）: http://$SERVER_IP/download/edu-app.apk"
echo "  模拟器测试版（本地）: 项目根目录/AI学习平台-模拟器.apk"
echo "  测试账号: student1 / student123"
echo ""
echo "  出问题时排查: ssh $SERVER \"cd $REMOTE_DIR && bash scripts/server-report.sh\""
echo "=========================================="
