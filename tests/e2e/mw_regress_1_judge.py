"""移动端网页回归 1/2：F01 百分数判分、F02 分数题与键盘、F03 随手练服务端判分。

全部在 390x844 移动模拟下走真实 UI：F01 用真实出题接口校验答案精度，
F02 用固定题面校验前端判等口径与 / 键，F03 依赖服务端揭示的正确答案反查判分是否一致。
"""
import re

from playwright.sync_api import sync_playwright

from _env import BASE, CHROME  # 环境见 tests/e2e/_env.py

CALC = f"{BASE}/student/math/calc-daily"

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


def pick(page, selector, text):
    page.locator(selector, has_text=text).first.click()


def dismiss_resume(page):
    """续答弹窗出现时选「重新开始」，让流程回到设置页。"""
    if page.locator(".el-message-box").count():
        page.locator(".el-message-box__btns button", has_text="重新开始").click()
        page.wait_for_selector(".el-message-box", state="hidden", timeout=8000)


def type_answer(page, seq):
    for key in seq:
        if key == "/":
            sel = ".key-frac"
        elif key == ".":
            sel = '.key:text-is(".")'
        else:
            sel = f'.key:text-is("{key}")'
        page.locator(sel).first.click()
    page.locator(".key-confirm").click()
    page.wait_for_selector(".feedback:visible", timeout=6000)
    return page.locator(".feedback").inner_text()


def wait_next(page, index_text):
    page.wait_for_selector(f'.question-index:text-is("{index_text}")', timeout=10000)


PCT_RE = re.compile(r"^([\d.]+)\s*的\s*([\d.]+)%\s*=$")


def prepare_calc(page, kp_keyword="百分"):
    """进设置页：处理续答弹窗、选六年级 + 目标知识点 + 20 题。"""
    page.evaluate("Object.keys(localStorage).filter(k => k.startsWith('edu-flow-draft:')).forEach(k => localStorage.removeItem(k))")
    page.goto(CALC)
    page.wait_for_load_state("networkidle")
    dismiss_resume(page)
    page.wait_for_selector(".grade-btn", timeout=15000)
    # 年级切换是异步拉取知识点，必须等对应请求返回，否则读到的是上一个年级的列表
    with page.expect_response(lambda r: "/math/knowledge-points?grade=" in r.url, timeout=20000):
        pick(page, ".grade-btn", "6年级")
    try:
        page.wait_for_function(
            "kw => [...document.querySelectorAll('.kp-btn')].some(e => e.innerText.includes(kw))",
            arg=kp_keyword, timeout=15000)
    except Exception:
        pass
    names = [n.strip() for n in page.locator(".kp-btn").all_inner_texts()]
    target = next((n for n in names if kp_keyword in n), "")
    if target:
        pick(page, ".kp-btn", target)
    pick(page, ".count-btn", "20题")
    return names, target


def leave_calc(page):
    page.locator("button.app-back").first.click()
    page.wait_for_selector(".el-message-box", timeout=8000)
    page.locator(".el-message-box__btns button", has_text="先离开").click()
    page.wait_for_selector(".el-message-box", state="hidden", timeout=8000)


def percent_flow(page):
    print("\n===== F01 百分数口算（真实出题接口） =====")
    names, target = prepare_calc(page)
    check("存在百分数知识点", bool(target), f"{len(names)} 个知识点")
    if not target:
        return
    collected = []
    for _ in range(3):
        with page.expect_response(lambda r: "calc/generate" in r.url, timeout=25000) as info:
            page.locator(".start-btn").click()
        collected.extend(info.value.json().get("questions", []))
        page.wait_for_selector(".question-index", timeout=15000)
        leave_calc(page)
        page.wait_for_load_state("networkidle")
        prepare_calc(page)
        check(f"第 {_ + 1} 批返回题目", len(collected) > 0)

    pct_qs = [q for q in collected if PCT_RE.match((q.get("expression") or "").strip())]
    print(f"共 {len(collected)} 题，其中百分数题 {len(pct_qs)} 道，样例 {[(q['expression'], q.get('answer_display') or q.get('answer')) for q in pct_qs[:4]]}")
    check("抽到百分数题", len(pct_qs) > 0)
    bad, nonint = [], 0
    for q in pct_qs:
        m = PCT_RE.match(q["expression"].strip())
        expect = float(m.group(1)) * float(m.group(2)) / 100
        got = float(str(q.get("answer_display") if q.get("answer_display") is not None else q.get("answer")))
        if abs(got - expect) > 1e-9:
            bad.append((q["expression"], got, expect))
        if abs(expect - round(expect)) > 1e-9:
            nonint += 1
    check("百分数答案未被截断", not bad, str(bad[:5]))
    check("样本含非整数百分数结果", nonint > 0, f"非整数 {nonint} 道")


