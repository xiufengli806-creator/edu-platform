import { mkdir } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from '/Users/lixiufeng/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs'

const root = dirname(fileURLToPath(import.meta.url))
const screenshots = join(root, 'artifacts', 'math-thinking')
await mkdir(screenshots, { recursive: true })

const browser = await chromium.launch({
  headless: true,
  executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
})

const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 })
const errors = []
let cloudProgress = {
  completedLessonIds: [],
  attempts: {},
  hintUses: {},
  updatedAt: null,
  syncedAt: new Date().toISOString(),
}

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
  if (route.request().url().includes('/math-thinking/progress')) {
    if (route.request().method() === 'PUT') {
      const incoming = route.request().postDataJSON()
      cloudProgress = { ...incoming, syncedAt: new Date().toISOString() }
    }
    await route.fulfill({
      status: 200,
      contentType: 'application/json',
      body: JSON.stringify(cloudProgress),
    })
    return
  }
  await route.fulfill({ status: 200, contentType: 'application/json', body: '{}' })
})

await page.addInitScript(() => {
  localStorage.setItem('token', 'e2e-token')
  localStorage.setItem('user', JSON.stringify({ id: 999, username: 'student1', real_name: '小满', role: 'student' }))
  if (!sessionStorage.getItem('math-thinking-e2e-ready')) {
    localStorage.removeItem('math-thinking-progress:999')
    sessionStorage.setItem('math-thinking-e2e-ready', '1')
  }
})

await page.goto('http://127.0.0.1:5173/student/math/thinking')
await page.waitForLoadState('networkidle')
await page.getByRole('heading', { name: /小满/ }).waitFor()
await page.screenshot({ path: join(screenshots, '01-home-mobile.png'), fullPage: true })

await page.getByRole('button', { name: '看地图' }).click()
await page.waitForURL('**/student/math/thinking/map')
for (const label of ['第 1 关，正好够吗？', '第 2 关，谁多？谁少？', '第 3 关，少了多少？']) {
  if (!(await page.getByRole('button', { name: label }).isEnabled())) {
    throw new Error(`${label} 应允许自由选择`)
  }
}
await page.getByRole('button', { name: '返回' }).click()
await page.waitForURL('**/student/math/thinking')

await page.getByRole('button', { name: '开始探索' }).click()

const cases = [
  { answer: '正好够', carrotClicks: 3, success: '正好够' },
  { answer: '多 1 根', carrotClicks: 3, success: '多 1 根' },
  { answer: '少 1 根', carrotClicks: 3, success: '少 1 根' },
]

for (let level = 0; level < cases.length; level += 1) {
  const item = cases[level]
  await page.getByText('动手试一试').waitFor()
  let clickStart = 0
  if (level === 0) {
    const source = await page.getByRole('button', { name: '胡萝卜 1' }).boundingBox()
    const target = await page.locator('.thinking-rabbit-slot').first().boundingBox()
    if (!source || !target) throw new Error('找不到拖拽目标')
    await page.mouse.move(source.x + source.width / 2, source.y + source.height / 2)
    await page.mouse.down()
    await page.mouse.move(target.x + target.width / 2, target.y + target.height / 2, { steps: 8 })
    await page.mouse.up()
    clickStart = 1
  }
  for (let index = clickStart; index < item.carrotClicks; index += 1) {
    await page.getByRole('button', { name: `胡萝卜 ${index + 1}` }).click()
  }
  await page.getByRole('button', { name: item.answer }).click()
  const checkButton = page.getByRole('button', { name: '检查发现' })
  if (!(await checkButton.isEnabled())) throw new Error(`第 ${level + 1} 关检查按钮未启用`)
  await checkButton.click()
  await page.getByRole('dialog', { name: '答题正确' }).waitFor()
  await page.getByRole('heading', { name: item.success, exact: true }).waitFor()
  if (level === 1) {
    await page.waitForTimeout(500)
    await page.screenshot({ path: join(screenshots, '02-lesson-success-mobile.png'), fullPage: true })
  }
  const finishLabel = level < 2 ? `收下方法卡，进入第 ${level + 2} 关` : '收下方法卡，完成主题'
  await page.getByRole('button', { name: finishLabel }).click()
  if (level === 0) {
    await page.waitForURL('**/student/math/thinking/lesson/match-more')
    await page.getByRole('button', { name: '退出关卡' }).click()
    await page.waitForURL('**/student/math/thinking/map')
    const secondLevel = page.getByRole('button', { name: '第 2 关，谁多？谁少？' })
    if (!(await secondLevel.isEnabled())) throw new Error('完成第一关后，课程地图未解锁第二关')
    await secondLevel.click()
    await page.waitForURL('**/student/math/thinking/lesson/match-more')
  }
}

