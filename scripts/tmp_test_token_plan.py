# -*- coding: utf-8 -*-
"""临时脚本：测试 Token Plan 密钥 + qwen3.7-flash 是否可用"""
import os, asyncio, httpx

BACKEND_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend")
ENV_PATH = os.path.join(BACKEND_DIR, ".env")

def load_env():
    env = {}
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH) as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
    return env

ENV = load_env()
API_KEY = ENV.get("AI_API_KEY", "")
API_URL = ENV.get("AI_API_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
TEST_MODEL = "qwen3.7-flash"

async def main():
    print(f"API_KEY: {API_KEY[:20]}...")
    print(f"API_URL: {API_URL}")
    print(f"模型: {TEST_MODEL}")

    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(
            f"{API_URL}/chat/completions",
            headers={"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"},
            json={
                "model": TEST_MODEL,
                "messages": [{"role": "user", "content": "请用一句话介绍你自己。"}],
                "temperature": 0.1, "max_tokens": 200,
            },
        )
    print(f"\nHTTP {resp.status_code}")
    if resp.status_code == 200:
        content = resp.json()["choices"][0]["message"]["content"]
        print(f"✅ 调用成功，回复: {content[:200]}")
    else:
        try:
            err = resp.json().get("error", {}).get("message", "")
        except:
            err = resp.text[:300]
        print(f"❌ 调用失败: {err[:300]}")

asyncio.run(main())
