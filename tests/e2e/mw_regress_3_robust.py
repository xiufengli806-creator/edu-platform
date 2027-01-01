"""移动端网页回归 3/3：报告第 5 项建议的真机关注点——白屏、断网恢复、软键盘挤压、系统返回、底部安全区。

在 390×844 移动模拟里跑；软键盘用 390×420 视口逼近（安卓键盘弹出约剩 400~440px），
系统返回走顶栏返回键（与安卓物理键共用 router 返回链路）。
"""
from playwright.sync_api import sync_playwright

from _env import BASE, CHROME  # 环境见 tests/e2e/_env.py
ROUTES = ['/portal', '/profile', '/settings', '/student/english', '/student/literacy', '/student/math',
          '/student/english/word-learn', '/student/english/vocab-book?series=powerup', '/student/grammar',
          '/student/grammar/intro', '/student/grammar/intro/noun_02', '/student/grammar/challenge',
          '/student/dialogue', '/student/dialogue/intro/living_room', '/student/dialogue/challenge',
          '/student/pinyin', '/student/pinyin/posters', '/student/characters', '/student/character-book',
          '/student/character-challenge', '/student/stories', '/student/reading', '/student/videos',
          '/student/english/dictation', '/student/english/listening', '/student/english/roleplay',
          '/student/english/practice-home', '/student/english/wordcards',
          '/student/math/calc-daily', '/student/math/practice-home', '/student/math/challenge',
          '/student/math/thinking', '/student/math/thinking/map', '/student/park', '/student/homework',
          '/student/mistakes', '/student/reports', '/student/knowledge-profile', '/student/recommendations']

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


def blank_screen_flow(page):
    print("\n===== 白屏巡检（390×844） =====")
    page.set_viewport_size({"width": 390, "height": 844})
    blanks, fatals = [], []
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e).splitlines()[0][:120]))
    for route in ROUTES:
        errors.clear()
        page.goto(f"{BASE}{route}")
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(250)
        m = page.evaluate("""() => {
          const main = document.querySelector('.mobile-main');
          return {
            textLen: (main ? main.innerText : document.body.innerText).trim().length,
            mainH: main ? main.scrollHeight : 0,
            visible: !!main && main.getBoundingClientRect().height > 100,
          };
        }""")
        if m["textLen"] < 20 or not m["visible"]:
            blanks.append((route, m))
        if errors:
            fatals.append((route, errors[0]))
    check(f"{len(ROUTES)} 条主路由无白屏", not blanks, str(blanks[:3]))
    check("无 JS 未捕获异常", not fatals, str(fatals[:3]))


def offline_flow(page):
    print("\n===== 断网与恢复（词卡包） =====")
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(f"{BASE}/student/english/wordcards")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(800)
    packs_online = page.locator(".pack-card").count()
    check("联网时词卡正常加载", packs_online > 0, f"{packs_online} 张")

    page.route("**/api/v1/**", lambda route: route.abort())
    page.reload()
    page.wait_for_timeout(2500)
    body = page.locator("body").inner_text()
    shell = page.locator(".mobile-main").inner_text()
    check("断网后有明确提示", "网络连接失败" in body, body.strip().splitlines()[0][:60] if body.strip() else "空")
    check("断网不白屏（页面骨架仍在）", len(shell.strip()) >= 8, f"{len(shell.strip())} 字")

    page.unroute("**/api/v1/**")
    page.reload()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(1200)
    packs_back = page.locator(".pack-card").count()
    check("恢复网络后重新加载成功", packs_back == packs_online, f"{packs_online} → {packs_back}")


def safe_area_flow(page):
    print("\n===== 底部安全区 =====")
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(f"{BASE}/student/english")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(800)
    m = page.evaluate("""() => {
      const bar = document.querySelector('.mobile-tabbar');
      const main = document.querySelector('.mobile-main');
      if (!bar || !main) return null;
      const r = bar.getBoundingClientRect();
      const cs = getComputedStyle(bar);
      main.scrollTop = main.scrollHeight;
      const items = [...main.querySelectorAll('button, a, .card, li')].filter(e => e.offsetHeight);
      const last = items[items.length - 1];
      const lr = last ? last.getBoundingClientRect() : null;
      return {
        barBottom: Math.round(r.bottom), barTop: Math.round(r.top), viewportH: window.innerHeight,
        padBottom: cs.paddingBottom, marginBottom: cs.marginBottom,
        barRight: Math.round(r.right), mainRight: Math.round(main.getBoundingClientRect().right),
        lastBottom: lr ? Math.round(lr.bottom) : null,
      };
    }""")
    if not m:
        check("底栏存在", False, "/student/english 无 .mobile-tabbar")
        return
    check("底栏完整落在视口内", m["barBottom"] <= m["viewportH"], str(m))
    check("底栏含安全区内边距", m["padBottom"].replace("px", "") != "0" and "0px" not in m["padBottom"],
          f"padding-bottom={m['padBottom']}")
    check("内容不被底栏遮挡", m["lastBottom"] is None or m["lastBottom"] <= m["barTop"] + 2,
          f"lastBottom={m['lastBottom']} barTop={m['barTop']}")


