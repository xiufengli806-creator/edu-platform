import { mkdir } from 'node:fs/promises'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from '/Users/lixiufeng/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/playwright/index.mjs'

const root=dirname(fileURLToPath(import.meta.url)),shots=join(root,'artifacts','math-thinking-queue-card')
await mkdir(shots,{recursive:true})
const browser=await chromium.launch({headless:true,executablePath:'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'})
const page=await browser.newPage({viewport:{width:390,height:844}}),errors=[]
page.on('pageerror',e=>errors.push(e.message));page.on('console',m=>{if(m.type()==='error')errors.push(m.text())})
await page.route('**/api/v1/**',r=>r.fulfill({status:200,contentType:'application/json',body:r.request().url().includes('/auth/me')?JSON.stringify({id:999,username:'student1',real_name:'小满',role:'student'}):'{}'}))
await page.addInitScript(()=>{localStorage.setItem('token','e2e');localStorage.setItem('user',JSON.stringify({id:999,username:'student1',role:'student'}))})
await page.goto('http://127.0.0.1:5173/student/math/thinking/knowledge-card/queue');await page.waitForLoadState('networkidle')
await page.getByRole('heading',{name:'排队问题'}).waitFor()
const mobile=await page.evaluate(()=>({scroll:document.documentElement.scrollWidth,client:document.documentElement.clientWidth}));if(mobile.scroll>mobile.client)throw Error(`mobile overflow ${JSON.stringify(mobile)}`)
if(await page.locator('.queue-nav button').count()!==8)throw Error('card count')
await page.getByRole('button',{name:'6 人'}).click();await page.getByRole('button',{name:'下一张'}).click()
for(const name of ['① 找前面','② 圈自己','③ 看后面'])await page.getByRole('button',{name}).click()
await page.locator('.queue-nav button').nth(4).click();for(let i=0;i<3;i++)await page.locator('.example button').nth(i).click();await page.getByText(/7＋4－1＝10/).waitFor()
await page.locator('.queue-nav button').nth(5).click();const sliders=page.locator('input[type=range]');await sliders.nth(0).fill('4');await sliders.nth(1).fill('1');await page.getByText('6 人',{exact:true}).waitFor()
await page.locator('.queue-nav button').nth(6).click();await page.getByRole('button',{name:'同一个人被数了两次'}).click();await page.getByText(/诊断正确/).waitFor()
await page.locator('.queue-nav button').nth(7).click();await page.getByRole('button',{name:/总人数要算前面的人/}).click();await page.getByText('排队结构已经讲清楚').waitFor();await page.screenshot({path:join(shots,'01-mobile-report.png'),fullPage:true})
await page.setViewportSize({width:1365,height:900});await page.reload();await page.waitForLoadState('networkidle');await page.locator('.queue-nav button').nth(5).click();await page.getByRole('heading',{name:/移动乐乐的位置/}).waitFor();await page.waitForTimeout(300);await page.screenshot({path:join(shots,'02-desktop-lab.png'),fullPage:true})
const desktop=await page.evaluate(()=>({scroll:document.documentElement.scrollWidth,client:document.documentElement.clientWidth}));if(desktop.scroll>desktop.client)throw Error(`desktop overflow ${JSON.stringify(desktop)}`);if(errors.length)throw Error(errors.join('\n'))
console.log(JSON.stringify({cards:8,mobile,desktop,errors:0},null,2));await browser.close()