await page.getByText('沿着思维小路').waitFor()
await page.getByText('3/3 关').waitFor()
await page.screenshot({ path: join(screenshots, '03-map-complete-mobile.png'), fullPage: true })

const progress = await page.evaluate(() => JSON.parse(localStorage.getItem('math-thinking-progress:999') || '{}'))
if (progress.completedLessonIds?.length !== 3) throw new Error('三关完成进度未正确保存')
await page.waitForTimeout(600)
if (cloudProgress.completedLessonIds.length !== 3) throw new Error('三关完成进度未同步到账号')

await page.setViewportSize({ width: 1365, height: 900 })
await page.goto('http://127.0.0.1:5173/student/math/thinking')
await page.waitForLoadState('networkidle')
await page.getByText('已完成 3 关').waitFor()
await page.screenshot({ path: join(screenshots, '04-home-desktop-persisted.png'), fullPage: true })

await page.getByRole('button', { name: '看地图' }).click()
await page.waitForURL('**/student/math/thinking/map')
for (const label of ['第 1 关，5 的数字伙伴', '第 2 关，换个位置还一样吗？', '第 3 关，有序找分法']) {
  if (!(await page.getByRole('button', { name: label }).isEnabled())) {
    throw new Error(`${label} 应允许自由选择`)
  }
}
await page.setViewportSize({ width: 390, height: 844 })
await page.getByRole('button', { name: '第 1 关，5 的数字伙伴' }).click()
await page.waitForURL('**/student/math/thinking/lesson/compose-five')

const compositionCases = [
  { moves: 1, answer: '5 = 2 + 3', success: '5 可以分成 2 和 3' },
  { moves: 3, answer: '6 = 4 + 2', success: '6 可以分成 4 和 2' },
]

for (let level = 0; level < compositionCases.length; level += 1) {
  const item = compositionCases[level]
  for (let move = 0; move < item.moves; move += 1) {
    await page.getByRole('button', { name: '向左移动一颗圆片' }).click()
  }
  if (level === 0) {
    await page.screenshot({ path: join(screenshots, '05-compose-workbench-mobile.png'), fullPage: true })
  }
  await page.getByRole('button', { name: item.answer }).click()
  await page.getByRole('button', { name: '检查发现' }).click()
  await page.getByRole('heading', { name: item.success, exact: true }).waitFor()
  await page.getByRole('button', { name: `收下方法卡，进入第 ${level + 2} 关` }).click()
}

for (const pair of ['记录 1 和 6', '记录 2 和 5', '记录 3 和 4']) {
  await page.getByRole('button', { name: pair }).click()
}
await page.getByRole('button', { name: '左多 1，右少 1' }).click()
await page.getByRole('button', { name: '检查发现' }).click()
await page.getByRole('heading', { name: '左边多 1，右边少 1', exact: true }).waitFor()
await page.getByRole('button', { name: '收下方法卡，完成主题' }).click()
await page.waitForURL('**/student/math/thinking/map')
if (await page.getByText('3/3 关').count() !== 2) throw new Error('两个主题的完成进度显示不正确')
await page.waitForTimeout(600)
if (cloudProgress.completedLessonIds.length !== 6) throw new Error('六关完成进度未同步到账号')