def system_back_flow(page):
    print("\n===== 系统返回链路（顶栏返回 = 安卓物理键同一入口） =====")
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(f"{BASE}/student/english")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(600)
    # 必须页内点进去：直接输 URL 会重置导航栈，测不到“返回来源”的真实链路
    page.locator("text=随手练").first.click()
    page.wait_for_timeout(1500)
    check("二级页顶栏有返回键", page.locator("button.app-back").count() == 1, page.url)
    page.locator("button.app-back").first.click()
    page.wait_for_timeout(1200)
    check("深层页返回上一级而不是跳首页", page.url.rstrip("/").endswith("/student/english"), page.url)

    # 从乐园入口进入二级页后，返回应回到来源页
    page.goto(f"{BASE}/student/math")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(600)
    entry = page.locator("a, button", has_text="口算")
    if entry.count():
        entry.first.click()
        page.wait_for_timeout(1500)
        before = page.url
        page.locator("button.app-back").first.click()
        page.wait_for_timeout(1200)
        check("从入口进入后返回来处", page.url.rstrip("/").endswith("/student/math"), f"{before} → {page.url}")
    else:
        check("数学乐园有口算入口", False, "未找到口算入口")


def keyboard_flow(page):
    print("\n===== 软键盘挤压（390×420） =====")
    stub = {"questions": [{"expression": "12 + 7 =", "answer": 19, "answer_display": "19"}]}
    page.route("**/api/v1/math/calc/generate", lambda route: route.fulfill(
        status=200, content_type="application/json", json=stub))
    page.set_viewport_size({"width": 390, "height": 420})
    page.goto(f"{BASE}/student/math/calc-daily")
    page.wait_for_load_state("networkidle")
    if page.locator(".el-message-box").count():
        page.locator(".el-message-box__btns button", has_text="重新开始").click()
        page.wait_for_selector(".el-message-box", state="hidden", timeout=8000)
    page.wait_for_selector(".start-btn", timeout=15000)
    page.locator(".start-btn").click()
    page.wait_for_selector(".question-index", timeout=10000)
    page.wait_for_timeout(500)
    m = page.evaluate("""() => {
      const kb = document.querySelector('.keyboard');
      const keys = [...document.querySelectorAll('.key')];
      const conf = document.querySelector('.key-confirm');
      const q = document.querySelector('.question-index');
      const rect = e => e ? e.getBoundingClientRect() : null;
      const k0 = keys.length ? rect(keys[0]) : null;
      const c = rect(conf);
      const hitOk = c ? (() => {
        const el = document.elementFromPoint(c.left + c.width / 2, c.top + c.height / 2);
        return !!(el && (el === conf || conf.contains(el)));
      })() : false;
      return {
        keyboardVisible: kb ? rect(kb).height > 100 : false,
        keyboardBottom: kb ? Math.round(rect(kb).bottom) : null,
        viewportH: window.innerHeight,
        keyH: k0 ? Math.round(k0.height) : 0,
        confirmH: c ? Math.round(c.height) : 0,
        confirmHit: hitOk,
        questionVisible: q ? rect(q).top >= 0 : false,
        pageScroll: document.documentElement.scrollWidth,
      };
    }""")
    check("键盘已渲染", m["keyboardVisible"], str(m))
    # 还有几像素超出时，只要键盘区自己可滚动到底且确认键可点，就不算被裁切
    if m["keyboardBottom"] > m["viewportH"] + 1:
        page.locator(".quiz-phase").first.evaluate("el => el.scrollTop = el.scrollHeight")
        page.wait_for_timeout(300)
        m2 = page.evaluate("() => ({kbBottom: Math.round(document.querySelector('.keyboard').getBoundingClientRect().bottom), vh: window.innerHeight})")
        check("键盘可滚动到全部可见", m2["kbBottom"] <= m2["vh"] + 1, str(m2))
    check("按键高度 ≥40px（键盘挤压下仍可点）", m["keyH"] >= 40, f"{m['keyH']}px")
    check("确认键可命中", m["confirmHit"] and m["confirmH"] >= 40, f"h={m['confirmH']} hit={m['confirmHit']}")
    check("题干仍在可视区", m["questionVisible"])
    page.unroute("**/api/v1/math/calc/generate")


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=CHROME, headless=True)
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
    page = ctx.new_page()
    login(page)
    blank_screen_flow(page)
    safe_area_flow(page)
    system_back_flow(page)
    offline_flow(page)
    keyboard_flow(page)
    ctx.close()
    browser.close()

failed = [r for r in results if not r[1]]
print(f"\n合计 {len(results)} 项，失败 {len(failed)} 项")
for name, _, detail in failed:
    print("FAIL", name, detail)
raise SystemExit(1 if failed else 0)
