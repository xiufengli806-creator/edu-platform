/**
 * 批次B：完整学习流验收
 * - 代表课 queue：覆盖 讲解门槛/例题逐解锁/空答案disabled/答错反馈/先错后对(attempts=2且错因保留)/提示(hintUsed)/重复提交/反馈页/首页已完成
 * - pattern / picture-equations / sum-difference：完整走完，覆盖 choice+number 混合
 * - 其余 12 门：结构校验（四级 tab 门槛 + 每级 2 题 + 跟进级两题作答）
 * 运行: cd frontend && node scripts/acceptance-batch-b.mjs
 */
import { mkdir, readFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from '/Users/lixiufeng/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs'

const root = dirname(fileURLToPath(import.meta.url))
const repoRoot = join(root, '..', '..')
const shots = join(repoRoot, 'tmp', 'acceptance', 'math-thinking', 'screenshots')
const { mkdirSync } = await import('node:fs')
mkdirSync(shots, { recursive: true })

const BASE = 'http://127.0.0.1:5173'
const API = 'http://localhost:8000/api/v1'
const { mathThinkingStudyCourses: COURSES } = await import('/tmp/mt-courses.mjs')
const byId = Object.fromEntries(COURSES.map(c => [c.id, c]))

// login math_test_new
const env = readFileSync(join(repoRoot, 'tmp', 'acceptance', 'math-thinking', 'accounts.env'), 'utf-8')
const password = env.match(/MATH_TEST_PASSWORD=(.+)/)[1].trim()
const token = await fetch(`${API}/auth/login`, {
  method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  body: `username=math_test_new&password=${password}`,
}).then(r => r.json()).then(j => j.access_token)

const browser = await chromium.launch({ headless: true, executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' })
const ctx = await browser.newContext({ viewport: { width: 1365, height: 900 } })
const page = await ctx.newPage()
const errors = []
page.on('pageerror', e => errors.push('pageerror: ' + e.message))
page.on('console', m => { if (m.type() === 'error' && !m.text().includes('favicon')) errors.push('console: ' + m.text()) })
await page.addInitScript(([t]) => {
  localStorage.setItem('token', t)
  localStorage.setItem('user', JSON.stringify({ id: '65c889e1-bf0c-405d-a540-a9cc905f2a93', username: 'math_test_new', real_name: '验收-未学习', role: 'student' }))
}, [token])

const R = []
// eslint-disable-next-line
const check = (id, desc, pass, extra = '') => { R.push({ id, desc, pass, extra }); console.log(`${pass ? '✓' : '✗'} [${id}] ${desc}${extra ? '  -> ' + extra : ''}`) }

async function enterCourse(id) {
  await page.goto(`${BASE}/student/math/thinking/study-course/${id}`)
  await page.waitForLoadState('networkidle')
  await page.locator('.phase-nav').waitFor()
}
function footerBtn() { return page.locator('.footer-action button') }
async function isOff(loc) { return !(await loc.isEnabled()) }

// read all explanation blocks
async function readAllExplanation(c) {
  const gate = await isOff(footerBtn())
  check('TC-202', `${c.id} 讲解未读完时"进入例题"disabled`, gate)
  for (let i = 0; i < c.explanation.length; i++) {
    await page.getByRole('button', { name: '我读懂了' }).click()
    await page.waitForTimeout(60)
  }
  const en = await footerBtn().isEnabled()
  check('TC-201', `${c.id} 讲解全部读完后可继续`, en)
}
async function revealAllExamples(c) {
  await footerBtn().click(); await page.waitForTimeout(80)
  // gate: practice footer disabled before examples revealed
  check('TC-204', `${c.id} 例题未展开时"开始分层练习"disabled`, await isOff(footerBtn()))
  // 初始态：第1步可点，其余锁住（进入例题阶段、任何点击之前）
  const firstEnabled = await page.locator('.example-steps li').nth(0).locator('button').isEnabled()
  check('TC-203', `${c.id} 例题步骤1初始可点`, firstEnabled)
  for (let i = 1; i < c.example.steps.length; i++) {
    const btn = page.locator('.example-steps li').nth(i).locator('button')
    check('TC-203', `${c.id} 例题步骤${i + 1}初始锁住(disabled)`, await isOff(btn))
  }
  // 逐步解锁展开
  for (let i = 0; i < c.example.steps.length; i++) {
    await page.locator('.example-steps li').nth(i).locator('button').click(); await page.waitForTimeout(50)
  }
  const ansShown = await page.locator('.example-answer').count()
  check('TC-203', `${c.id} 例题全展开出现"规范作答"`, ansShown === 1)
}

async function answerChoice(q, optionId) {
  const idx = q.options.findIndex(o => o.id === optionId)
  await page.locator('.answer-options button').nth(idx).click()
}
async function answerNumber(val) { await page.locator('.number-answer input').fill(String(val)) }
async function submit() { await page.locator('.question-tools .submit').click(); await page.waitForTimeout(80) }
async function feedbackIs(correct) {
  const fb = page.locator('.answer-feedback')
  const mark = await fb.locator('header b').textContent()
  return (correct ? mark.trim() === '✓' : mark.trim() === '×')
}
async function nextQuestion(c) { await footerBtn().click(); await page.waitForTimeout(80) }

let levelIdx = 0, qIdx = 0
function resetIdx() { levelIdx = 0; qIdx = 0 }

// Complete a course fully. edge=true adds wrong-first / hint / resubmit scenarios on queue.
async function completeCourse(id, edge) {
  const c = byId[id]
  resetIdx()
  await enterCourse(id)
  await readAllExplanation(c)
  await revealAllExamples(c)
  await footerBtn().click(); await page.waitForTimeout(120) // enter practice

  // TC-209 empty submit disabled (first question, unanswered)
  check('TC-209', `${id} 空答案提交按钮 disabled`, await isOff(page.locator('.question-tools .submit')))

  for (let li = 0; li < c.levels.length; li++) {
    levelIdx = li
    const qs = c.questions.filter(q => q.level === c.levels[li].id)
    // TC-207 level tab gating: before finishing level 0, tabs 1..3 must not switch when clicked
    if (li === 0) {
      await page.locator('.level-tabs button').nth(2).click(); await page.waitForTimeout(50)
      const stillActive = await page.locator('.level-tabs button').nth(0).evaluate(el => el.className.includes('active'))
      check('TC-207', `${id} 未完成前跳级 tab 被拦截`, stillActive)
    }
    for (let qi = 0; qi < qs.length; qi++) {
      qIdx = qi
      const q = qs[qi]
      const wrongOpt = q.type === 'choice' ? (q.options.find(o => o.id !== q.answer) || {}).id : null
      const wrongNum = String((parseInt(q.answer) || 0) + 1)

      // queue edge scenarios
      const doWrongFirst = edge && li === 0 && qi < 2
      const doHint = edge && ((li === 0 && qi === 0) || (li === 2 && qi === 0))
      if (doHint) { await page.locator('.question-tools button').first().click(); await page.waitForTimeout(40) }
      if (doWrongFirst) {
        if (q.type === 'choice') await answerChoice(q, wrongOpt); else await answerNumber(wrongNum)
        await submit()
        check('TC-210', `${id} ${q.id} 答错显示反馈`, await feedbackIs(false))
        check('TC-210', `${id} ${q.id} 答错时"下一题"disabled`, await isOff(footerBtn()))
      }
      if (q.type === 'choice') await answerChoice(q, q.answer); else await answerNumber(q.answer)
      await submit()
      check('TC-208/210', `${id} ${q.id} 答对反馈✓`, await feedbackIs(true))

      // TC-214 resubmit same correct answer once (queue challenge first question)
      if (edge && li === 3 && qi === 0) {
        await submit() // repeat
        check('TC-214', `${id} ${q.id} 重复提交不改变正确性`, await feedbackIs(true))
      }
      if (qi < qs.length - 1) await nextQuestion(c)
    }
    // finish this level -> advance (footer label may be 进入下一层 or 查看反馈)
    await nextQuestion(c)
  }

  // now on feedback
  await page.waitForTimeout(150)
  const hasHero = await page.locator('.result-hero').count()
  check('TC-215', `${id} 反馈页 result-hero 渲染`, hasHero === 1)
  const metrics = await page.locator('.result-metrics article b').allTextContents()
  check('TC-215', `${id} 反馈页指标`, metrics.length === 4, metrics.join(' | '))
  return c
}

// ---- queue: deep edge flow ----
await completeCourse('queue', true)
// assert localStorage record
const rec = await page.evaluate(() => {
  const key = Object.keys(localStorage).find(k => k.startsWith('math-thinking-progress:'))
  const s = JSON.parse(localStorage.getItem(key))
  return s.cardCourseRecords['queue'].study
})
const fa = rec.practiceAttempts
const f1 = fa['queue-follow-1']
check('TC-212', '先错后对保留 attempts>=2 且 mistakeType', f1.attempts >= 2 && f1.correct && !!f1.mistakeType, `attempts=${f1.attempts} mistake=${f1.mistakeType}`)
check('TC-213', '使用提示记录 hintUsed', f1.hintUsed === true)
const c1 = fa['queue-challenge-1']
check('TC-214', '重复提交 attempts 累加且 correct 不回退', c1.attempts >= 2 && c1.correct === true, `attempts=${c1.attempts}`)
check('TC-215', 'completedLevels 四级齐全', rec.completedLevels.length === 4)
check('TC-215', 'completedAt 已写入', !!rec.completedAt)
await page.screenshot({ path: join(shots, 'B-queue-feedback.png'), fullPage: true })

// TC-217 homepage shows 已完成 for queue
await page.goto(`${BASE}/student/math/thinking`); await page.waitForLoadState('networkidle')
await page.waitForTimeout(1000) // 等待 initializeProgress 远程合并与重渲染
const queueTile = page.locator('.course-tile', { hasText: '排队问题' })
const qlabel = await queueTile.locator('.course-tile-top i').textContent()
check('TC-217', '首页 queue 显示"已完成"', qlabel.includes('已完成'), qlabel)

// ---- other 3 representative courses full flow ----
for (const id of ['pattern', 'picture-equations', 'sum-difference']) {
  await completeCourse(id, false)
}

// ---- structural pass for remaining 12 courses ----
const done = new Set(['queue', 'pattern', 'picture-equations', 'sum-difference'])
const rest = COURSES.map(c => c.id).filter(id => !done.has(id))
for (const id of rest) {
  const c = byId[id]
  resetIdx()
  await enterCourse(id)
  const tabCount = await page.locator('.phase-nav button').count()
  // read explanation + examples
  for (let i = 0; i < c.explanation.length; i++) await page.getByRole('button', { name: '我读懂了' }).click()
  await footerBtn().click()
  for (let i = 0; i < c.example.steps.length; i++) await page.locator('.example-steps li').nth(i).locator('button').click()
  await footerBtn().click(); await page.waitForTimeout(100)
  const levels = await page.locator('.level-tabs button').count()
  // verify follow level has 2 questions by answering both
  const fqs = c.questions.filter(q => q.level === 'follow')
  levelIdx = 0
  let ok = levels === 4 && fqs.length === 2 && tabCount === 4
  for (let qi = 0; qi < fqs.length; qi++) {
    qIdx = qi
    const q = fqs[qi]
    if (q.type === 'choice') await answerChoice(q, q.answer); else await answerNumber(q.answer)
    await submit(); ok = ok && await feedbackIs(true)
    if (qi < fqs.length - 1) await nextQuestion(c)
  }
  check('TC-218', `结构校验 ${c.title}`, ok, `levels=${levels} follow题=${fqs.length}`)
}

console.log('\n==================== BATCH B SUMMARY ====================')
const failed = R.filter(r => !r.pass)
console.log(`通过 ${R.filter(r => r.pass).length}/${R.length}`)
if (failed.length) { console.log('失败项:'); failed.forEach(f => console.log('  ✗', f.id, f.desc, f.extra)) }
if (errors.length) { console.log('JS/控制台错误:'); [...new Set(errors)].forEach(e => console.log('  !', e)) }
await browser.close()
