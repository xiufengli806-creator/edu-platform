#!/bin/bash
# ============================================
# AI 教育平台 — 推送代码到 Gitee
# 用法: ./deploy.sh
# ============================================

set -e

echo "=========================================="
echo "  推送代码到 Gitee"
echo "=========================================="
echo ""

cd "$(dirname "$0")"

# 显示当前分支和变更
echo "📋 当前分支: $(git branch --show-current)"
echo ""
echo "--- 待提交变更 ---"
git status --short
echo ""

# 提交并推送
git add -A
git commit -m "deploy: $(date '+%Y-%m-%d %H:%M')" || echo "（无新变更）"
git push origin "$(git branch --show-current)"

echo ""
echo "=========================================="
echo "  ✅ 推送完成"
echo "=========================================="
