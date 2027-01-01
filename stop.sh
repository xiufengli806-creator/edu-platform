#!/bin/bash
# ============================================
# 停止前后端服务
# 用法: ./stop.sh
# ============================================

echo "=========================================="
echo "  停止 AI 教育平台服务"
echo "=========================================="

# 停止后端
echo ""
echo " 停止后端服务..."
BACKEND_PIDS=$(lsof -i :8000 -P -n 2>/dev/null | grep LISTEN | awk '{print $2}')
if [ -n "$BACKEND_PIDS" ]; then
    kill $BACKEND_PIDS 2>/dev/null
    echo "  已停止后端 (PID: $BACKEND_PIDS)"
else
    echo "  后端未运行"
fi

# 停止前端
echo ""
echo " 停止前端服务..."
FRONTEND_PIDS=$(lsof -i :5173 -P -n 2>/dev/null | grep LISTEN | awk '{print $2}')
if [ -n "$FRONTEND_PIDS" ]; then
    kill $FRONTEND_PIDS 2>/dev/null
    echo "  已停止前端 (PID: $FRONTEND_PIDS)"
else
    echo "  前端未运行"
fi

# 也杀掉可能的 node/vite 进程
pkill -f "vite" 2>/dev/null
pkill -f "node.*5173" 2>/dev/null

echo ""
echo "=========================================="
echo "  服务已停止"
echo "  启动服务: ./start.sh"
echo "=========================================="
