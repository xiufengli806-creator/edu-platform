import { mkdir } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from '/Users/lixiufeng/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs'

const root = dirname(fileURLToPath(import.meta.url))
const shots = join(root, 'artifacts', 'math-thinking-study-course')
await mkdir(shots, { recursive: true })

const browser = await chromium.launch({
  headless: true,
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
})
const page = await browser.newPage({ viewport: { width: 1365, height: 900 } })
const errors = []
let cloudProgress = {
  completedLessonIds: [], attempts: {}, hintUses: {}, cardCourseRecords: {}, updatedAt: null,
  syncedAt: new Date().toISOString(),
}

page.on('pageerror', (error) => errors.push(error.message))
page.on('console', (message) => {
  if (message.type() === 'error') errors.push(message.text())
})
await page.route('**/api/v1/**', async (route) => {
  const url = route.request().url()
  if (url.includes('/auth/me')) {
    return route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ id: 1001, username: 'study-child', real_name: '小满', role: 'student' }),
    })
  }
  if (url.includes('/math-thinking/progress')) {
    if (route.request().method() === 'PUT') {
      cloudProgress = { ...route.request().postDataJSON(), syncedAt: new Date().toISOString() }
    }
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(cloudProgress) })
  }
  if (url.includes('/math-thinking/card-courses')) {
    return route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  }
  return route.fulfill({ status: 200, contentType: 'application/json', body: '{}' })
})
await page.addInitScript(() => {
  localStorage.setItem('token', 'e2e')
  localStorage.setItem('user', JSON.stringify({ id: 1001, username: 'study-child', real_name: '小满', role: 'student' }))
  localStorage.removeItem('math-thinking-progress:1001')
})

await page.goto('http://127.0.0.1:5173/student/math/thinking/knowledge-course/queue')
await page.waitForLoadState('networkidle')
await page.getByRole('heading', { name: '排队问题' }).waitFor()
if (await page.locator('.phase-nav button').count() !== 4) throw Error('学习阶段不是 4 个')

for (let index = 0; index < 3; index += 1) await page.getByRole('button', { name: '我读懂了' }).click()
await page.getByRole('button', { name: /进入例题精讲/ }).click()
for (let index = 0; index < 4; index += 1) await page.locator('.example-steps button').nth(index).click()
await page.getByText('7＋4－1＝10（人）', { exact: true }).waitFor()
await page.getByRole('button', { name: /开始分层练习/ }).click()

async function submitChoice(label, { wrongFirst } = {}) {
  if (wrongFirst) {
    await page.getByRole('button', { name: wrongFirst, exact: true }).click()
    await page.getByRole('button', { name: '提交答案' }).click()
    await page.getByText('这一步还需要再想想').waitFor()
  }
  await page.getByRole('button', { name: label, exact: true }).click()
  await page.getByRole('button', { name: '提交答案' }).click()
  await page.getByText('回答正确').waitFor()
  await page.locator('.footer-action button').click()
}

async function submitNumber(value) {
  await page.locator('.number-answer input').fill(value)
  await page.getByRole('button', { name: '提交答案' }).click()
  await page.getByText('回答正确').waitFor()
  await page.locator('.footer-action button').click()
}

await submitChoice('7 人', { wrongFirst: '8 人' })
await submitNumber('10')
await submitChoice('第 5')
await submitNumber('9')
await submitChoice('8 人')
await submitNumber('5')
await submitChoice('10 人')
await submitNumber('8')

await page.getByText('本次掌握度').waitFor()
await page.getByRole('heading', { name: '重复计算自己' }).waitFor()
await page.getByText(/孩子完成了“排队问题”学习/).waitFor()
await page.waitForTimeout(700)
await page.screenshot({ path: join(shots, '01-feedback-desktop.png'), fullPage: true })

const desktop = await page.evaluate(() => ({
  scroll: document.documentElement.scrollWidth,
  client: document.documentElement.clientWidth,
}))
if (desktop.scroll > desktop.client) throw Error(`desktop overflow ${JSON.stringify(desktop)}`)

const saved = await page.evaluate(() => JSON.parse(localStorage.getItem('math-thinking-progress:1001') || '{}'))
const study = saved.cardCourseRecords?.queue?.study
if (Object.keys(study?.practiceAttempts || {}).length !== 8) throw Error('未记录全部 8 题')
if (study.practiceAttempts['queue-follow-1'].attempts !== 2) throw Error('未记录重做次数')
if (study.practiceAttempts['queue-follow-1'].mistakeType !== 'double-self') throw Error('未记录具体错因')
if (!study.completedAt) throw Error('未记录课程完成时间')

await page.setViewportSize({ width: 390, height: 844 })
await page.getByText('本次掌握度').waitFor()
await page.screenshot({ path: join(shots, '02-feedback-mobile.png'), fullPage: true })
const mobile = await page.evaluate(() => ({
  scroll: document.documentElement.scrollWidth,
  client: document.documentElement.clientWidth,
}))
if (mobile.scroll > mobile.client) throw Error(`mobile overflow ${JSON.stringify(mobile)}`)
if (!cloudProgress.cardCourseRecords?.queue?.study) throw Error('学习记录未同步至账号')
if (errors.length) throw Error(errors.join('\n'))

console.log(JSON.stringify({
  phases: 4,
  explanationSections: 3,
  exampleSteps: 4,
  practiceQuestions: Object.keys(study.practiceAttempts).length,
  retryTracked: study.practiceAttempts['queue-follow-1'].attempts,
  mistakeTracked: study.practiceAttempts['queue-follow-1'].mistakeType,
  cloudSync: true,
  desktop,
  mobile,
  errors: 0,
}, null, 2))
await browser.close()
