"""
批量构建知识图谱前置关系
对指定学科的各档位逐一调用 AI 生成前置关系建议，并自动确认落库。

用法:
  python scripts/build_kg_prerequisites.py EN          # 英语全部级别
  python scripts/build_kg_prerequisites.py ZH          # 语文全部档位
  python scripts/build_kg_prerequisites.py MA 一年下    # 数学指定档位
"""
import json
import urllib.request
import sys
import time

BASE_URL = "http://127.0.0.1:8000"
USERNAME = "admin"
PASSWORD = "admin123"


def login():
    data = f"username={USERNAME}&password={PASSWORD}".encode()
    req = urllib.request.Request(
        f"{BASE_URL}/api/v1/auth/login",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())["access_token"]


def api_get(token, path):
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        headers={"Authorization": f"Bearer {token}"}
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read())


def api_post(token, path, body, timeout=180):
    req = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"
        },
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read())


def build_for_level(token, subject, level=None):
    label = f"{subject}/{level or '全量'}"
    print(f"\n>>> {label} AI 生成中...")
    t0 = time.time()
    try:
        result = api_post(token, "/api/v1/knowledge-graph/prerequisites/ai-suggest",
                          {"subject": subject, "level": level})
    except Exception as e:
        print(f"    生成失败: {e}")
        return None
    elapsed = int(time.time() - t0)
    matched = [s for s in result["suggestions"] if s["matched"]]
    print(f"    建议 {result['total']} 条, 可匹配 {result['matched']} 条 (耗时{elapsed}s)")

    if not matched:
        return {"level": label, "created": 0, "skipped": 0}

    pairs = [{"kp_id": s["kp_id"], "prerequisite_kp_id": s["prerequisite_id"]} for s in matched]
    confirm = api_post(token, "/api/v1/knowledge-graph/prerequisites/bulk-confirm", {"pairs": pairs}, timeout=60)
    print(f"    落库: 新增 {confirm['created']}, 跳过已存在 {confirm['skipped']}")
    return {"level": label, "created": confirm["created"], "skipped": confirm["skipped"]}


def main():
    if len(sys.argv) < 2:
        print("用法: python scripts/build_kg_prerequisites.py <EN|ZH|MA> [档位]")
        sys.exit(1)
    subject = sys.argv[1]
    target_level = sys.argv[2] if len(sys.argv) > 2 else None

    token = login()
    print("登录成功")

    # 获取档位列表
    levels = []
    if target_level:
        levels = [target_level]
    else:
        graph = api_get(token, f"/api/v1/knowledge-graph?subject={subject}")
        if graph.get("needs_level_selection"):
            levels = [lv["level"] for lv in graph["levels"]]
        else:
            levels = [None]  # 小学科全量一次

    print(f"待处理档位: {levels}")

    results = []
    for lv in levels:
        r = build_for_level(token, subject, lv)
        if r:
            results.append(r)

    print("\n" + "=" * 50)
    print("  构建汇总")
    print("=" * 50)
    total_created = sum(r["created"] for r in results)
    for r in results:
        print(f"  {r['level']}: 新增 {r['created']}, 跳过 {r['skipped']}")
    print(f"\n  合计新增前置关系: {total_created}")


if __name__ == "__main__":
    main()
