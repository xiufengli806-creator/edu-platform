import { mkdir } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from '/Users/lixiufeng/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs'

const root = dirname(fileURLToPath(import.meta.url))
const screenshots = join(root, 'artifacts', 'math-thinking-knowledge-card')
await mkdir(screenshots, { recursive: true })

const browser = await chromium.launch({
  headless: true,
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
})
const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 })
const errors = []

page.on('pageerror', (error) => errors.push(`pageerror: ${error.message}`))
page.on('console', (message) => {
  if (message.type() === 'error') errors.push(`console: ${message.text()}`)
})

await page.route('**/api/v1/**', async (route) => {
  if (route.request().url().includes('/auth/me')) {
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify({ id: 999, username: 'student1', real_name: '小满', role: 'student' }),
    })
    return
  }
  await route.fulfill({ status: 200, contentType: 'application/json', body: '{}' })
})

await page.addInitScript(() => {
  localStorage.setItem('token', 'e2e-token')
  localStorage.setItem('user', JSON.stringify({ id: 999, username: 'student1', real_name: '小满', role: 'student' }))
})

await page.goto('http://127.0.0.1:5173/student/math/thinking/knowledge-card')
await page.waitForLoadState('networkidle')
await page.getByRole('heading', { name: '数一数与比多少' }).waitFor()

const mobileWidth = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth }))
if (mobileWidth.scroll > mobileWidth.client) throw new Error(`移动端发生横向滚动：${JSON.stringify(mobileWidth)}`)
if (await page.locator('.kc-rail button').count() !== 8) throw new Error('知识卡导航不是 8 张')

await page.getByRole('button', { name: /胡萝卜/ }).first().click()
await page.getByRole('button', { name: '下一张' }).click()
for (let index = 1; index <= 3; index += 1) {
  await page.getByRole('button', { name: `配第 ${index} 根胡萝卜` }).click()
}
await page.getByText('还剩').waitFor()

await page.locator('.kc-rail button').nth(4).click()
for (const label of ['点我看这一步', '点我看这一步', '点我看这一步']) {
  await page.getByRole('button', { name: label }).first().click()
}
await page.getByText('还有 2 只小鸟没配到').waitFor()

await page.locator('.kc-rail button').nth(5).click()
const sliders = page.locator('input[type="range"]')
await sliders.nth(0).fill('2')
await sliders.nth(1).fill('6')
await page.getByText('蜂蜜多，比小熊多 4 罐。').waitFor()

await page.locator('.kc-rail button').nth(6).click()
await page.getByRole('button', { name: '把队伍长短当成数量多少' }).click()
await page.getByText('诊断正确：被间距骗了').waitFor()

await page.locator('.kc-rail button').nth(7).click()
await page.getByRole('button', { name: /我先一个对一个配/ }).click()
await page.getByText('给家长的学习小结').waitFor()
await page.screenshot({ path: join(screenshots, '01-mobile-parent-report.png'), fullPage: true })

await page.setViewportSize({ width: 1365, height: 900 })
await page.reload()
await page.waitForLoadState('networkidle')
await page.locator('.kc-rail button').nth(5).click()
await page.getByRole('heading', { name: '改变数量，方法还管用吗？' }).waitFor()
await page.waitForTimeout(350)
await page.screenshot({ path: join(screenshots, '02-desktop-variation-lab.png'), fullPage: true })
const desktopWidth = await page.evaluate(() => ({ scroll: document.documentElement.scrollWidth, client: document.documentElement.clientWidth }))
if (desktopWidth.scroll > desktopWidth.client) throw new Error(`桌面端发生横向滚动：${JSON.stringify(desktopWidth)}`)

if (errors.length) throw new Error(errors.join('\n'))
console.log(JSON.stringify({ cards: 8, mobileWidth, desktopWidth, errors: 0 }, null, 2))
await browser.close()
