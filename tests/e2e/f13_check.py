"""F13 验收：词卡包长页的搜索/单元筛选/折叠是否真的缩短页面并可定位"""
import sys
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

        page.goto(BASE + "/student/english/wordcards")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(800)

        h0 = height(page)
        sections = page.locator(".unit-section").count()
        cards0 = page.locator(".pack-card").count()
        chips = page.locator(".unit-chip").count()
        print(f"默认：高 {h0}px，单元 {sections} 个，可见卡片 {cards0} 张，筛选按钮 {chips} 个")

        # 搜索
        page.get_by_placeholder("搜索单元或单词").fill("apple")
        page.wait_for_timeout(400)
        cards_kw = page.locator(".pack-card").count()
        print(f"搜索 apple：可见卡片 {cards_kw} 张，高 {height(page)}px")

        page.get_by_placeholder("搜索单元或单词").fill("zzzz-not-exist")
        page.wait_for_timeout(400)
        empty = page.locator(".el-empty").filter(has_text="没有匹配").count()
        print(f"无效关键词：空状态提示 {'出现' if empty else '缺失'}")

        page.get_by_placeholder("搜索单元或单词").fill("")
        page.wait_for_timeout(400)

        # 单元筛选：点第二个单元 chip
        if chips > 1:
            page.locator(".unit-chip").nth(1).click()
            page.wait_for_timeout(400)
            sec = page.locator(".unit-section").count()
            print(f"筛选第 2 个单元：单元 {sec} 个，高 {height(page)}px")
            page.locator(".unit-chip").nth(0).click()
            page.wait_for_timeout(300)

        # 折叠：点第一个单元标题
        first = page.locator(".unit-title").first
        before = first.get_attribute("aria-expanded")
        first.click()
        page.wait_for_timeout(300)
        after = first.get_attribute("aria-expanded")
        print(f"单元标题 aria-expanded {before} → {after}，高 {height(page)}px")

        page.screenshot(path="/Users/01代码/code/edu/spec-edu5_1/output/mobile-audit-20261023/fix13-390-wordcards.png", full_page=True)
        b.close()


if __name__ == "__main__":
    main()