def fraction_flow(page):
    print("\n===== F02 分数题判等与 / 键 =====")
    stub = {"questions": [
        {"expression": "2/4 + 1/4 =", "answer": "3/4", "answer_display": "3/4"},
        {"expression": "50 的 25% =", "answer": 12.5, "answer_display": "12.5"},
    ]}
    page.route("**/api/v1/math/calc/generate", lambda route: route.fulfill(
        status=200, content_type="application/json", json=stub))

    def start():
        page.goto(CALC)
        page.wait_for_load_state("networkidle")
        dismiss_resume(page)
        page.evaluate("Object.keys(localStorage).filter(k => k.startsWith('edu-flow-draft:')).forEach(k => localStorage.removeItem(k))")
        page.wait_for_selector(".start-btn", timeout=15000)
        page.locator(".start-btn").click()
        wait_next(page, "1 / 2")

    start()
    check("键盘含 / 键", page.locator(".key-frac").count() == 1)
    check("分数题提示允许等值小数", "也可以填与它完全相等的小数" in page.locator(".answer-hint").inner_text())
    fb = type_answer(page, ["3"])
    check("输入 3 判错", "不对" in fb and "3/4" in fb, fb)
    wait_next(page, "2 / 2")
    fb = type_answer(page, ["1", "2", ".", "5"])
    check("输入 12.5 判对", fb == "正确！", fb)
    page.wait_for_selector(".result-stats", timeout=15000)
    check("成绩页统计 1/2", "1/2" in page.locator(".result-stats").inner_text())

    start()
    check("输入 3/4 判对", type_answer(page, ["3", "/", "4"]) == "正确！")

    start()
    check("输入 6/8 判对（等价分数）", type_answer(page, ["6", "/", "8"]) == "正确！")

    start()
    check("输入 0.75 判对（与提示一致）", type_answer(page, ["0", ".", "7", "5"]) == "正确！")
    page.unroute("**/api/v1/math/calc/generate")


