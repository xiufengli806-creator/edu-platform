"""背单词功能自动化测试"""
from playwright.sync_api import sync_playwright
import time

SCREENSHOT_DIR = "/Users/01代码/code/edu/spec-edu5_1/screenshots"

def test():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 430, "height": 932})  # 模拟手机

        # ============ 1. 登录 ============
        print("=== 1. 登录 ===")
        page.goto("http://localhost:5173")
        page.wait_for_load_state("networkidle")
        page.fill('input[placeholder="请输入用户名"]', "student1")
        page.fill('input[placeholder="请输入密码"]', "student123")
        page.click('button:has-text("登")')
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(2000)
        print(f"  当前URL: {page.url}")

        # ============ 2. 导航到英语乐园 ============
        print("=== 2. 导航到英语乐园 ===")
        page.click('text=英语乐园')
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(1000)
        print(f"  当前URL: {page.url}")

        # ============ 3. 进入背单词 ============
        print("=== 3. 进入背单词 ===")
        page.click('text=背单词')
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(2000)
        page.screenshot(path=f"{SCREENSHOT_DIR}/vocab-test-01-levels.png", full_page=True)
        print(f"  当前URL: {page.url}")
        print("  截图: vocab-test-01-levels.png")

        # 检查页面内容
        content = page.content()
        has_pu0 = "PU0" in content
        has_pu1 = "PU1" in content
        has_plan = "第" in content and "天" in content
        print(f"  PU0 显示: {has_pu0}")
        print(f"  PU1 显示: {has_pu1}")
        print(f"  计划信息: {has_plan}")

        # ============ 4. 点击今日任务 ============
        print("=== 4. 点击今日任务 ===")
        # 找到第一个"今日任务"按钮
        today_btn = page.locator('button:has-text("今日任务")').first
        if today_btn.is_visible():
            today_btn.click()
            page.wait_for_timeout(2000)
            page.screenshot(path=f"{SCREENSHOT_DIR}/vocab-test-02-quiz.png", full_page=True)
            print(f"  当前URL: {page.url}")
            print("  截图: vocab-test-02-quiz.png")

            # 检查答题页面
            quiz_content = page.content()
            has_direction = "英 → 中" in quiz_content or "中 → 英" in quiz_content
            has_record_btn = "按住录音" in quiz_content or "录音" in quiz_content
            has_progress = "/" in quiz_content
            print(f"  方向标签: {has_direction}")
            print(f"  录音按钮: {has_record_btn}")
            print(f"  进度显示: {has_progress}")

            # 检查单词显示
            word_el = page.locator('.q-word').first
            if word_el.is_visible():
                word_text = word_el.text_content()
                print(f"  当前单词: {word_text}")

            # ============ 5. 测试录音按钮 ============
            print("=== 5. 测试录音按钮 ===")
            record_btn = page.locator('.record-btn-big').first
            if record_btn.is_visible():
                record_btn.click()
                page.wait_for_timeout(1000)
                page.screenshot(path=f"{SCREENSHOT_DIR}/vocab-test-03-recording.png", full_page=True)
                print("  截图: vocab-test-03-recording.png")
                # 检查录音状态
                is_recording = "recording" in (page.locator('.record-btn-big').first.get_attribute("class") or "")
                print(f"  录音状态: {is_recording}")
                # 停止录音（再次点击）
                record_btn.click()
                page.wait_for_timeout(2000)

            # ============ 6. 退出答题 ============
            print("=== 6. 退出答题 ===")
            page.click('button:has-text("退出")')
            page.wait_for_timeout(1000)
            page.screenshot(path=f"{SCREENSHOT_DIR}/vocab-test-04-dialog.png", full_page=True)
            print("  截图: vocab-test-04-dialog.png")

            # 检查确认对话框
            dialog_visible = page.locator('.el-dialog').first.is_visible()
            print(f"  确认对话框: {dialog_visible}")

            # 点击确定退出
            page.click('button:has-text("确定退出")')
            page.wait_for_timeout(1000)
            page.screenshot(path=f"{SCREENSHOT_DIR}/vocab-test-05-back.png", full_page=True)
            print("  截图: vocab-test-05-back.png")
        else:
            print("  ⚠️ 未找到'今日任务'按钮")

        # ============ 7. 测试修改计划 ============
        print("=== 7. 测试修改计划 ===")
        modify_btn = page.locator('button:has-text("修改计划")').first
        if modify_btn.is_visible():
            modify_btn.click()
            page.wait_for_timeout(1000)
            page.screenshot(path=f"{SCREENSHOT_DIR}/vocab-test-06-plan.png", full_page=True)
            print("  截图: vocab-test-06-plan.png")

            # 检查对话框内容
            dialog_content = page.locator('.el-dialog').first.text_content()
            has_options = "5" in dialog_content and "10" in dialog_content and "15" in dialog_content
            has_preview = "天完成" in dialog_content
            print(f"  每日选项: {has_options}")
            print(f"  预计天数: {has_preview}")

            # 选择5个/天
            page.click('text=5 个')
            page.wait_for_timeout(500)
            page.screenshot(path=f"{SCREENSHOT_DIR}/vocab-test-07-plan-5.png", full_page=True)
            print("  截图: vocab-test-07-plan-5.png")

            # 检查预计天数是否更新
            updated_content = page.locator('.el-dialog').first.text_content()
            print(f"  更新后内容包含57: {'57' in updated_content}")

            # 取消
            page.click('button:has-text("取消")')
            page.wait_for_timeout(500)
        else:
            print("  ⚠️ 未找到'修改计划'按钮")

        # ============ 8. 检查控制台错误 ============
        print("=== 8. 控制台日志 ===")
        # 收集控制台消息
        console_msgs = []
        page.on("console", lambda msg: console_msgs.append(f"[{msg.type}] {msg.text}"))
        page.reload()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(2000)
        errors = [m for m in console_msgs if m.startswith("[error]")]
        print(f"  控制台错误数: {len(errors)}")
        for e in errors[:5]:
            print(f"    {e}")

        print("\n=== 测试完成 ===")
        browser.close()

if __name__ == "__main__":
    test()
