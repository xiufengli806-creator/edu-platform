"""F14 验收：口算 / 语法闯关的未完成离开确认与草稿恢复。"""
import sys
from playwright.sync_api import sync_playwright

from _env import BASE, CHROME  # 环境见 tests/e2e/_env.py

results = []


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'} {name}" + (f" -- {detail}" if detail else ""))


def login(page):
    page.goto(f"{BASE}/login")
    page.wait_for_load_state("networkidle")
    page.get_by_placeholder("请输入用户名").fill("student1")
    page.get_by_placeholder("请输入密码").fill("student123")
    page.get_by_role("button", name="登 录", exact=True).click()
    page.wait_for_url("**/portal")
    # 清掉旧草稿，保证从干净状态验证
    page.evaluate(
        "Object.keys(localStorage).filter(k => k.startsWith('edu-flow-draft:')).forEach(k => localStorage.removeItem(k))"
    )


def dialog_title(page):
    el = page.locator(".el-message-box__title")
    return el.inner_text() if el.count() else ""


def wait_dialog(page, timeout=5000):
    page.wait_for_selector(".el-message-box", state="visible", timeout=timeout)


def click_dialog_btn(page, name):
    page.locator(".el-message-box__btns button", has_text=name).click()
    page.wait_for_selector(".el-message-box", state="hidden", timeout=5000)


def draft_of(page, key):
    # 草稿 key 形如 edu-flow-draft:<flow>:<uid>，按前缀找
    return page.evaluate(
        """prefix => {
          const k = Object.keys(localStorage).find(k => k.startsWith(prefix))
          const raw = k ? localStorage.getItem(k) : null
          try { return raw ? JSON.parse(raw) : null } catch { return null }
        }""",
        f"edu-flow-draft:{key}:",
    )


def calc_flow(page):
    print("\n========== 口算天天练 ==========")
    page.goto(f"{BASE}/student/math/calc-daily")
    page.wait_for_load_state("networkidle")
    page.wait_for_selector(".start-btn", timeout=10000)
    page.locator(".start-btn").click()
    page.wait_for_selector(".question-index", timeout=15000)
    check("口算进入答题，进度 1 / 20", page.locator(".question-index").inner_text().strip() == "1 / 20")

    # 随便按一位数字并确认（时间有限：每题 20s 超时）
    page.locator(".key", has_text="7").first.click()
    page.locator(".key-confirm").click()
    page.wait_for_function(
        "() => document.querySelector('.question-index')?.textContent?.trim() === '2 / 20'",
        timeout=8000,
    )
    check("作答 1 题后进度到 2 / 20", True)

    # 顶栏返回 → 应弹确认
    page.locator("button.app-back").click()
    wait_dialog(page)
    check("点顶栏返回出现离开确认", dialog_title(page) == "退出练习", dialog_title(page))
    body = page.locator(".el-message-box__message").inner_text()
    check("确认文案说明进度保留与统计口径", "已答 1/20 题" in body and "保留进度" in body, body[:60])

    # 继续答题 → 取消导航
    click_dialog_btn(page, "继续答题")
    check("选「继续答题」留在页内",
          "calc-daily" in page.url and page.locator(".question-index").inner_text().strip() == "2 / 20")

    # 再返回 → 先离开
    page.locator("button.app-back").click()
    wait_dialog(page)
    click_dialog_btn(page, "先离开")
    page.wait_for_url("**/student/math", timeout=8000)
    check("选「先离开」回到数学乐园", True)

    d = draft_of(page, "math-calc")
    check(
        "离开后草稿落盘（进度 2/20、已答 1 题）",
        bool(d) and d["data"]["currentIndex"] == 1 and len(d["data"]["results"]) == 1,
        f"currentIndex={d['data']['currentIndex'] if d else None}, results={len(d['data']['results']) if d else None}",
    )

    # 重进 → 续答
    page.goto(f"{BASE}/student/math/calc-daily")
    page.wait_for_load_state("networkidle")
    wait_dialog(page, timeout=8000)
    check("重进出现「继续上次练习」", dialog_title(page) == "继续上次练习", dialog_title(page))
    msg = page.locator(".el-message-box__message").inner_text()
    check("续答弹窗带年龄与进度", "停在第 2/20 题" in msg and "已答 1 题" in msg, msg[:70])
    click_dialog_btn(page, "继续")
    page.wait_for_selector(".question-index", timeout=8000)
    check("「继续」恢复到第 2 / 20 题", page.locator(".question-index").inner_text().strip() == "2 / 20")

    # 重新开始路径：刷新触发弹窗 → 选重新开始 → 回设置且草稿清除
    page.goto(f"{BASE}/student/math/calc-daily")
    page.wait_for_load_state("networkidle")
    wait_dialog(page, timeout=8000)
    click_dialog_btn(page, "重新开始")
    page.wait_for_selector(".start-btn", timeout=8000)
    check("「重新开始」回设置页", page.locator(".question-index").count() == 0)
    check("重新开始后草稿清除", draft_of(page, "math-calc") is None)


