/**
 * 批次C：half/done 账号状态 + 进度恢复 + 跨端 + 移动端布局
 * 运行: cd frontend && node scripts/acceptance-batch-c.mjs
 */
import { readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from '/Users/lixiufeng/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs'

const root = dirname(fileURLToPath(import.meta.url))
const repoRoot = join(root, '..', '..')
const shots = join(repoRoot, 'tmp', 'acceptance', 'math-thinking', 'screenshots')
const { mkdirSync } = await import('node:fs'); mkdirSync(shots, { recursive: true })

const BASE = 'http://127.0.0.1:5173'
const API = 'http://localhost:8000/api/v1'
const { mathThinkingStudyCourses: COURSES } = await import('/tmp/mt-courses.mjs')
const byId = Object.fromEntries(COURSES.map(c => [c.id, c]))
const env = readFileSync(join(repoRoot, 'tmp', 'acceptance', 'math-thinking', 'accounts.env'), 'utf-8')
const password = env.match(/MATH_TEST_PASSWORD=(.+)/)[1].trim()

const R = []
const check = (id, d, p, e = '') => { R.push({ id, p }); console.log(`${p ? '✓' : '✗'} [${id}] ${d}${e ? '  -> ' + e : ''}`) }

async function login(user) {
  const r = await fetch(`${API}/auth/login`, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: `username=${user}&password=${password}` })
  return (await r.json()).access_token
}
const IDS = { math_test_new: '65c889e1-bf0c-405d-a540-a9cc905f2a93', math_test_half: 'd0dcd091-0abd-4f0f-8716-762d9c97aa0b', math_test_done: 'acf3f99f-3b31-4614-96a5-c9ac8be5effb' }

async function newPage(browser, user, { mobile = false } = {}) {
  const ctx = await browser.newContext({ viewport: mobile ? { width: 390, height: 844 } : { width: 1365, height: 900 } })
  const page = await ctx.newPage()
  const errs = []
  page.on('pageerror', e => errs.push(e.message))
  const token = await login(user)
  await page.addInitScript(([t, u, id]) => {
    localStorage.setItem('token', t)
    localStorage.setItem('user', JSON.stringify({ id, username: u, real_name: '验收', role: 'student' }))
  }, [token, user, IDS[user]])
  page._errs = errs
  return { ctx, page, errs }
}
async function goHome(page) { await page.goto(`${BASE}/student/math/thinking`); await page.waitForLoadState('networkidle'); await page.waitForTimeout(900) }
async function tileLabel(page, title) {
  const t = page.locator('.course-tile', { hasText: title })
  return { label: (await t.locator('.course-tile-top i').textContent()).trim(), pct: (await t.locator('.course-tile-meta b').textContent()).trim() }
}

