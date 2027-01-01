"""F16 验收：跟读评分改为“目标内容识别匹配度” + 听示范/自查提示。

真实后端判分（只桩掉语音服务），检查：
1) 卡片不再出现声母/韵母/声调的分项分数；
2) 出现匹配度名称、自查提示与听示范入口；
3) 390px 下卡片不产生横向溢出，新按钮高度 >= 40px。
"""
import re

from playwright.sync_api import sync_playwright

from _env import BASE, CHROME  # 环境见 tests/e2e/_env.py

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'} {name}" + (f" -- {detail}" if detail else ""))


def stub_speech(page):
    page.route("**/api/v1/speech/status", lambda route: route.fulfill(status=200, content_type="application/json", json={
        "configured": True, "tts": True, "asr": True, "en_voices": [], "zh_voices": [],
    }))
    page.route("**/api/v1/speech/asr", lambda route: route.fulfill(status=200, content_type="application/json", json={
        "success": True, "text": "啊",
    }))
    page.route("**/api/v1/speech/tts", lambda route: route.fulfill(status=200, body=b"", headers={"Content-Type": "audio/mpeg"}))


def login(page):
    page.goto(f"{BASE}/login")
    page.wait_for_load_state("networkidle")
    page.get_by_placeholder("请输入用户名").fill("student1")
    page.get_by_placeholder("请输入密码").fill("student123")
    page.get_by_role("button", name="登 录", exact=True).click()
    page.wait_for_url("**/portal")


def go_to_item(page, symbol):
    """把学习条目标定到指定符号。

    服务端会记忆每节课的 current_item，直接进课时可能已停在第 6 个条目，
    此时「学下一个」一按就进小测，固定步数会失效。这里先退回第一个条目，
    再逐步前进到目标符号，最多 10 步。
    """
    prev = page.locator(".study-actions .secondary-action")
    for _ in range(10):
        if prev.count() == 0 or prev.first.is_disabled():
            break
        prev.first.click()
        page.wait_for_timeout(150)
    for _ in range(10):
        current = page.locator(".sound-symbol").first.inner_text().strip()
        if current == symbol:
            return current
        primary = page.locator(".study-actions .primary-action")
        if primary.count() == 0 or "学下一个" not in primary.first.inner_text():
            break
        primary.first.click()
        page.wait_for_timeout(200)
    return page.locator(".sound-symbol").first.inner_text().strip()


def read_once(page, lesson_text, symbol, recognized):
    page.unroute("**/api/v1/speech/asr")
    page.route("**/api/v1/speech/asr", lambda route: route.fulfill(status=200, content_type="application/json", json={
        "success": True, "text": recognized,
    }))
    page.goto(f"{BASE}/student/pinyin")
    page.wait_for_load_state("networkidle")
    page.wait_for_selector(".lesson-card", timeout=15000)
    # 默认只渲染推荐课，必须点开「查看全部 N 课」才能选到目标课
    more = page.locator(".lesson-more")
    if more.count():
        more.first.click()
        page.wait_for_timeout(300)
    page.locator(".lesson-card", has_text=lesson_text).first.click()
    page.wait_for_selector(".sound-symbol", timeout=10000)
    reached = go_to_item(page, symbol)
    page.wait_for_selector(".record-button", timeout=10000)
    print(f"  {lesson_text} 定位到条目「{reached}」（目标「{symbol}」）")
    page.locator(".record-button").click()
    page.wait_for_timeout(700)
    page.locator(".record-button").click()
    page.wait_for_selector(".reading-result", timeout=20000)
    page.wait_for_timeout(500)
    card = page.locator(".reading-result").first
    return card, card.inner_text(), card.locator(".check-list b").all_inner_texts()


with sync_playwright() as p:
    browser = p.chromium.launch(
        executable_path=CHROME,
        args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
    )
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, permissions=["microphone"])
    page = ctx.new_page()
    stub_speech(page)
    login(page)

    card, text, labels = read_once(page, "单韵母", "a", "啊")
    print(f"自查维度: {labels}\n---- 单韵母 a 跟读卡片 ----\n{text}\n")

    check("卡片显示分数", "分" in text)
    check("标注为目标内容识别匹配度", "目标内容识别匹配度" in text)
    check("不再出现分项分数", not re.search(r"(声母|韵母|声调)\s*\d+", text), repr(text[:200]))
    check("单韵母只给韵母与声调自查", labels == ["韵母", "声调"], str(labels))
    check("给出韵母自查提示", "韵母要读饱满" in text)
    check("给出声调自查提示", "听示范的音高走向" in text)
    check("说明不用于掌握判断", "不作为掌握判断依据" in text)
    check("提供听示范入口", card.locator(".result-action", has_text="再听示范").count() == 1)

    metrics = page.evaluate("""() => {
      const el = document.querySelector('.reading-result')
      const doc = document.documentElement
      const buttons = [...document.querySelectorAll('.reading-result .result-action')]
      return {
        cardScroll: el.scrollWidth, cardClient: el.clientWidth,
        pageScroll: doc.scrollWidth, pageClient: doc.clientWidth,
        heights: buttons.map(b => Math.round(b.getBoundingClientRect().height)),
      }
    }""")
    check("卡片无横向溢出", metrics["cardScroll"] <= metrics["cardClient"], str(metrics))
    check("页面无横向溢出", metrics["pageScroll"] <= metrics["pageClient"], str(metrics))
    check("示范按钮高度 >= 40px", all(h >= 40 for h in metrics["heights"]), str(metrics["heights"]))

    card2, text2, labels2 = read_once(page, "声母（一）", "m", "妈")
    print(f"自查维度: {labels2}\n---- 声母 m 跟读卡片 ----\n{text2}\n")
    check("声母课三个维度都给自查提示", labels2 == ["声母", "韵母", "声调"], str(labels2))
    check("声母课仍无分项分数", not re.search(r"(声母|韵母|声调)\s*\d+", text2))

    ctx.close()
    browser.close()

failed = [r for r in results if not r[1]]
print(f"\n合计 {len(results)} 项，失败 {len(failed)} 项")
for name, _, detail in failed:
    print("FAIL", name, detail)
raise SystemExit(1 if failed else 0)
