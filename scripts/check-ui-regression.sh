#!/bin/bash
# ============================================
# 部署回退防护：对比「线上正在运行的前端」与「本次构建产物」的中文 UI 文案。
#
# 背景：并行会话常用 /tmp 下的干净 worktree（只含已提交代码）构建发布，
# 会把"已部署但未提交"的改进冲掉（识字页进度按钮曾两次因此丢失）。
# 本检查在新产物上传前运行：线上有、新包没有的文案视为功能回退，阻断部署。
#
# 用法: scripts/check-ui-regression.sh [新构建dist目录]
#   退出码: 0=通过 / 1=发现回退 / 2=无法检查（网络等，调用方自行决定是否放行）
# ============================================
set -u
SERVER="${EDU_SERVER:-root@60.205.216.41}"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
NEW_DIST="${1:-$(cd "$SCRIPT_DIR/../frontend/dist" 2>/dev/null && pwd)}"

if [ -z "$NEW_DIST" ] || [ ! -d "$NEW_DIST/assets" ]; then
  echo "   ⚠️ 回退防护：新构建产物不存在（$NEW_DIST），跳过检查"
  exit 2
fi

WORK=$(mktemp -d /tmp/edu-regression.XXXXXX)
trap 'rm -rf "$WORK"' EXIT

# 拉取线上正在运行的 index.html + assets（失败不阻断部署，仅提示）
if ! ssh -o BatchMode=yes -o ConnectTimeout=10 "$SERVER" \
     "tar czf - -C /opt/edu-platform/dist index.html assets 2>/dev/null" > "$WORK/live.tgz" 2>/dev/null; then
  echo "   ⚠️ 回退防护：无法获取线上产物，跳过检查"
  exit 2
fi
mkdir -p "$WORK/live"
tar xzf "$WORK/live.tgz" -C "$WORK/live" 2>/dev/null

# 沿 index.html 入口的 import 图提取「当前生效」的中文文案指纹，
# 避免 assets 里残留的历史构建 chunk 干扰判断
PY=$(command -v python3 || true)
if [ -z "$PY" ]; then
  echo "   ⚠️ 回退防护：本机无 python3，跳过检查"
  exit 2
fi
"$PY" "$SCRIPT_DIR/ui_strings.py" "$WORK/live" > "$WORK/old.txt" || {
  echo "   ⚠️ 回退防护：线上产物解析失败，跳过检查"; exit 2; }
"$PY" "$SCRIPT_DIR/ui_strings.py" "$NEW_DIST" > "$WORK/new.txt" || {
  echo "   ⚠️ 回退防护：新产物解析失败，跳过检查"; exit 2; }

if [ ! -s "$WORK/old.txt" ]; then
  echo "   ⚠️ 回退防护：线上产物未提取到文案，跳过检查"
  exit 2
fi

LOST=$(LC_ALL=C comm -23 "$WORK/old.txt" "$WORK/new.txt")
if [ -n "$LOST" ]; then
  N=$(printf '%s\n' "$LOST" | wc -l | tr -d ' ')
  echo "   ⚠️ 回退防护：新构建比线上少 $N 条中文文案，疑似旧代码覆盖了新功能！"
  printf '%s\n' "$LOST" | head -15 | sed 's/^/     丢失: /' || true
  echo "   常见原因：从干净 worktree/已提交代码构建，丢掉了未提交的改进。"
  echo "   处理：先把改进提交入库再构建；确认是有意下线功能时用 --allow-regression 放行。"
  exit 1
fi
echo "   ✓ 回退防护：线上文案在新构建中全部保留"
exit 0