"""移动端网页回归 2/2：F04 掌握度归属、F05 今日打卡、F10/F11 横向溢出、F12 触摸目标、F13 快速定位。

390×844 移动模拟下走真实页面；F04 直接打真实接口（答案从题库库表取标准答案），
其余项按审计报告给出的复现路径逐条断言。
"""
import json
import sqlite3

from playwright.sync_api import sync_playwright

from _env import BASE, CHROME, DB  # 环境见 tests/e2e/_env.py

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


def auth_headers(page):
    token = page.evaluate("localStorage.getItem('token')")
    return {"Authorization": f"Bearer {token}"}


# ─────────────── F04 掌握度只累计实际考到的 topic ───────────────

def l3_map(tree):
    out = {}
    stack = list(tree.get("boards", []))
    while stack:
        node = stack.pop()
        if node.get("level") == 3:
            out[node["code"]] = (node.get("status") or "", node.get("practice_count") or 0,
                                 node.get("correct_count") or 0)
        stack.extend(node.get("children") or [])
    return out


def expected_answer(qid):
    con = sqlite3.connect(DB)
    row = con.execute("select answer, content from questions where id=?", (qid,)).fetchone()
    con.close()
    if not row:
        return ""
    answer_raw, content_raw = row
    try:
        answer = json.loads(answer_raw) if answer_raw else {}
    except (TypeError, ValueError):
        answer = {"correct": answer_raw}
    try:
        content = json.loads(content_raw) if content_raw else {}
    except (TypeError, ValueError):
        content = {}
    if isinstance(answer, dict):
        val = answer.get("correct") or answer.get("answer") or ""
    else:
        val = answer or ""
    if not val and isinstance(content, dict):
        val = content.get("answer") or ""
    if isinstance(val, list):
        val = "；".join(str(v) for v in val)
    return str(val)


def grammar_flow(page):
    print("\n===== F04 语法掌握度归属 =====")
    h = auth_headers(page)
    before_tree = page.request.get(f"{BASE}/api/v1/grammar/tree", headers=h).json()
    before = l3_map(before_tree)
    prog_before = page.request.get(f"{BASE}/api/v1/grammar/progress", headers=h).json()
    print(f"  前：mastered={prog_before['mastered']} practice={prog_before['total_practice']} "
          f"correct={prog_before['total_correct']} accuracy={prog_before['accuracy']}%")

    start = page.request.post(f"{BASE}/api/v1/grammar/challenge/start",
                             headers=h, data={"question_count": 5})
    check("闯关创建成功", start.ok, f"{start.status} {start.text()[:80]}")
    if not start.ok:
        return
    payload = start.json()
    questions = payload["questions"]
    check("抽到 5 道题", len(questions) == 5, str(len(questions)))

    answers = [{"question_id": q["id"], "answer": expected_answer(q["id"])} for q in questions]
    submit = page.request.post(f"{BASE}/api/v1/grammar/challenge/submit",
                               headers=h, data={"session_id": payload["session_id"], "answers": answers})
    check("提交成功", submit.ok, f"{submit.status} {submit.text()[:120]}")
    if not submit.ok:
        return
    res = submit.json()
    details = res.get("details", [])
    tested = set()
    for d in details:
        if d.get("correct_answer"):        # 有标准答案才算可判分，才会累计证据
            tested.update(d.get("topic_codes") or [])
    check("全部按标准答案作答判对", res["correct_count"] == 5, f"{res['correct_count']}/5")

    after = l3_map(page.request.get(f"{BASE}/api/v1/grammar/tree", headers=h).json())
    prog_after = page.request.get(f"{BASE}/api/v1/grammar/progress", headers=h).json()
    print(f"  后：mastered={prog_after['mastered']} practice={prog_after['total_practice']} "
          f"correct={prog_after['total_correct']} accuracy={prog_after['accuracy']}%")

    changed = {code for code, val in after.items() if before.get(code) != val}
    check("未考到的知识点不被更新", changed <= tested,
          f"变更 {len(changed)} 个，考到 {len(tested)} 个，越界 {sorted(changed - tested)[:5]}")
    check("掌握数只按考到的增长", prog_after["mastered"] - prog_before["mastered"] <= len(tested),
          f"{prog_before['mastered']} → {prog_after['mastered']}")
    practice_delta = prog_after["total_practice"] - prog_before["total_practice"]
    check("答题量按逐题证据累加", practice_delta == 5, f"+{practice_delta}")
    correct_delta = prog_after["total_correct"] - prog_before["total_correct"]
    check("答对数同步累加", correct_delta == 5, f"+{correct_delta}")
    check("正确率不再是 0%", prog_after["accuracy"] > 0, f"{prog_after['accuracy']}%")