def grammar_flow(page):
    print("\n========== 语法闯关 ==========")
    page.goto(f"{BASE}/student/grammar/challenge")
    page.wait_for_load_state("networkidle")
    page.wait_for_selector(".start-btn", timeout=10000)
    page.locator(".start-btn").click()
    page.wait_for_selector(".play-progress", timeout=15000)
    first = page.locator(".play-progress").inner_text().strip()
    check("语法进入答题", first.startswith("1 /"), first)

    # 选第一个选项并确认
    page.locator(".option-btn").first.click()
    page.locator(".play-actions button", has_text="确认").click()
    page.wait_for_selector(".play-actions button:has-text('下一题')", timeout=5000)
    check("确认后进入已判分状态（按钮变「下一题」）", True)

    # 顶栏返回 → 确认
    page.locator("button.app-back").click()
    wait_dialog(page)
    check("语法返回出现离开确认", dialog_title(page) == "退出闯关", dialog_title(page))
    body = page.locator(".el-message-box__message").inner_text()
    check("确认文案说明保留与计入规则", "保留进度" in body and "完整提交后计入" in body, body[:60])

    click_dialog_btn(page, "继续答题")
    check("「继续答题」留在答题页",
          "grammar/challenge" in page.url and page.locator(".play-progress").count() == 1)

    # 先离开
    page.locator("button.app-back").click()
    wait_dialog(page)
    click_dialog_btn(page, "先离开")
    page.wait_for_url("**/student/grammar", timeout=8000)
    check("「先离开」回语法首页", True)

    d = draft_of(page, "grammar-challenge")
    check(
        "草稿落盘（sessionId / 已答 1 题）",
        bool(d) and d["data"]["sessionId"] and len(d["data"]["answers"]) == 1,
        f"session={bool(d and d['data']['sessionId'])}, answers={len(d['data']['answers']) if d else None}",
    )

    # 重进 → 继续闯关 → 恢复已判分状态
    page.goto(f"{BASE}/student/grammar/challenge")
    page.wait_for_load_state("networkidle")
    wait_dialog(page, timeout=8000)
    check("重进出现「继续上次闯关」", dialog_title(page) == "继续上次闯关", dialog_title(page))
    click_dialog_btn(page, "继续闯关")
    page.wait_for_selector(".play-progress", timeout=8000)
    page.wait_for_selector(".play-actions button:has-text('下一题')", timeout=5000)
    selected = page.locator(".option-btn.selected").count()
    check("恢复到已判分状态（选中项保留 + 下一题按钮）", selected == 1, f"selected={selected}")

    # 下一题 → 刷新 → 弹窗显示停在 2/N → 重新开始
    page.locator(".play-actions button", has_text="下一题").click()
    page.wait_for_function(
        "() => document.querySelector('.play-progress')?.textContent?.trim().startsWith('2 /')",
        timeout=5000,
    )
    page.goto(f"{BASE}/student/grammar/challenge")
    page.wait_for_load_state("networkidle")
    wait_dialog(page, timeout=8000)
    msg = page.locator(".el-message-box__message").inner_text()
    check("刷新后弹窗显示停在 2 题", "停在第 2/" in msg and "已答 1 题" in msg, msg[:70])
    click_dialog_btn(page, "重新开始")
    page.wait_for_selector(".start-btn", timeout=8000)
    check("「重新开始」回设置页", page.locator(".play-progress").count() == 0)
    check("重新开始后草稿清除", draft_of(page, "grammar-challenge") is None)


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=CHROME)
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        login(page)
        calc_flow(page)
        grammar_flow(page)
        b.close()

    failed = [r for r in results if not r[1]]
    print(f"\n===== 结果：{len(results) - len(failed)}/{len(results)} 通过 =====")
    for name, ok, detail in failed:
        print(f"FAIL {name} -- {detail}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()