for (const label of ['第 1 关，5 的邻居', '第 2 关，向前跳几格？', '第 3 关，倒着走也会']) {
  if (!(await page.getByRole('button', { name: label }).isEnabled())) {
    throw new Error(`${label} 应允许自由选择`)
  }
}
await page.getByRole('button', { name: '第 1 关，5 的邻居' }).click()
await page.waitForURL('**/student/math/thinking/lesson/number-neighbors')

const numberLineCases = [
  { direction: '向前走一格', moves: 1, answer: '4 和 6', success: '5 的邻居是 4 和 6' },
  { direction: '向前走一格', moves: 3, answer: '向前 3 格', success: '向前走了 3 格' },
  { direction: '向后走一格', moves: 4, answer: '向后 4 格', success: '向后走了 4 格' },
]

for (let level = 0; level < numberLineCases.length; level += 1) {
  const item = numberLineCases[level]
  for (let move = 0; move < item.moves; move += 1) {
    await page.getByRole('button', { name: item.direction }).click()
  }
  if (level === 1) {
    await page.screenshot({ path: join(screenshots, '06-number-track-mobile.png'), fullPage: true })
  }
  await page.getByRole('button', { name: item.answer }).click()
  await page.getByRole('button', { name: '检查发现' }).click()
  await page.getByRole('heading', { name: item.success, exact: true }).waitFor()
  const finishLabel = level < 2 ? `收下方法卡，进入第 ${level + 2} 关` : '收下方法卡，完成主题'
  await page.getByRole('button', { name: finishLabel }).click()
}

await page.waitForURL('**/student/math/thinking/map')
if (await page.getByText('3/3 关').count() !== 3) throw new Error('三个主题的完成进度显示不正确')
await page.waitForTimeout(600)
if (cloudProgress.completedLessonIds.length !== 9) throw new Error('九关完成进度未同步到账号')

for (const label of ['第 1 关，合起来是多少？', '第 2 关，还差几个？', '第 3 关，拿走以后呢？']) {
  if (!(await page.getByRole('button', { name: label }).isEnabled())) {
    throw new Error(`${label} 应允许自由选择`)
  }
}
await page.getByRole('button', { name: '第 1 关，合起来是多少？' }).click()
await page.waitForURL('**/student/math/thinking/lesson/whole-combine')

await page.getByRole('button', { name: /合到一起/ }).click()
await page.getByRole('button', { name: '一共有 5 颗' }).click()
await page.getByRole('button', { name: '检查发现' }).click()
await page.getByRole('heading', { name: '3 和 2 合起来是 5', exact: true }).waitFor()
await page.getByRole('button', { name: '收下方法卡，进入第 2 关' }).click()

await page.getByRole('button', { name: '增加一颗圆片' }).click()
await page.getByRole('button', { name: '增加一颗圆片' }).click()
await page.waitForTimeout(400)
await page.screenshot({ path: join(screenshots, '08-whole-part-mobile.png'), fullPage: true })
await page.getByRole('button', { name: '7 = 4 + 3' }).click()
await page.getByRole('button', { name: '检查发现' }).click()
await page.getByRole('heading', { name: '7 可以分成 4 和 3', exact: true }).waitFor()
await page.getByRole('button', { name: '收下方法卡，进入第 3 关' }).click()

for (let move = 0; move < 3; move += 1) {
  await page.getByRole('button', { name: '拿走一颗' }).click()
}
await page.getByRole('button', { name: '8 - 3 = 5' }).click()
await page.getByRole('button', { name: '检查发现' }).click()
await page.getByRole('heading', { name: '8 拿走 3，还剩 5', exact: true }).waitFor()
await page.getByRole('button', { name: '收下方法卡，完成主题' }).click()

await page.waitForURL('**/student/math/thinking/map')
if (await page.getByText('3/3 关').count() !== 4) throw new Error('四个主题的完成进度显示不正确')
await page.waitForTimeout(600)
if (cloudProgress.completedLessonIds.length !== 12) throw new Error('十二关完成进度未同步到账号')
await page.setViewportSize({ width: 1365, height: 900 })
await page.waitForTimeout(300)
const fourthTheme = page.locator('.thinking-node--4').first()
await fourthTheme.waitFor()
await fourthTheme.scrollIntoViewIfNeeded()
await fourthTheme.screenshot({ path: join(screenshots, '09-whole-part-complete-desktop.png') })

