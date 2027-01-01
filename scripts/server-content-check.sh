#!/bin/bash
# ============================================
# 服务器内容数据自检（在服务器上运行，也可在本地库上跑）
#
# 用法:
#   cd /opt/edu-platform && bash scripts/server-content-check.sh
#   bash scripts/server-content-check.sh --db /path/to/ai_learning.db   # 指定库（默认 backend/ai_learning.db）
#   bash scripts/server-content-check.sh --fix                          # 校验失败时直接执行修复
#
# 为什么需要:
#   讲解/题库/科普等“内容生产类”数据在本地生成，代码部署不携带数据。
#   漏同步会出现“代码已修、线上仍是旧内容”（语法错句、坏题仍可抽到）。
#   部署流程把它当最后一道只读闸门：只告警不阻断，但会明确告诉你该跑哪个 --apply。
#
# 覆盖的校验:
#   1) 语法讲解校订（审计 F06/F07/F08）      fix_grammar_sections_audit_f06_f08.py --check
#   2) 题库结构与坏题隔离（审计 F09）        check_question_integrity.py --check
# ============================================

set -u

APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
DB="$APP_DIR/backend/ai_learning.db"
PY="$APP_DIR/backend/venv/bin/python"
FIX=false
FAILED=0

while [ $# -gt 0 ]; do
  case "$1" in
    --db) DB="$2"; shift 2 ;;
    --python) PY="$2"; shift 2 ;;
    --fix) FIX=true; shift ;;
    -h|--help) sed -n '2,20p' "$0"; exit 0 ;;
    *) echo "未知参数: $1"; exit 1 ;;
  esac
done

[ -f "$DB" ] || { echo "❌ 库不存在: $DB"; exit 1; }
[ -x "$PY" ] || PY="python3"
SCRIPTS="$APP_DIR/backend/scripts"

run_check() {
  local label="$1" script="$2" fixcmd="$3"
  if [ ! -f "$SCRIPTS/$script" ]; then
    echo "   · ${label}：未找到 ${script}（旧版代码？跳过）"
    return
  fi
  local out
  if out=$(cd "$APP_DIR/backend" && "$PY" "scripts/$script" --check 2>&1); then
    echo "   ✅ ${label}（$(printf '%s' "$out" | tail -1)）"
    return
  fi
  echo "   ❌ ${label}："
  printf '%s\n' "$out" | tail -8 | sed 's/^/      /'
  if $FIX; then
    echo "      → 自动修复：$fixcmd"
    (cd "$APP_DIR/backend" && eval "$PY scripts/$script $fixcmd" 2>&1 | tail -3 | sed 's/^/      /')
    if out2=$(cd "$APP_DIR/backend" && "$PY" "scripts/$script" --check 2>&1); then
      echo "   ✅ $label 修复后通过"
      return
    fi
    echo "      ⚠️ 自动修复后仍未通过，需人工核对"
  fi
  FAILED=$((FAILED+1))
}

echo "内容数据自检（库: ${DB}）"
run_check "语法讲解校订 (F06/F07/F08)" "fix_grammar_sections_audit_f06_f08.py" "--apply"
run_check "题库结构与坏题隔离 (F09)" "check_question_integrity.py" "--repair-dupes --quarantine --apply"

echo ""
if [ "$FAILED" -eq 0 ]; then
  echo "✅ 内容自检通过"
  exit 0
fi
echo "⚠️  ${FAILED} 项未通过：在 backend 目录重跑对应脚本（加 --apply / --repair-dupes --quarantine --apply）后复跑本脚本"
exit 1
