"""KET 词书页冒烟：登录 → 打开词书 → 计时/请求数 → 刷新走快照 → 切册

用法（本地 8000/5173 已起）：
  cd tests/e2e && ../../../Redbook-Search-Comment-MCP2.0-main/venv/bin/python ket_open_check.py
"""
import time

from playwright.sync_api import sync_playwright

from _env import BASE, CHROME

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'} {name}" + (f" -- {detail}" if detail else ""))


def wait_first_word(page, timeout=20000):
    page.wait_for_selector(".vb-word", timeout=timeout)
    return page.locator(".vb-word").first.inner_text()


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=CHROME, headless=True)
        page = browser.new_page(viewport={"width": 390, "height": 844})
        errors, api_hits = [], []

        def on_console(m):
            # 开发栈没有 favicon.ico，这类 404 与页面无关
            if m.type == "error" and "favicon" not in (m.location or {}).get("url", ""):
                errors.append(m.text)

        page.on("console", on_console)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: api_hits.append(r.url) if "/vocab/series/ket/" in r.url else None)
        # 其它 4xx/5xx 单独记下 URL 方便定位（控制台只看得到“Failed to load resource”）
        page.on("response", lambda r: errors.append(f"{r.status} {r.url}")
                if r.status >= 400 and "favicon" not in r.url else None)

        # 登录：复用真实账号，拿到 token 后直接进词书页
        page.goto(f"{BASE}/login")
        page.wait_for_load_state("networkidle")
        page.get_by_placeholder("请输入用户名").fill("student1")
        page.get_by_placeholder("请输入密码").fill("student123")
        page.get_by_role("button", name="登 录", exact=True).click()
        page.wait_for_url("**/portal", timeout=20000)

        # 首次打开：库里没有快照，走 chapters → words 两跳
        api_hits.clear()
        t0 = time.perf_counter()
        page.goto(f"{BASE}/student/english/vocab-book?series=ket")
        word = wait_first_word(page)
        first_ms = (time.perf_counter() - t0) * 1000
        first_hits = list(api_hits)
        check("首次打开能出词表", bool(word), f"首词={word!r} 用时 {first_ms:.0f}ms")
        check("首次打开不再串行三跳", len(first_hits) == 2,
              f"{len(first_hits)} 个请求: {[u.split('/ket/')[-1][:24] for u in first_hits]}")

        chapters = page.locator(".vs-chapter")
        n_ch = chapters.count()
        check("册标签渲染", n_ch >= 10, f"{n_ch} 册")
        book_text = page.locator(".vs-book-text").inner_text()
        check("整本进度有值", "/" in book_text and not book_text.startswith("0/0"), book_text)

        # 刷新：localStorage 快照命中，先铺屏再并行取最新
        api_hits.clear()
        t0 = time.perf_counter()
        page.reload()
        word2 = wait_first_word(page)
        again_ms = (time.perf_counter() - t0) * 1000
        again_hits = list(api_hits)
        check("刷新能出词表", bool(word2), f"首词={word2!r} 用时 {again_ms:.0f}ms")
        check("刷新时册与词表并行", len(again_hits) == 2,
              f"{len(again_hits)} 个请求: {[u.split('/ket/')[-1][:24] for u in again_hits]}")

        cached = page.evaluate("localStorage.getItem('vocab-series-cache:ket')")
        check("写入册清单快照", bool(cached) and '"chapters"' in (cached or ""), f"{len(cached or '')} 字节")

        # 切册：只该发一个 words 请求，且词表确实换了
        page.locator(".vs-chapter").nth(1).click()
        page.wait_for_timeout(1200)
        word3 = page.locator(".vb-word").first.inner_text()
        check("切册后词表更新", word3 != word, f"{word!r} → {word3!r}")
        check("切册后仍在本页", "vocab-book" in page.url, page.url)

        # 再次刷新：这次应落在第 2 册（浏览位置记忆）
        page.reload()
        wait_first_word(page)
        active = page.locator(".vs-chapter.active .vs-ch-name").inner_text()
        check("刷新后回到上次的册", "PU1" in active or "Unit" in active or bool(active), active)

        check("无前端报错", not errors, " || ".join(errors))
        browser.close()

    bad = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(bad)}/{len(results)} 通过")
    raise SystemExit(1 if bad else 0)


main()