# ─────────────── F05 今日打卡按真实完成度 ───────────────

def vocab_flow(page):
    print("\n===== F05 单词今日任务打卡 =====")
    h = auth_headers(page)
    before = page.request.get(f"{BASE}/api/v1/vocab/series/powerup/today", headers=h).json()
    learned = before.get("learned_count")
    completed = before.get("completed_words")
    print(f"  今日 {before.get('today_count')} 词，已学 {learned}，排期 {completed}/{before.get('total_words')}")

    page.goto(f"{BASE}/student/english/word-study?series=powerup&today=1")
    page.wait_for_load_state("networkidle")
    finish = page.locator("button", has_text="完成今日任务").first
    check("今日任务页有待完成按钮", finish.count() == 1)
    finish.click()
    page.wait_for_selector(".el-message-box", timeout=8000)
    dialog = page.locator(".el-message-box").inner_text()
    print("  弹窗：" + dialog.replace("\n", " | ")[:200])
    check("提示未学完的真实数量", "今天还没学完" in dialog, dialog.splitlines()[0] if dialog else "")
    if learned == 0:
        check("明确说明打卡不推进排期", "不会推进排期" in dialog)
        page.locator(".el-message-box__btns button", has_text="继续学").click()
    else:
        check("说明只按已学的推进", f"只推进 {learned} 个" in dialog)
        page.locator(".el-message-box__btns button", has_text="继续学").click() \
            if page.locator(".el-message-box__btns button", has_text="继续学").count() \
            else page.locator(".el-message-box__btns button").first.click()
    page.wait_for_selector(".el-message-box", state="hidden", timeout=8000)
    page.wait_for_timeout(800)
    after = page.request.get(f"{BASE}/api/v1/vocab/series/powerup/today", headers=h).json()
    check("未学习时排期未推进", after.get("completed_words") == completed,
          f"{completed} → {after.get('completed_words')}")
    check("未学习时仍留在学习页", "/word-study" in page.url, page.url)


# ─────────────── F10 / F11 横向溢出 ───────────────

def overflow_of(page):
    return page.evaluate("""() => {
      const main = document.querySelector('.mobile-main');
      return {doc: document.documentElement.scrollWidth,
              screen: window.innerWidth,
              main: main ? main.scrollWidth : 0,
              mainClient: main ? main.clientWidth : 0};
    }""")


def overflow_flow(page):
    print("\n===== F10 词卡包 / F11 思维地图 横向溢出 =====")
    for label, route in (("F10 词卡包", "/student/english/wordcards"),
                         ("F11 思维地图", "/student/math/thinking/map")):
        for width in (390, 320):
            page.set_viewport_size({"width": width, "height": 844})
            page.goto(f"{BASE}{route}")
            page.wait_for_load_state("networkidle")
            page.wait_for_timeout(600)
            m = overflow_of(page)
            ok = m["doc"] <= m["screen"] and m["main"] <= max(m["mainClient"], 1)
            check(f"{label} {width}px 无横向溢出", ok, str(m))


# ─────────────── F12 触摸目标 ───────────────

def hit_box_ok(page, selector, reach=20):
    """按 44px 命中区取四向偏移点，看命中的还是不是这个按钮。"""
    loc = page.locator(selector).first
    loc.scroll_into_view_if_needed()
    page.wait_for_timeout(200)
    box = loc.bounding_box()
    if not box:
        return None, "not visible"
    cx, cy = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    hit = page.evaluate("""([cx, cy, reach, sel]) => {
      const target = document.querySelector(sel);
      const pts = [[cx - reach, cy], [cx + reach, cy], [cx, cy - reach], [cx, cy + reach]];
      return pts.map(([x, y]) => {
        const el = document.elementFromPoint(x, y);
        return !!(el && (el === target || target.contains(el)));
      });
    }""", [cx, cy, reach, selector])
    return hit, f"box={round(box['width'])}x{round(box['height'])} hits={hit}"