for (const label of ['第 1 关，让天平站平', '第 2 关，盒子里藏了几颗？', '第 3 关，把盒子换一换']) {
  if (!(await page.getByRole('button', { name: label }).isEnabled())) {
    throw new Error(`${label} 应允许自由选择`)
  }
}
await page.setViewportSize({ width: 390, height: 844 })
await page.getByRole('button', { name: '第 1 关，让天平站平' }).click()
await page.waitForURL('**/student/math/thinking/lesson/balance-fill')

await page.getByRole('button', { name: '往右边增加一颗' }).click()
await page.getByRole('button', { name: '往右边增加一颗' }).click()
await page.getByRole('button', { name: '4 = 4' }).click()
await page.getByRole('button', { name: '检查发现' }).click()
await page.getByRole('heading', { name: '4 和 4 一样多', exact: true }).waitFor()
await page.getByRole('button', { name: '收下方法卡，进入第 2 关' }).click()

for (let move = 0; move < 3; move += 1) {
  await page.getByRole('button', { name: '往盒子里增加一颗' }).click()
}
await page.waitForTimeout(500)
await page.screenshot({ path: join(screenshots, '10-equal-balance-mobile.png'), fullPage: true })
await page.getByRole('button', { name: '2 + 4 = 6' }).click()
await page.getByRole('button', { name: '检查发现' }).click()
await page.getByRole('heading', { name: '盒子里有 4 颗', exact: true }).waitFor()
await page.getByRole('button', { name: '收下方法卡，进入第 3 关' }).click()

await page.getByRole('button', { name: '把盒子换成 3 颗' }).click()
await page.getByRole('button', { name: '□ + 2 = 5' }).click()
await page.getByRole('button', { name: '检查发现' }).click()
await page.getByRole('heading', { name: '盒子加 2 表示 5', exact: true }).waitFor()
await page.getByRole('button', { name: '收下方法卡，完成主题' }).click()

await page.waitForURL('**/student/math/thinking/map')
if (await page.getByText('3/3 关').count() !== 5) throw new Error('五个主题的完成进度显示不正确')
await page.waitForTimeout(600)
if (cloudProgress.completedLessonIds.length !== 15) throw new Error('十五关完成进度未同步到账号')
await page.setViewportSize({ width: 1365, height: 900 })
await page.waitForTimeout(300)
const fifthTheme = page.locator('.thinking-node--5').first()
await fifthTheme.waitFor()
await fifthTheme.scrollIntoViewIfNeeded()
await fifthTheme.screenshot({ path: join(screenshots, '11-equal-relation-complete-desktop.png') })

for (const label of ['第 1 关，按颜色收拾好', '第 2 关，换个标准再分', '第 3 关，把结果记下来']) {
  if (!(await page.getByRole('button', { name: label }).isEnabled())) {
    throw new Error(`${label} 应允许自由选择`)
  }
}
await page.setViewportSize({ width: 390, height: 844 })
await page.getByRole('button', { name: '第 1 关，按颜色收拾好' }).click()
await page.waitForURL('**/student/math/thinking/lesson/classify-color')

await page.getByRole('button', { name: '橙色圆形' }).click()
await page.getByRole('button', { name: '放进绿色盒' }).click()
await page.getByText('再看看这块积木的颜色').waitFor()
await page.getByRole('button', { name: '放进橙色盒' }).click()
for (const [item, target] of [
  ['绿色正方形', '放进绿色盒'],
  ['橙色三角形', '放进橙色盒'],
  ['绿色圆形', '放进绿色盒'],
  ['橙色正方形', '放进橙色盒'],
  ['绿色三角形', '放进绿色盒'],
]) {
  await page.getByRole('button', { name: item }).click()
  await page.getByRole('button', { name: target }).click()
}
await page.getByRole('button', { name: '这次按颜色分' }).click()
await page.getByRole('button', { name: '检查发现' }).click()
await page.getByRole('heading', { name: '这次是按颜色分类', exact: true }).waitFor()
await page.getByRole('button', { name: '收下方法卡，进入第 2 关' }).click()

