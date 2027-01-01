#!/bin/bash
# ============================================
# 移动端 e2e 回归一键入口（在开发机 Mac 上运行）
#
# 用法:
#   bash scripts/run-e2e.sh                 # 跑全部套件
#   bash scripts/run-e2e.sh 1_judge 3_robust  # 按关键字挑套件（可写多个）
#   E2E_BASE=http://60.205.216.41 bash scripts/run-e2e.sh 3_robust   # 打线上环境（只读断言，勿跑会写库的套件）
#
# 前置:
#   1) 前端 5173 + 后端 8000 已启动（start.sh），或显式指定 E2E_BASE
#   2) 有 playwright 的 Python：默认用 Redbook venv，可用 E2E_PYTHON 覆盖
#   3) Chromium 路径默认取 macOS Playwright 缓存，可用 E2E_CHROME 覆盖
#
# 套件与审计项对应:
#   1_judge    F01 百分数精度 / F02 分数判等与 / 键 / F03 随手练服务端判分
#   2_content  F04 掌握度归属 / F05 今日打卡 / F10 F11 宽度 / F12 触摸目标 / F13 快速定位
#   3_robust   白屏 / 断网恢复 / 软键盘 / 系统返回 / 底部安全区（审计第 5 项）
#   f13_check / f13_pinyin_check / f14_check / f16_check  单项复核
# ============================================

set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
E2E_DIR="$ROOT/tests/e2e"
PYTHON="${E2E_PYTHON:-$ROOT/Redbook-Search-Comment-MCP2.0-main/venv/bin/python}"

SUITES=(
  mw_regress_1_judge.py
  mw_regress_2_content.py
  mw_regress_3_robust.py
  f13_check.py
  f13_pinyin_check.py
  f14_check.py
  f16_check.py
)

[ -x "$PYTHON" ] || { echo "❌ 找不到带 playwright 的 Python: $PYTHON"; echo "   可用 E2E_PYTHON=/path/to/python 指定"; exit 1; }
[ -d "$E2E_DIR" ] || { echo "❌ 缺少 $E2E_DIR"; exit 1; }

if [ $# -gt 0 ]; then
  picked=()
  for kw in "$@"; do
    for s in "${SUITES[@]}"; do
      case "$s" in *"$kw"*) picked+=("$s") ;; esac
    done
  done
  [ ${#picked[@]} -gt 0 ] || { echo "❌ 没有匹配的套件: $*"; printf '   可选: %s\n' "${SUITES[@]}"; exit 1; }
  SUITES=("${picked[@]}")
fi

echo "=========================================="
echo "  移动端 e2e 回归 · ${#SUITES[@]} 个套件"
echo "  BASE=${E2E_BASE:-http://127.0.0.1:5173}"
echo "=========================================="

FAILED=()
cd "$E2E_DIR" || exit 1
for s in "${SUITES[@]}"; do
  echo ""
  echo "▶ $s"
  # 先落盘再 tail：直接接管道会把 tail 的退出码当成套件结果
  LOG="/tmp/e2e-${s%.py}.log"
  if "$PYTHON" "$s" > "$LOG" 2>&1; then
    tail -12 "$LOG"
    echo "   ✅ $s 通过"
  else
    tail -40 "$LOG"
    echo "   ❌ ${s} 失败（完整日志 ${LOG}）"
    FAILED+=("$s")
  fi
done

echo ""
echo "=========================================="
if [ ${#FAILED[@]} -eq 0 ]; then
  echo "  ✅ 全部 ${#SUITES[@]} 个套件通过"
else
  echo "  ❌ 失败 ${#FAILED[@]}/${#SUITES[@]}: ${FAILED[*]}"
fi
echo "=========================================="
[ ${#FAILED[@]} -eq 0 ] || exit 1
