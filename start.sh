#!/bin/bash
# ============================================
# 启动前后端服务（开发环境）
# 用法: ./start.sh
# ============================================

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACKEND_DIR="$PROJECT_DIR/backend"
FRONTEND_DIR="$PROJECT_DIR/frontend"

echo "=========================================="
echo "  启动 AI 教育平台（开发环境）"
echo "=========================================="

# ---- 启动后端 ----
echo ""
echo "🐍 启动后端服务 (http://localhost:8000)..."

# 检查是否已在运行
if curl -s http://localhost:8000/docs > /dev/null 2>&1; then
    echo "  ✅ 后端已在运行"
else
    cd "$BACKEND_DIR"
    if [ -d ".venv" ]; then
        source .venv/bin/activate
        # 监听 0.0.0.0 以便手机 App（同一局域网）访问后端
        nohup uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload > /tmp/edu-backend.log 2>&1 &
    elif [ -d "venv" ]; then
        source venv/bin/activate
        # 监听 0.0.0.0 以便手机 App（同一局域网）访问后端
        nohup uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload > /tmp/edu-backend.log 2>&1 &
    else
        # 没有 venv，直接用系统 Python
        nohup python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload > /tmp/edu-backend.log 2>&1 &
    fi
    echo "  后端 PID: $!"

    # 等待启动
    for i in $(seq 1 10); do
        sleep 1
        if curl -s http://localhost:8000/docs > /dev/null 2>&1; then
            echo "  ✅ 后端启动成功"
            break
        fi
        if [ $i -eq 10 ]; then
            echo "  ❌ 后端启动失败，查看日志: cat /tmp/edu-backend.log"
        fi
    done
fi

# ---- 启动前端 ----
echo ""
echo " 启动前端服务 (http://localhost:5173)..."

if curl -s http://localhost:5173 > /dev/null 2>&1; then
    echo "  ✅ 前端已在运行"
else
    cd "$FRONTEND_DIR"
    nohup npx vite --host 127.0.0.1 --port 5173 > /tmp/edu-frontend.log 2>&1 &
    echo "  前端 PID: $!"

    # 等待启动
    for i in $(seq 1 10); do
        sleep 1
        if curl -s http://localhost:5173 > /dev/null 2>&1; then
            echo "  ✅ 前端启动成功"
            break
        fi
        if [ $i -eq 10 ]; then
            echo "  ❌ 前端启动失败，查看日志: cat /tmp/edu-frontend.log"
        fi
    done
fi

echo ""
echo "=========================================="
echo "  前端: http://localhost:5173"
echo "  后端: http://localhost:8000"
echo "  API文档: http://localhost:8000/docs"
echo "=========================================="
echo ""
echo "停止服务: ./stop.sh"
