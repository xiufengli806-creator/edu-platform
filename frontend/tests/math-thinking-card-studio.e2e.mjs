import { mkdir } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from '/Users/lixiufeng/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs'

const root = dirname(fileURLToPath(import.meta.url))
const shots = join(root, 'artifacts', 'math-thinking-card-studio')
await mkdir(shots, { recursive: true })
const browser = await chromium.launch({ headless: true, executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' })
const page = await browser.newPage({ viewport: { width: 1440, height: 960 } })
const errors = []
let latest = null

page.on('pageerror', (error) => errors.push(error.message))
page.on('console', (message) => { if (message.type() === 'error') errors.push(message.text()) })
await page.route('**/api/v1/**', async (route) => {
  const url = route.request().url()
  const method = route.request().method()
  if (url.includes('/auth/me')) return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ id: 1, username: 'admin', real_name: '教研员', role: 'superadmin' }) })
  if (url.endsWith('/card-courses/admin') && method === 'GET') return route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  if (url.endsWith('/card-courses/drafts') && method === 'POST') {
    const content = route.request().postDataJSON().content
    latest = { id: 'v1', courseId: content.id, version: 1, status: 'draft', content, updatedAt: new Date().toISOString(), publishedAt: null }
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(latest) })
  }
  if (url.includes('/publish') && method === 'POST') {
    latest = { ...latest, status: 'published', publishedAt: new Date().toISOString() }
    return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(latest) })
  }
  if (url.includes('/math-thinking/card-courses')) return route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
  if (url.includes('/math-thinking/progress')) return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ completedLessonIds: [], attempts: {}, hintUses: {}, cardCourseRecords: {}, updatedAt: null, syncedAt: new Date().toISOString() }) })
  return route.fulfill({ status: 200, contentType: 'application/json', body: '{}' })
})
await page.addInitScript(() => {
  localStorage.setItem('token', 'e2e')
  localStorage.setItem('user', JSON.stringify({ id: 1, username: 'admin', real_name: '教研员', role: 'superadmin' }))
})

await page.goto('http://127.0.0.1:5173/admin/math-thinking-cards')
await page.waitForLoadState('networkidle')
await page.getByRole('heading', { name: '数学思维课程生产台' }).waitFor()
if (await page.locator('.catalog>button').count() !== 1) throw Error('默认课程目录应包含排队问题')
if (await page.locator('.section-tabs button').count() !== 5) throw Error('生产台应包含5个内容环节')
if (await page.locator('.catalog').getByText('8 题').count() !== 1) throw Error('排队问题应包含8道分层练习')
await page.getByText('内容结构完整，可以发布。').waitFor()
await page.locator('.editor-bar').getByRole('button', { name: '保存草稿' }).click()
await page.getByText('草稿已保存').waitFor()
await page.locator('.editor-bar').getByRole('button', { name: '发布课程' }).click()
await page.getByText(/已发布，学生端刷新后生效/).waitFor()
await page.waitForTimeout(300)
await page.screenshot({ path: join(shots, '01-studio-desktop.png'), fullPage: true })
const desktop = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth }))
if (desktop.scroll > desktop.client) throw Error(`desktop overflow ${JSON.stringify(desktop)}`)

await page.locator('.editor-bar').getByRole('button', { name: '学生端预览' }).click()
await page.waitForURL('**/student/math/thinking/study-course/queue')
await page.getByRole('heading', { name: '排队问题' }).waitFor()
await page.setViewportSize({ width: 390, height: 844 })
await page.goto('http://127.0.0.1:5173/admin/math-thinking-cards')
await page.waitForLoadState('networkidle')
await page.getByRole('heading', { name: '数学思维课程生产台' }).waitFor()
await page.waitForTimeout(300)
await page.screenshot({ path: join(shots, '02-studio-mobile.png'), fullPage: true })
const mobile = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth }))
if (mobile.scroll > mobile.client) throw Error(`mobile overflow ${JSON.stringify(mobile)}`)
if (errors.length) throw Error(errors.join('\n'))
console.log(JSON.stringify({ catalog: 1, sections: 5, questions: 8, draft: true, publish: true, preview: true, desktop, mobile, errors: 0 }, null, 2))
await browser.close()
