#!/bin/bash
# ============================================
# 服务器状态诊断采集脚本（在公网服务器上运行）
#
# 用法:
#   cd /opt/edu-platform && git pull && bash scripts/server-report.sh
#
# 作用: 采集部署状态信息，输出一份诊断报告，便于远程排查问题。
# 说明: 报告自动脱敏，不会输出 .env 中的密钥值（只输出键名与是否已配置）。
# ============================================

APP_DIR="${APP_DIR:-/opt/edu-platform}"
BACKEND_SVC="${BACKEND_SVC:-edu-backend}"
REPORT="/tmp/edu-server-report.txt"

exec > >(tee "$REPORT") 2>&1

line() { echo ""; echo "======== $1 ========"; }

echo "AI学习平台 · 服务器诊断报告"
echo "生成时间: $(date '+%Y-%m-%d %H:%M:%S %Z')"
echo "主机名:   $(hostname)"

line "1. 系统信息"
cat /etc/os-release 2>/dev/null | grep -E "^(NAME|VERSION)=" || uname -a
echo "内核:   $(uname -r)"
echo "架构:   $(uname -m)"
echo "运行时长: $(uptime | sed 's/.*up //;s/,.*load/ | load/')"

line "2. 资源占用"
echo "--- 内存 ---"
free -h 2>/dev/null || vm_stat
echo "--- 磁盘 ---"
df -h / 2>/dev/null

line "3. 运行时版本"
for c in python3.11 python3 node npm nginx git; do
  printf "%-12s " "$c"
  command -v "$c" >/dev/null 2>&1 && { $c --version 2>&1 | head -1; } || echo "未安装"
done

line "4. 代码版本"
if [ -d "$APP_DIR/.git" ]; then
  cd "$APP_DIR" || exit 1
  echo "目录:     $APP_DIR"
  echo "分支:     $(git branch --show-current 2>/dev/null)"
  echo "当前提交: $(git log -1 --format='%h %ad %s' --date=short 2>/dev/null)"
  echo "远程:     $(git remote get-url origin 2>/dev/null | sed -E 's#//[^@]*@#//***@#')"
  echo "--- 本地未提交改动 ---"
  git status --short 2>/dev/null | head -20
  echo "--- 是否落后远程 ---"
  git fetch --dry-run 2>&1 | head -5
else
  echo "⚠️ $APP_DIR 不是 git 仓库（可能是 scp 上传的代码）"
fi

line "5. 后端服务状态"
if systemctl list-unit-files 2>/dev/null | grep -q "^${BACKEND_SVC}"; then
  systemctl status "$BACKEND_SVC" --no-pager -l 2>&1 | head -15
else
  echo "⚠️ 未找到 systemd 服务 ${BACKEND_SVC}"
  echo "--- 是否有裸跑的 uvicorn 进程 ---"
  ps aux | grep -E "uvicorn|gunicorn" | grep -v grep | head -5 || echo "无"
fi

line "6. Nginx 状态"
systemctl status nginx --no-pager 2>&1 | head -8
echo "--- 配置语法检查 ---"
nginx -t 2>&1 | head -5
echo "--- 站点配置（关键行）---"
grep -hE "listen|server_name|root|proxy_pass|location" /etc/nginx/conf.d/*.conf 2>/dev/null | head -20 || echo "无 conf.d 配置"

line "7. 端口监听"
ss -tlnp 2>/dev/null | grep -E ":(80|443|8000|5173)\b" || netstat -tlnp 2>/dev/null | grep -E ":(80|443|8000)"
echo "（期望: nginx 监听 0.0.0.0:80，uvicorn 监听 127.0.0.1:8000）"

line "8. 防火墙"
if command -v firewall-cmd >/dev/null 2>&1; then
  echo "firewalld 状态: $(systemctl is-active firewalld 2>/dev/null)"
  echo "已开放端口:     $(firewall-cmd --list-ports 2>/dev/null)"
  echo "已开放服务:     $(firewall-cmd --list-services 2>/dev/null)"
elif command -v ufw >/dev/null 2>&1; then
  ufw status 2>/dev/null | head -10
else
  echo "未检测到 firewalld/ufw"
fi
echo "⚠️ 注意: 阿里云【安全组】需在控制台单独放行，本脚本无法检测"

line "9. 环境变量配置（脱敏）"
ENV_FILE="$APP_DIR/backend/.env"
if [ -f "$ENV_FILE" ]; then
  echo "文件存在: $ENV_FILE"
  while IFS='=' read -r k v; do
    case "$k" in ''|\#*) continue ;; esac
    # 非敏感键直接显示值，敏感键只显示是否已配置
    case "$k" in
      *KEY*|*SECRET*|*TOKEN*|*PASSWORD*)
        [ -n "$v" ] && echo "$k = [已配置, 长度${#v}]" || echo "$k = [空!]" ;;
      *)
        echo "$k = $v" ;;
    esac
  done < "$ENV_FILE"
else
  echo "⚠️ 未找到 $ENV_FILE —— 后端无法启动，需手工创建（参考 backend/.env.example）"
fi

line "10. 前端构建产物"
DIST="$APP_DIR/frontend/dist"
if [ -d "$DIST" ]; then
  echo "目录:     $DIST"
  echo "文件数:   $(find "$DIST" -type f | wc -l | tr -d ' ')"
  echo "总大小:   $(du -sh "$DIST" 2>/dev/null | cut -f1)"
  echo "构建时间: $(date -r "$DIST/index.html" '+%Y-%m-%d %H:%M' 2>/dev/null)"
else
  echo "⚠️ 未找到 $DIST —— 需执行 npm run build"
fi

line "11. 数据库"
DB="$APP_DIR/backend/ai_learning.db"
if [ -f "$DB" ]; then
  echo "文件:   $DB"
  echo "大小:   $(du -h "$DB" | cut -f1)"
  echo "修改时间: $(date -r "$DB" '+%Y-%m-%d %H:%M')"
  command -v sqlite3 >/dev/null 2>&1 && \
    echo "用户数: $(sqlite3 "$DB" 'SELECT COUNT(*) FROM users;' 2>/dev/null)" && \
    echo "账号列表: $(sqlite3 "$DB" 'SELECT username||"("||role||")" FROM users;' 2>/dev/null | tr '\n' ' ')"
else
  echo "⚠️ 未找到数据库 $DB —— 需执行 python init_db.py"
fi

line "12. 本机自测（服务器内部访问）"
for u in "http://127.0.0.1:8000/docs" "http://127.0.0.1/" "http://127.0.0.1/api/v1/auth/login"; do
  printf "%-45s -> " "$u"
  curl -s -o /dev/null -w "%{http_code}\n" --connect-timeout 5 "$u" 2>/dev/null || echo "失败"
done
echo "--- 登录接口实测 ---"
curl -s -X POST "http://127.0.0.1/api/v1/auth/login" \
  -d "username=student1&password=student123" \
  --connect-timeout 8 -w "\nHTTP状态: %{http_code}\n" 2>/dev/null | \
  sed -E 's/"access_token":"[^"]*"/"access_token":"***已脱敏***"/' | tail -c 400

line "13. 最近错误日志"
echo "--- 后端日志（最后20行）---"
journalctl -u "$BACKEND_SVC" -n 20 --no-pager 2>/dev/null | tail -20 || echo "无 journalctl 记录"
echo "--- Nginx 错误日志（最后10行）---"
tail -10 /var/log/nginx/error.log 2>/dev/null || echo "无"

line "报告结束"
echo "报告已保存到: $REPORT"
echo "把上面全部内容复制发给 AI 即可远程排查。"