def practice_flow(page):
    """F03：提交按钮可触摸；服务端揭示的正确答案再次作答应判对（正确作答不被记错）。"""
    print("\n===== F03 数学随手练（服务端判分） =====")
    token = page.evaluate("localStorage.getItem('token')")
    headers = {"Authorization": f"Bearer {token}"}

    def create_session():
        page.goto(f"{BASE}/student/math/practice-home")
        page.wait_for_load_state("networkidle")
        page.wait_for_selector(".grade-tab", timeout=15000)
        # 年级切换会重新拉取知识点，等请求返回后再点选，避免选到上一个年级的条目
        with page.expect_response(lambda r: "/knowledge-points?subject=MA" in r.url, timeout=20000):
            pick(page, ".grade-tab", "6年级")
        page.wait_for_selector(".kp-item", timeout=15000)
        page.wait_for_timeout(1000)
        items = page.locator(".kp-item")
        total = items.count()
        names = [items.nth(i).locator(".kp-name").inner_text() for i in range(total)]
        # 优先挑题库实测有可判分题的知识点，其余顺序扫，总数封顶避免刷屏
        preferred = ["平年和闰年", "24时计时法", "两位数乘两位数（不进位）", "没有余数的除法的验算"]
        order = [i for i in range(total) if names[i] in preferred]
        order += [i for i in range(total) if i not in order]
        sid = None
        for i in order[:15]:
            items.nth(i).click()
            page.wait_for_selector(".bottom-bar", timeout=10000)
            with page.expect_response(lambda r: "/api/v1/math/practice/create" in r.url, timeout=25000) as info:
                page.locator(".bottom-bar button").click()
            resp = info.value
            if resp.ok:
                sid = resp.json().get("session_id")
                print(f"  使用知识点「{names[i]}」建会话")
                break
            # 该知识点暂无题目：取消选中换下一个
            print(f"  跳过无题知识点 {resp.status} {resp.text()[:80]}")
            page.wait_for_timeout(300)
            if page.locator(".bottom-bar").count():
                items.nth(i).click()
        if not sid:
            raise RuntimeError("15 个候选知识点都建不出会话")
        page.wait_for_url("**/student/math/practice/**", timeout=25000)
        page.wait_for_selector(".question-card", timeout=20000)
        return sid

    def session_data(sid):
        resp = page.request.get(f"{BASE}/api/v1/math/practice/{sid}", headers=headers)
        return resp.json()

    def ask(known_answer=None):
        """答当前题；返回 (题面, 判定, 揭示的正确答案, 是否用上了已知答案)。"""
        stem = page.locator(".q-content").inner_text()
        known = (known_answer or "").strip()
        used_known = False
        if page.locator(".option").count():
            options = page.locator(".option")
            if known:
                for i in range(options.count()):
                    if known in options.nth(i).inner_text():
                        options.nth(i).click()
                        used_known = True
                        break
            if not used_known:
                options.first.click()
        else:
            page.locator(".fill-input").fill(known or "999999")
            used_known = bool(known)
        check("作答后出现可触摸提交按钮", page.locator(".action-area button", has_text="提交").count() == 1)
        page.locator(".action-area button", has_text="提交").first.click()
        page.wait_for_selector(".verdict", timeout=25000)
        verdict = page.locator(".verdict-title").inner_text()
        line = page.locator(".verdict-line").first.inner_text()
        revealed = line.replace("正确答案：", "").strip()
        check("判分无错误提示", page.locator(".action-tip.error").count() == 0)
        page.locator(".action-area button").first.click()
        page.wait_for_timeout(500)
        return stem, verdict, revealed, used_known

    sid = create_session()
    data = session_data(sid)
    check("会话题目加载成功", bool(data.get("questions")), str(list(data)[:6]))
    total = len(data.get("questions", []))
    revealed_map = {}
    for i in range(total):
        if page.locator(".result-phase").count():
            break
        q = data["questions"][i]
        stem, verdict, revealed, _ = ask()
        if revealed and revealed != "—":
            revealed_map[q["id"]] = revealed
        print(f"  Q{i + 1} {q['question_type']} 判定={verdict} 揭示答案={revealed}")
    check("服务端逐题披露正确答案", len(revealed_map) == total, f"{len(revealed_map)}/{total}")
    page.wait_for_selector(".result-phase, .result-stats", timeout=25000)

    # 复盘接口：已交卷会话才下发答案，验证展示与保存一致
    review = session_data(sid)
    reviewed_answers = {q["id"]: q.get("correct_answer") for q in review.get("questions", [])}
    check("复盘下发标准答案", all(reviewed_answers.values()), str(reviewed_answers)[:160])

    # 第二轮：同一知识点里出现的相同题，用服务端披露的答案作答
    hit = 0
    sid2 = create_session()
    data2 = session_data(sid2)
    for i, q in enumerate(data2.get("questions", [])):
        if page.locator(".result-phase").count():
            break
        known = revealed_map.get(q["id"]) or reviewed_answers.get(q["id"])
        if known:
            _, verdict, revealed, used_known = ask(known)
            if used_known:
                hit += 1
                check(f"按标准答案作答判对（{q['question_type']}）", verdict == "答对了", f"答案={known} 判定={verdict}")
            if hit >= 2:
                break
        else:
            ask()
    check("出现可复用的同题", hit > 0, f"命中 {hit} 题")


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=CHROME, headless=True)
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    login(page)
    percent_flow(page)
    fraction_flow(page)
    practice_flow(page)
    ctx.close()
    browser.close()

failed = [r for r in results if not r[1]]
print(f"\n合计 {len(results)} 项，失败 {len(failed)} 项")
for name, _, detail in failed:
    print("FAIL", name, detail)
raise SystemExit(1 if failed else 0)