for (const [item, target] of [
  ['橙色圆形', '放进圆形盒'],
  ['绿色正方形', '放进正方形盒'],
  ['橙色三角形', '放进三角形盒'],
  ['绿色圆形', '放进圆形盒'],
  ['橙色正方形', '放进正方形盒'],
  ['绿色三角形', '放进三角形盒'],
]) {
  await page.getByRole('button', { name: item }).click()
  await page.getByRole('button', { name: target }).click()
}
await page.getByRole('button', { name: '换标准，可以重新分' }).click()
await page.getByRole('button', { name: '检查发现' }).click()
await page.getByRole('heading', { name: '换标准，可以重新分类', exact: true }).waitFor()
await page.getByRole('button', { name: '收下方法卡，进入第 3 关' }).click()

for (let index = 0; index < 3; index += 1) await page.getByRole('button', { name: '给球增加一格' }).click()
for (let index = 0; index < 2; index += 1) await page.getByRole('button', { name: '给书增加一格' }).click()
await page.getByRole('button', { name: '给积木增加一格' }).click()
await page.waitForTimeout(500)
await page.screenshot({ path: join(screenshots, '12-classify-record-mobile.png'), fullPage: true })
await page.getByRole('button', { name: '球最多' }).click()
await page.getByRole('button', { name: '检查发现' }).click()
await page.getByRole('heading', { name: '球最多，有 3 个', exact: true }).waitFor()
await page.getByRole('button', { name: '收下方法卡，完成主题' }).click()

await page.waitForURL('**/student/math/thinking/map')
if (await page.getByText('3/3 关').count() !== 6) throw new Error('六个主题的完成进度显示不正确')
await page.getByText('18/ 18 关').waitFor()
await page.waitForTimeout(600)
if (cloudProgress.completedLessonIds.length !== 18) throw new Error('十八关完成进度未同步到账号')
await page.setViewportSize({ width: 1365, height: 900 })
await page.waitForTimeout(300)
const sixthTheme = page.locator('.thinking-node--6').first()
await sixthTheme.waitFor()
await sixthTheme.scrollIntoViewIfNeeded()
await page.locator('.thinking-map__continue').evaluate((element) => { element.style.display = 'none' })
await sixthTheme.screenshot({ path: join(screenshots, '13-semester-complete-desktop.png') })
await page.goto('http://127.0.0.1:5173/student/math/thinking')
await page.waitForLoadState('networkidle')
await page.getByRole('heading', { name: '这段思维小路走完啦', exact: true }).waitFor()
await page.getByRole('button', { name: '查看完整课程地图' }).waitFor()
await page.screenshot({ path: join(screenshots, '14-semester-home-complete-desktop.png'), fullPage: true })

await page.getByRole('button', { name: '看学习报告' }).click()
await page.waitForURL('**/student/math/thinking/report')
await page.getByRole('heading', { name: /小满的/ }).waitFor()
await page.getByText('本阶段尚未安排专项关卡').waitFor()
await page.getByRole('heading', { name: '六张方法卡', exact: true }).waitFor()
await page.waitForTimeout(800)
await page.screenshot({ path: join(screenshots, '15-learning-report-child-desktop.png'), fullPage: true })

await page.context().grantPermissions(['clipboard-read', 'clipboard-write'], { origin: 'http://127.0.0.1:5173' })
await page.setViewportSize({ width: 390, height: 844 })
await page.getByRole('button', { name: '给家长看' }).click()
await page.getByRole('heading', { name: '这阶段，孩子学到的不只是“算对”', exact: true }).waitFor()
await page.getByText('家庭陪练建议').waitFor()
await page.getByRole('button', { name: '复制家长反馈' }).click()
await page.getByRole('button', { name: '已复制家长反馈' }).waitFor()
await page.waitForTimeout(800)
await page.screenshot({ path: join(screenshots, '16-parent-feedback-mobile.png'), fullPage: true })

await browser.close()
if (errors.length) throw new Error(errors.join('\n'))
