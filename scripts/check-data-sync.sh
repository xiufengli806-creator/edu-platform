#!/bin/bash
# ============================================
# 本地 ↔ 服务器 内容数据对比（在开发机 Mac 上运行）
#
# 用法:
#   bash scripts/check-data-sync.sh            # 输出行数对比表，缺数只告警
#   bash scripts/check-data-sync.sh --strict   # 服务器缺数时以非零码退出
#   bash scripts/check-data-sync.sh --deep     # 追加「内容指纹 + 字段覆盖率」比对
#
# 为什么需要 --deep:
#   只比行数有三类盲区—— 1) 同内容不同 UUID 的 ID 分叉（两端行数一样）
#   2) 线上比本地多时判据是 ✓（实际是本地落后）
#   3) 行数一致但 content_items 里音标/短语/例句覆盖率一边倒，整库覆盖会把线上打回旧版
#
# 词书系列（vocab_series_* / vocab_entries）为何单独一段专项:
#   catalog 的 id 在两库各自生成，primary / powerup / scene 已分叉
#   （本地 primary 3e0ee074… / 线上 43d43f91…）。只比 catalog 总行数会判 ✓，
#   但按 id 关联查不出分册、增量同步时 series_id 会指向不存在的行
#   （SQLite 默认不校验外键，插入“成功”但分册/词表一片空白）——改按 series.key 聚合。
#
# 背景:
#   讲解/题库/知识点等"内容生产类"数据常在本地生成（AI 批量脚本、种子脚本），
#   代码部署不会带数据，漏同步会导致线上功能"看起来不可用"（如讲解列表为空）。
#   本脚本只对比内容生产类表；用户行为类表（提交/词卡记录等）以服务器为准，不对比。
# ============================================

set -e

SERVER="${SERVER:-root@60.205.216.41}"
LOCAL_DB="$(cd "$(dirname "$0")/.." && pwd)/backend/ai_learning.db"
REMOTE_DB="/opt/edu-platform/backend/ai_learning.db"

# 内容生产类表清单（本地生成后需同步上服务器，服务器行数不应少于本地）
# 注意：关联表（如 question_knowledge_points）的行数差异会受 id 分叉干扰——
#   两库 questions 的 id 是分别生成的（本地 0010458e… / 线上 003673db…），
#   同一道题在两边 UUID 不同，关联行数自然对不上。此类表的真实差异以 --deep
#   的内容指纹为准（指纹只用题型+题干+答案，刻意剔除 id）。
TABLES=(
  textbooks
  chapters
  chapter_knowledge_points
  knowledge_points
  kp_prerequisites
  knowledge_explanations
  questions
  question_knowledge_points
  question_tags
  exam_points
  grade_characters
  textbook_standard_characters
  prompt_templates
  vocab_books
  vocab_series_catalog
  vocab_series_chapters
  vocab_entries
  grammar_topics
)

STRICT=false
DEEP=false
for arg in "$@"; do
  case "$arg" in
    --strict) STRICT=true ;;
    --deep) DEEP=true ;;
  esac
done

[ -f "$LOCAL_DB" ] || { echo "❌ 本地库不存在: $LOCAL_DB"; exit 1; }

# 一次连接批量取行数，避免逐表 ssh
build_sql() {
  local sql=""
  for t in "${TABLES[@]}"; do
    sql+="SELECT '$t', COUNT(*) FROM $t;"
  done
  echo "$sql"
}

SQL=$(build_sql)
LOCAL_COUNTS=$(sqlite3 "$LOCAL_DB" "$SQL" 2>/dev/null)
REMOTE_COUNTS=$(ssh -o ConnectTimeout=10 "$SERVER" "sqlite3 $REMOTE_DB \"$SQL\"" 2>/dev/null) || {
  echo "❌ 无法连接服务器或远程库不可读"; exit 1;
}

echo "本地 ↔ 服务器 内容数据对比（$(basename "$LOCAL_DB")）"
printf "   %-32s %10s %10s   %s\n" "表" "本地" "服务器" "状态"

WARN=0
for t in "${TABLES[@]}"; do
  L=$(echo "$LOCAL_COUNTS" | awk -F'|' -v t="$t" '$1==t {print $2}')
  R=$(echo "$REMOTE_COUNTS" | awk -F'|' -v t="$t" '$1==t {print $2}')
  L=${L:-?}; R=${R:-?}
  if [ "$L" = "?" ] || [ "$R" = "?" ]; then
    printf "   %-32s %10s %10s   ⚠️ 表缺失\n" "$t" "$L" "$R"
    WARN=$((WARN+1))
  elif [ "$R" -lt "$L" ]; then
    printf "   %-32s %10s %10s   ⚠️ 服务器少 $((L-R)) 条\n" "$t" "$L" "$R"
    WARN=$((WARN+1))
  else
    printf "   %-32s %10s %10s   ✓\n" "$t" "$L" "$R"
  fi
done

echo ""
if [ "$WARN" -gt 0 ]; then
  echo "⚠️  有 $WARN 张表服务器数据少于本地——若为内容类数据（讲解/题目/知识点），"
  echo "   需手动同步（参考: 导出 INSERT OR REPLACE 语句上传执行，或在服务器重跑生成/种子脚本）"
  $STRICT && exit 1
else
  echo "✅ 行数层面未发现服务器缺数（注：行数一致不代表内容一致，可用 --deep 深比）"
fi

