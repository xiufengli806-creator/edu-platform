#!/bin/bash
# 试题爬取定时任务 - 自动检查追踪记录，只下载新增资源
# 用法: 加入 crontab 定期执行，例如每天凌晨3点:
#   0 3 * * * /Users/01代码/code/edu/spec-edu5_1/scripts/crawl_scheduler.sh >> /Users/01代码/code/edu/spec-edu5_1/scripts/crawl.log 2>&1

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOG_FILE="$SCRIPT_DIR/crawl.log"
TRACKER_FILE="$SCRIPT_DIR/scrape_tracker.json"
CONFIG_FILE="$SCRIPT_DIR/scrape_config.json"

echo "========================================"
echo "[$(date '+%Y-%m-%d %H:%M:%S')] 开始检查爬取任务..."
echo "========================================"

# 检查必要文件
if [ ! -f "$CONFIG_FILE" ]; then
    echo "[ERROR] 配置文件不存在: $CONFIG_FILE"
    exit 1
fi

if [ ! -f "$TRACKER_FILE" ]; then
    echo "[INFO] 追踪记录不存在，将首次执行全量爬取"
fi

# 执行爬取（自动跳过已完成的）
cd "$SCRIPT_DIR"
python3 scraper.py 2>&1

echo "[$(date '+%Y-%m-%d %H:%M:%S')] 爬取任务结束"
echo ""
