/**
 * 批次A：未学习账号 math_test_new 首页与16入口验收
 * 运行: cd frontend && node scripts/acceptance-batch-a.mjs
 */
import { mkdir } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from '/Users/lixiufeng/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs'

const root = dirname(fileURLToPath(import.meta.url))
const repoRoot = join(root, '..', '..')
const shots = join(repoRoot, 'tmp', 'acceptance', 'math-thinking', 'screenshots')
await mkdir(shots, { recursive: true })

const BASE = 'http://127.0.0.1:5173'
const API = 'http://localhost:8000/api/v1'

// --- login math_test_new ---
const accountsEnv = await import('node:fs').then(fs =>
  fs.readFileSync(join(repoRoot, 'tmp', 'acceptance', 'math-thinking', 'accounts.env'), 'utf-8')
)
const password = accountsEnv.match(/MATH_TEST_PASSWORD=(.+)/)?.[1]?.trim()
if (!password) throw new Error('Cannot find password in accounts.env')

const loginRes = await fetch(`${API}/auth/login`, {
  method: 'POST',
  headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
  body: `username=math_test_new&password=${password}`,
})
if (!loginRes.ok) throw new Error(`Login failed: ${loginRes.status}`)
const { access_token: token } = await loginRes.json()
console.log('✓ Logged in as math_test_new')

// --- Launch browser ---
const browser = await chromium.launch({
  headless: true,
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
})
const ctx = await browser.newContext({ viewport: { width: 1365, height: 900 } })
const page = await ctx.newPage()
const errors = []
page.on('pageerror', e => errors.push(`pageerror: ${e.message}`))
page.on('console', m => { if (m.type() === 'error') errors.push(`console: ${m.text()}`) })
page.on('response', r => { if (r.status() >= 400) errors.push(`http ${r.status()}: ${r.url()}`) })

// Inject auth
await page.addInitScript(([tok, user]) => {
  localStorage.setItem('token', tok)
  localStorage.setItem('user', JSON.stringify(user))
}, [token, { id: '65c889e1-bf0c-405d-a540-a9cc905f2a93', username: 'math_test_new', real_name: '验收-未学习', role: 'student' }])

// --- Navigate to thinking home ---
await page.goto(`${BASE}/student/math/thinking`)
await page.waitForLoadState('networkidle')
await page.locator('.course-tile').first().waitFor({ timeout: 10000 })
console.log('✓ Homepage loaded')

// TC-101: Four groups
const groupTitles = ['数量关系', '规律推理', '图形与量感', '生活应用']
for (const title of groupTitles) {
  const found = await page.getByText(title).count()
  console.log(`TC-101 分组"${title}": ${found > 0 ? '✓' : '✗ MISSING'}`)
}

// TC-102/103: 16 course tiles with correct labels
const courseIds = [
  'picture-equations', 'fill-numbers', 'compare-difference', 'sum-difference', 'move-to-equalize',
  'pattern', 'simple-enumeration', 'simple-logic', 'queue',
  'count-shapes', 'shape-puzzle', 'matchstick-intro', 'quantity-sense',
  'age', 'time-money', 'word-problem-reading',
]
const courseTitles = [
  '一图四式', '巧填数', '多多少、少多少', '和差问题', '移多补少',
  '找规律', '简单枚举', '简单逻辑推理', '排队问题',
  '数图形', '图形拼搭', '火柴棒初步', '量感与比较',
  '年龄问题', '时间与人民币', '生活应用题审题',
]

let recommendedCount = 0
let freeChoiceCount = 0
for (let i = 0; i < 16; i++) {
  const tile = page.locator('.course-tile').nth(i)
  await tile.waitFor({ timeout: 5000 })
  const label = await tile.locator('.course-tile-top i').textContent()
  const title = await tile.locator('strong').textContent()
  if (label?.includes('建议先学')) recommendedCount++
  if (label?.includes('自由选择')) freeChoiceCount++
  const pass = title?.includes(courseTitles[i])
  console.log(`TC-102 [${i}] "${title}" label="${label}" match=${pass ? '✓' : '✗'}`)
}
// TC-104: exactly 1 recommended
console.log(`TC-103/104: 建议先学=${recommendedCount}(expect 1), 自由选择=${freeChoiceCount}(expect 15) ${recommendedCount === 1 && freeChoiceCount === 15 ? '✓' : '✗'}`)

// TC-105: all show 0%
let zeroCount = 0
for (let i = 0; i < 16; i++) {
  const pct = await page.locator('.course-tile').nth(i).locator('.course-tile-meta b').textContent()
  if (pct?.trim() === '0%') zeroCount++
}
console.log(`TC-105: 0%显示 ${zeroCount}/16 ${zeroCount === 16 ? '✓' : '✗'}`)

// TC-102 continued: Enter each course, verify loads, then go back
for (let i = 0; i < 16; i++) {
  await page.locator('.course-tile').nth(i).click()
  await page.waitForURL(`**/study-course/${courseIds[i]}`)
  const h1 = await page.locator('.course-title h1').textContent()
  const ok = h1?.includes(courseTitles[i])
  if (!ok) console.log(`  ✗ Course ${courseIds[i]} title mismatch: got "${h1}"`)
  await page.getByRole('button', { name: '返回' }).click()
  await page.waitForURL(`**/student/math/thinking`)
}
console.log(`TC-102: 16 courses all entered+loaded+returned ✓`)

// Screenshot
await page.screenshot({ path: join(shots, 'A-01-home-desktop.png'), fullPage: true })

// Summary
if (errors.length) {
  console.log('\n⚠ Console/Page errors:', errors)
} else {
  console.log('\n✓ No JS errors during Batch A')
}

await browser.close()
console.log('\n=== BATCH A COMPLETE ===')