# ---------- 词书系列专项：按 series.key 聚合 ----------
# catalog 的 id 在两库各自生成（primary / powerup / scene 已分叉），只比 catalog 总行数
# 会判 ✓，但按 id 关联查不出分册、增量同步时 series_id 会指向不存在的行。
# 这里改按 key 比 分册数 / 词数 / 已发布数，并单独列出 id 分叉的系列。
SERIES_SQL="SELECT s.key, COUNT(DISTINCT c.id), COUNT(e.id), COALESCE(SUM(CASE WHEN e.status='published' THEN 1 ELSE 0 END), 0) FROM vocab_series_catalog s LEFT JOIN vocab_series_chapters c ON c.series_id = s.id LEFT JOIN vocab_entries e ON e.chapter_id = c.id GROUP BY s.key ORDER BY s.key"
LOCAL_SERIES=$(sqlite3 "$LOCAL_DB" "$SERIES_SQL" 2>/dev/null || true)
REMOTE_SERIES=$(ssh -o ConnectTimeout=10 "$SERVER" "sqlite3 $REMOTE_DB" <<< "$SERIES_SQL" 2>/dev/null || true)

if [ -n "$LOCAL_SERIES" ] || [ -n "$REMOTE_SERIES" ]; then
  echo ""
  echo "词书系列专项（按 key 聚合，规避两库 catalog id 分叉）"
  printf "   %-10s %-16s %-16s %-18s %s\n" "key" "分册 本地/线上" "词数 本地/线上" "已发布 本地/线上" "状态"
  SWARN=0
  while IFS='|' read -r k lch le lp; do
    [ -z "$k" ] && continue
    rl=$(printf '%s\n' "$REMOTE_SERIES" | awk -F'|' -v k="$k" '$1==k {print $2"|"$3"|"$4}')
    if [ -z "$rl" ]; then
      printf "   %-10s %-16s %-16s %-18s ⚠️ 线上无此系列\n" "$k" "$lch/-" "$le/-" "$lp/-"
      SWARN=$((SWARN+1)); continue
    fi
    rch=${rl%%|*}; rt=${rl#*|}; re=${rt%%|*}; rp=${rt##*|}
    if [ "$rch" = "$lch" ] && [ "$re" = "$le" ] && [ "$rp" = "$lp" ]; then
      M="✓"
    else
      M="⚠️ 不一致"; SWARN=$((SWARN+1))
    fi
    printf "   %-10s %-16s %-16s %-18s %s\n" "$k" "$lch/$rch" "$le/$re" "$lp/$rp" "$M"
  done <<< "$LOCAL_SERIES"

  # catalog id 一致性：分叉的系列做增量同步时必须把 series_id 换成线上 id
  ID_SQL="SELECT key, substr(id,1,8) FROM vocab_series_catalog ORDER BY key"
  LOCAL_IDS=$(sqlite3 "$LOCAL_DB" "$ID_SQL" 2>/dev/null || true)
  REMOTE_IDS=$(ssh -o ConnectTimeout=10 "$SERVER" "sqlite3 $REMOTE_DB" <<< "$ID_SQL" 2>/dev/null || true)
  SAME=0; DIFF=""
  while IFS='|' read -r k lid; do
    [ -z "$k" ] && continue
    rid=$(printf '%s\n' "$REMOTE_IDS" | awk -F'|' -v k="$k" '$1==k {print $2}')
    if [ "$lid" = "$rid" ]; then SAME=$((SAME+1)); else DIFF="$DIFF $k($lid/$rid)"; fi
  done <<< "$LOCAL_IDS"
  echo ""
  echo "   catalog id：${SAME} 个系列两库相同${DIFF:+；分叉——$DIFF}"
  if [ -n "$DIFF" ]; then
    echo "   ⚠️  id 分叉的系列做增量同步时必须把 series_id 换成线上 id，"
    echo "      否则外键悬空（SQLite 默认不校验，插入会“成功”但分册/词表一片空白）。"
  fi

  if [ "$SWARN" -gt 0 ]; then
    echo "   ⚠️  $SWARN 个系列本地/线上不一致"
    $STRICT && exit 1
  else
    echo "   ✅ 分册数 / 词数 / 已发布数 全部一致"
  fi
fi

# ---------- 深度比对：内容指纹 + 字段覆盖率 ----------
if $DEEP; then
  echo ""
  echo "=========================================="
  echo "  深度比对（内容指纹 / 字段覆盖率）"
  echo "=========================================="
  SNAP="/tmp/edu_remote_snapshot.db"
  # 用 sqlite3 .backup 生成一致性快照（直接 cp 正在写入的库可能拿到撕裂页）
  ssh -o ConnectTimeout=10 "$SERVER" "rm -f /tmp/edu_snap.db*; sqlite3 $REMOTE_DB \".backup /tmp/edu_snap.db\" && gzip -f /tmp/edu_snap.db" \
    || { echo "❌ 服务器生成快照失败"; exit 1; }
  scp -q "$SERVER:/tmp/edu_snap.db.gz" /tmp/edu_snap.db.gz || { echo "❌ 快照下载失败"; exit 1; }
  ssh "$SERVER" "rm -f /tmp/edu_snap.db.gz" 2>/dev/null || true
  gunzip -c /tmp/edu_snap.db.gz > "$SNAP" && rm -f /tmp/edu_snap.db.gz
  echo "   快照: $(du -h "$SNAP" | cut -f1)"
  echo ""
  DEEP_ARGS=(--local "$LOCAL_DB" --remote "$SNAP")
  if $STRICT; then DEEP_ARGS+=(--strict); fi
  set +e
  python3 "$(dirname "$0")/data_fingerprint.py" "${DEEP_ARGS[@]}"
  RC=$?
  set -e
  rm -f "$SNAP"
  echo ""
  [ $RC -eq 0 ] && echo "✅ 深度比对通过" || echo "⚠️  深度比对发现差异（退出码 ${RC}）"
  exit $RC
fi

exit 0
