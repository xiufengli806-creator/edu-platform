#!/bin/bash
# ============================================
# 一键打包两个 APK 变体
#
# 用法:
#   ./build-apks.sh              # 打包两个 APK
#   ./build-apks.sh remote       # 只打包远程版（手机用）
#   ./build-apks.sh local        # 只打包本地版（模拟器用）
#
# 输出:
#   AI学习平台-远程.apk    → 连接 60.205.216.41（手机安装）
#   AI学习平台-本地.apk    → 连接 10.11.28.198:8000（模拟器安装）
# ============================================

set -eo pipefail
cd "$(dirname "$0")/frontend"

# AGP 8.13 / capacitor-android 要 JDK 21+；没装 Android Studio 时自动找 homebrew 的 openjdk@21
if [ ! -x "${JAVA_HOME:-}/bin/java" ]; then
  for cand in \
    "/Applications/Android Studio.app/Contents/jbr/Contents/Home" \
    /opt/homebrew/opt/openjdk@21 \
    /opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home \
    /usr/local/opt/openjdk@21 \
    /usr/local/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home; do
    [ -x "$cand/bin/java" ] && { export JAVA_HOME="$cand"; break; }
  done
fi
[ -x "${JAVA_HOME:-}/bin/java" ] || { echo "❌ 找不到 JDK，请先 export JAVA_HOME 指向 JDK 21+"; exit 1; }
PROJECT_DIR="$(cd .. && pwd)"
BUILD_TYPE="${1:-all}"  # all / remote / local

echo "=========================================="
echo "  打包 APK（模式: $BUILD_TYPE）"
echo "=========================================="

build_remote() {
  echo ""
  echo "▶ 打包远程版（手机用）→ 60.205.216.41"
  # 注：写成 `npm run … | tail -3` 会把退出码变成 tail 的，构建失败也会被当成成功并拷走旧包
  local log; log=$(mktemp)
  if npm run app:apk > "$log" 2>&1; then tail -3 "$log"; else tail -20 "$log"; rm -f "$log"; echo "❌ 远程版 APK 构建失败"; exit 1; fi
  rm -f "$log"
  local apk=android/app/build/outputs/apk/debug/app-debug.apk
  [ -f "$apk" ] || { echo "❌ 未产出 $apk"; exit 1; }
  cp "$apk" "$PROJECT_DIR/AI学习平台-远程.apk"
  echo "  ✅ $(ls -lh "$PROJECT_DIR/AI学习平台-远程.apk" | awk '{print $5}')"
}

build_local() {
  echo ""
  echo "▶ 打包本地版（模拟器用）→ $(grep VITE_API_BASE_URL .env.applocal | cut -d= -f2)"
  local log; log=$(mktemp)
  if npm run app:apk:local > "$log" 2>&1; then tail -3 "$log"; else tail -20 "$log"; rm -f "$log"; echo "❌ 本地版 APK 构建失败"; exit 1; fi
  rm -f "$log"
  local apk=android/app/build/outputs/apk/debug/app-debug.apk
  [ -f "$apk" ] || { echo "❌ 未产出 $apk"; exit 1; }
  cp "$apk" "$PROJECT_DIR/AI学习平台-本地.apk"
  echo "  ✅ $(ls -lh "$PROJECT_DIR/AI学习平台-本地.apk" | awk '{print $5}')"
}

case "$BUILD_TYPE" in
  remote)  build_remote ;;
  local)   build_local ;;
  all|*)   build_remote && build_local ;;
esac

echo ""
echo "=========================================="
echo "  打包完成"
echo ""
[ -f "$PROJECT_DIR/AI学习平台-远程.apk" ] && echo "  📱 远程版: AI学习平台-远程.apk → 60.205.216.41"
[ -f "$PROJECT_DIR/AI学习平台-本地.apk" ] && echo "  💻 本地版: AI学习平台-本地.apk → $(grep VITE_API_BASE_URL .env.applocal | cut -d= -f2)"
echo ""
echo "  命令速查:"
echo "    ./build-apks.sh          # 两个都打"
echo "    ./build-apks.sh remote   # 只打远程版"
echo "    ./build-apks.sh local    # 只打本地版"
echo "=========================================="
