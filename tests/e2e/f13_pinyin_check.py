"""F13 验收：拼音课堂默认只露下一课，展开后回到全部课程"""
from playwright.sync_api import sync_playwright

from _env import BASE, CHROME  # 环境见 tests/e2e/_env.py


def height(page):
    return page.evaluate("() => document.querySelector('.mobile-main')?.scrollHeight || 0")


def main():
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, executable_path=CHROME)
        ctx = b.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        page = ctx.new_page()
        page.goto(f"{BASE}/login")
        page.wait_for_load_state("networkidle")
        page.get_by_placeholder("请输入用户名").fill("student1")
        page.get_by_placeholder("请输入密码").fill("student123")
        page.get_by_role("button", name="登 录", exact=True).click()
        page.wait_for_url("**/portal")

        page.goto(BASE + "/student/pinyin")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(800)

        total = page.locator(".lesson-card").count()
        h0 = height(page)
        print(f"默认：DOM 课程卡 {total} 张，页面高 {h0}px")

        more = page.locator(".lesson-more")
        print("展开按钮存在：", more.count() == 1, "文案：", more.inner_text() if more.count() else "-")
        more.click()
        page.wait_for_timeout(400)
        visible = page.locator(".lesson-card:visible").count()
        print(f"展开后可见课程卡 {visible} 张，页面高 {height(page)}px，按钮文案：{more.inner_text()}")

        page.locator(".lesson-more").click()
        page.wait_for_timeout(400)
        visible2 = page.locator(".lesson-card:visible").count()
        print(f"收起后可见课程卡 {visible2} 张，页面高 {height(page)}px")

        page.screenshot(path="/Users/01代码/code/edu/spec-edu5_1/output/mobile-audit-20261023/fix13-390-pinyin.png", full_page=True)
        b.close()


if __name__ == "__main__":
    main()
