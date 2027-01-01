"""移动端 e2e 公共环境。

默认指向本地开发栈（前端 5173 / 后端 8000 / 本地库），全部可用环境变量覆盖：

  E2E_BASE    前端地址，默认 http://127.0.0.1:5173
  E2E_CHROME  Chromium 可执行文件路径（Playwright 自带浏览器不一定在默认位置）
  E2E_DB      SQLite 库路径，默认仓库内 backend/ai_learning.db
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

BASE = os.environ.get("E2E_BASE", "http://127.0.0.1:5173")
CHROME = os.environ.get(
    "E2E_CHROME",
    "/Users/lixiufeng/Library/Caches/ms-playwright/chromium-1161/chrome-mac/Chromium.app/Contents/MacOS/Chromium",
)
DB = os.environ.get("E2E_DB", str(ROOT / "backend" / "ai_learning.db"))