const browser = await chromium.launch({ headless: true, executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' })

// ============ PART 1: half 账号 ============
{
  const { page, ctx } = await newPage(browser, 'math_test_half')
  await goHome(page)
  const expected = { '排队问题': '继续学习', '找规律': '继续学习', '数图形': '继续学习', '和差问题': '继续学习' }
  for (const [title, want] of Object.entries(expected)) {
    const { label } = await tileLabel(page, title)
    check('TC-301', `half "${title}" 显示"${want}"`, label === want, label)
  }
  const rec = await tileLabel(page, '一图四式')
  check('TC-301', 'half 首个未完成课=建议先学', rec.label === '建议先学', rec.label)

  // TC-302 queue 恢复到讲解阶段 1/3
  await page.locator('.course-tile', { hasText: '排队问题' }).click()
  await page.waitForURL('**/study-course/queue'); await page.waitForTimeout(400)
  const explActive = await page.locator('.phase-nav button', { hasText: '知识讲解' }).evaluate(el => el.className.includes('active'))
  const explCount = await page.locator('.study-aside dd').nth(0).textContent()
  check('TC-302', 'half queue 回到讲解阶段且 1/3', explActive && explCount.trim() === '1/3', `aside=${explCount.trim()}`)

  // TC-302 sum-difference 跳过已完成 follow，进入 basic
  await goHome(page)
  await page.locator('.course-tile', { hasText: '和差问题' }).click()
  await page.waitForURL('**/study-course/sum-difference'); await page.waitForTimeout(400)
  const activeTab = await page.locator('.level-tabs button.active strong').textContent()
  check('TC-302', 'half 和差问题 恢复定位到"基础练习"级', activeTab === '基础练习', activeTab)

  // TC-302 count-shapes 已答题答案回显
  await goHome(page)
  await page.locator('.course-tile', { hasText: '数图形' }).click()
  await page.waitForURL('**/study-course/count-shapes'); await page.waitForTimeout(400)
  const phase = await page.locator('.phase-nav button.active strong').textContent()
  let echoOK = true
  if (phase.includes('分层练习')) {
    const q = byId['count-shapes'].questions.filter(x => x.level === 'follow')[0]
    const shown = q.type === 'number' ? await page.locator('.number-answer input').inputValue()
      : await page.locator('.answer-options button.selected').count()
    echoOK = q.type === 'number' ? shown === q.answer : Number(shown) === 1
  }
  check('TC-302', 'half 数图形 恢复练习阶段且首题答案回显', phase.includes('分层练习') && echoOK, phase)

  // TC-305 刷新恢复
  await goHome(page)
  const beforePct = (await tileLabel(page, '数图形')).pct
  await page.reload(); await page.waitForLoadState('networkidle'); await page.waitForTimeout(900)
  const afterPct = (await tileLabel(page, '数图形')).pct
  check('TC-305', 'half 刷新后进度不丢', beforePct === afterPct, `${beforePct}=${afterPct}`)
  if (page._errs.length) console.log('  half JS错误:', page._errs)
  await ctx.close()
}

// ============ PART 2: done 账号 ============
{
  const { page, ctx } = await newPage(browser, 'math_test_done')
  await goHome(page)
  let allDone = true
  for (const c of COURSES) { const { label } = await tileLabel(page, c.title); if (label !== '已完成') { allDone = false; console.log('   非已完成:', c.title, label) } }
  check('TC-303', 'done 16门全部"已完成"', allDone)
  const doneCount = await page.locator('.course-hub-summary b').textContent()
  check('TC-303', 'done 已完成计数=16', doneCount.trim() === '16', doneCount.trim())
  const recommended = await page.locator('.course-tile-top i', { hasText: '建议先学' }).count()
  check('TC-303', 'done 无"建议先学"', recommended === 0, String(recommended))

  // TC-304 done 重新进入 queue (feedback) 并再练一次, completedAt 不被清除
  await page.locator('.course-tile', { hasText: '排队问题' }).click()
  await page.waitForURL('**/study-course/queue'); await page.waitForTimeout(400)
  const onFeedback = await page.locator('.result-hero').count()
  check('TC-304', 'done queue 已完成进入即反馈页', onFeedback === 1)
  // 已答题回显: 再练一次 -> practice -> 首题答案应为已存正确值
  await page.getByRole('button', { name: '再练一次' }).click(); await page.waitForTimeout(300)
  const fq = byId.queue.questions.filter(q => q.level === 'follow')[0]
  const echo = fq.type === 'number' ? await page.locator('.number-answer input').inputValue() : await page.locator('.answer-options button.selected').count()
  const echoOK = fq.type === 'number' ? echo === fq.answer : Number(echo) === 1
  check('TC-304', 'done queue 再练一次已答题回显', echoOK)
  const stillCompleted = await page.evaluate(() => {
    const k = Object.keys(localStorage).find(x => x.startsWith('math-thinking-progress:'))
    return !!JSON.parse(localStorage.getItem(k)).cardCourseRecords['queue'].study.completedAt
  })
  check('TC-304', 'done queue 再练后 completedAt 不被清除', stillCompleted)
  await ctx.close()
}

// ============ PART 3: 跨端/新浏览器上下文恢复 (TC-308) ============
{
  // 全新上下文: localStorage 空, 仅凭 token 从云端拉取 batch B 写入的 math_test_new 进度
  const { page, ctx } = await newPage(browser, 'math_test_new')
  await goHome(page) // 空 localStorage -> initializeProgress fetch remote
  const q = await tileLabel(page, '排队问题')
  const p = await tileLabel(page, '找规律')
  check('TC-308', '新上下文仅凭账号从云端恢复 queue=已完成', q.label === '已完成', q.label)
  check('TC-308', '新上下文仅凭账号从云端恢复 pattern=已完成', p.label === '已完成', p.label)
  await ctx.close()
}

// ============ PART 4: 移动端布局 (TC-310) ============
{
  const { page, ctx } = await newPage(browser, 'math_test_new', { mobile: true })
  const issues = []
  // queue: 讲解页
  await page.goto(`${BASE}/student/math/thinking/study-course/queue`); await page.waitForLoadState('networkidle'); await page.waitForTimeout(500)
  let overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  if (overflow > 2) issues.push(`讲解页横向溢出${overflow}px`)
  // 按钮可点 (读讲解)
  const readBtn = page.getByRole('button', { name: '我读懂了' })
  if (await readBtn.count()) { const bb = await readBtn.first().boundingBox(); if (!bb || bb.height < 30) issues.push('讲解按钮触达过小') }
  await page.screenshot({ path: join(shots, 'C-mobile-queue-explain.png'), fullPage: true })

  // 进入练习页 (done 账号进度满, 用 new 会从头; 直接测 count-shapes 练习)
  await page.goto(`${BASE}/student/math/thinking/study-course/count-shapes`); await page.waitForTimeout(500)
  overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  if (overflow > 2) issues.push(`数图形横向溢出${overflow}px`)
  const asidePct = await page.evaluate(() => { const a = document.querySelector('.study-aside .progress i'); const box = document.querySelector('.study-aside').getBoundingClientRect(); const win = window.innerWidth; return { w: box.width, overflow: box.right > win + 1 } })
  if (asidePct.overflow) issues.push('侧栏溢出视口')
  await page.screenshot({ path: join(shots, 'C-mobile-countshapes.png'), fullPage: true })

  // 桌面对照组
  await page.setViewportSize({ width: 1365, height: 900 }); await page.waitForTimeout(300)
  const deskOverflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)
  await page.screenshot({ path: join(shots, 'C-desktop-countshapes.png'), fullPage: true })
  check('TC-310', '移动端无明显横向溢出/遮挡', issues.length === 0, issues.join('; ') || (deskOverflow <= 2 ? '桌面OK' : `桌面溢出${deskOverflow}`))
  if (page._errs.length) { console.log('  mobile JS错误:', page._errs); }
  await ctx.close()
}

console.log('\n==================== BATCH C SUMMARY ====================')
console.log(`通过 ${R.filter(r => r.p).length}/${R.length}`)
const failed = R.filter(r => !r.p)
if (failed.length) failed.forEach(f => console.log('  ✗', f.id))
await browser.close()