def touch_flow(page):
    print("\n===== F12 触摸目标 44px =====")
    page.set_viewport_size({"width": 390, "height": 844})

    cases = [
        ("词表发音按钮", "/student/english/vocab-book?series=powerup", ".vb-play"),
        ("词表掌握勾选", "/student/english/vocab-book?series=powerup", ".vb-know"),
        ("生字本删除角标", "/student/character-book", ".card-delete"),
    ]
    for name, route, sel in cases:
        page.goto(f"{BASE}{route}")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(800)
        if page.locator(sel).count() == 0:
            check(f"{name}存在", False, f"{route} 无 {sel}")
            continue
        hit, detail = hit_box_ok(page, sel)
        check(f"{name}命中区 ≥40px", bool(hit) and all(hit), detail)

    # 情景讲解页节号：总览 → 板块 → 场景，三级都走一遍，scene-dots 只在场景页渲染
    page.goto(f"{BASE}/student/dialogue/intro")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(800)
    if page.locator(".board-head").count():
        page.locator(".board-head").first.click()
        page.wait_for_timeout(1000)
    if page.locator(".cat-card").count():
        page.locator(".cat-card").first.click()
        page.wait_for_timeout(1000)
    if page.locator(".sd").count():
        hit, detail = hit_box_ok(page, ".sd")
        check("情景讲解节号命中区 ≥40px", bool(hit) and all(hit), detail)
    else:
        check("情景讲解节号存在", False, f"无 .sd（当前 {page.url}）")

    # Element Plus small 按钮 / 分页按钮高度
    page.goto(f"{BASE}/student/english/dictation")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(800)
    sizes = page.evaluate("""() => {
      const pick = [...document.querySelectorAll('.el-pagination .el-pager li, .el-pagination .btn-prev, .el-button--small')]
        .filter(e => e.offsetWidth && e.offsetHeight)
        .map(e => ({t: (e.innerText || '').trim().slice(0, 6), w: Math.round(e.getBoundingClientRect().width), h: Math.round(e.getBoundingClientRect().height)}));
      return pick;
    }""")
    small = [s for s in sizes if s["w"] < 44 or s["h"] < 44]
    check("small 按钮与分页均 ≥44px", not small, str(small[:6]))


# ─────────────── F13 长列表快速定位 ───────────────

def locate_flow(page):
    print("\n===== F13 长列表快速定位 =====")
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(f"{BASE}/student/english/wordcards")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(1000)
    units_before = page.locator(".unit-section").count()
    packs_before = page.locator(".pack-card").count()
    chips = page.locator(".unit-chip").count()
    check("词卡包提供单元筛选", chips >= 2, f"{chips} 个 chip（含全部）")
    check("词卡包提供搜索框", page.locator('input[aria-label="搜索单元或单词"]').count() == 1)

    # 折叠：首个单元可收起
    first_title = page.locator(".unit-title").first
    first_name = first_title.locator("span").first.inner_text()
    first_title.click()
    page.wait_for_timeout(250)
    collapsed = page.locator(".pack-grid").first.is_hidden()
    first_title.click()
    page.wait_for_timeout(250)
    check("单元可折叠/展开", collapsed and not page.locator(".pack-grid").first.is_hidden(), first_name)

    # 单元筛选：只留一个单元
    page.locator(".unit-chip").nth(1).click()
    page.wait_for_timeout(300)
    filtered_units = page.locator(".unit-section").count()
    check("按单元筛选生效", 0 < filtered_units < units_before, f"{units_before} → {filtered_units}")
    page.locator(".unit-chip").first.click()
    page.wait_for_timeout(300)

    # 搜索：关键词应缩小结果，无匹配时给空状态
    box = page.locator('input[aria-label="搜索单元或单词"]')
    box.fill("zzzzzz")
    page.wait_for_timeout(400)
    check("搜索无结果给提示", page.locator("text=没有匹配的词卡").count() >= 1,
          f"packs={page.locator('.pack-card').count()}")
    box.fill("")
    page.wait_for_timeout(300)
    check("清空搜索恢复列表", page.locator(".pack-card").count() == packs_before,
          f"{packs_before} → {page.locator('.pack-card').count()}")

    # 拼音首页：突出下一课，其余课程折叠
    page.goto(f"{BASE}/student/pinyin")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(1000)
    body = page.locator("body").inner_text()
    check("拼音首页给出下一课", "下一课" in body or "基础课程全部完成" in body,
          body.splitlines()[0] if body else "")
    toggle = page.locator("button", has_text="查看全部")
    check("拼音首页可展开全部课程", toggle.count() == 1, toggle.first.inner_text() if toggle.count() else "无")


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=CHROME, headless=True)
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    login(page)
    grammar_flow(page)
    vocab_flow(page)
    overflow_flow(page)
    touch_flow(page)
    locate_flow(page)
    ctx.close()
    browser.close()

failed = [r for r in results if not r[1]]
print(f"\n合计 {len(results)} 项，失败 {len(failed)} 项")
for name, _, detail in failed:
    print("FAIL", name, detail)
raise SystemExit(1 if failed else 0)
