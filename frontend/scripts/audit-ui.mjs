import { readdirSync, readFileSync, statSync } from 'node:fs'
import { extname, join, relative } from 'node:path'
import { fileURLToPath } from 'node:url'

const root = fileURLToPath(new URL('../src/', import.meta.url))
const strict = process.argv.includes('--strict')
const extensions = new Set(['.vue', '.ts', '.css'])

function walk(path) {
  return readdirSync(path).flatMap((name) => {
    const target = join(path, name)
    return statSync(target).isDirectory() ? walk(target) : [target]
  })
}

const checks = [
  {
    label: '私有 el-empty',
    pattern: /<el-empty\b/g,
    ceiling: 72,
    suggestion: '改用 components/common/EmptyState.vue',
  },
  {
    label: '直接高风险确认',
    pattern: /ElMessageBox\.confirm|window\.confirm\s*\(/g,
    ceiling: 36,
    ignore: ['composables/useConfirmAction.ts'],
    suggestion: '改用 composables/useConfirmAction.ts',
  },
  {
    label: 'transition: all',
    pattern: /transition\s*:\s*all\b/g,
    ceiling: 101,
    suggestion: '只声明实际需要动画的属性',
  },
  {
    label: '无语义可点 div',
    pattern: /<div\b[^>]*@click\b/g,
    ceiling: 109,
    suggestion: '改用 button/router-link，或补齐键盘语义',
  },
]

const files = walk(root).filter((file) => extensions.has(extname(file)))
let failed = false

console.log('\n墨纸学堂 UI 规范巡检')
console.log('─'.repeat(56))

for (const check of checks) {
  const matches = []
  for (const file of files) {
    const short = relative(root, file)
    if (check.ignore?.includes(short)) continue
    const content = readFileSync(file, 'utf8')
    const count = [...content.matchAll(check.pattern)].length
    if (count > 0) matches.push({ file: short, count })
  }

  const total = matches.reduce((sum, item) => sum + item.count, 0)
  const violatesBaseline = total > check.ceiling
  const violatesStrict = strict && total > 0
  const status = violatesBaseline || violatesStrict ? '✗' : total > 0 ? '△' : '✓'
  console.log(`${status} ${check.label}: ${total}（当前基线上限 ${check.ceiling}）`)
  if (violatesBaseline || violatesStrict) {
    failed = true
    console.log(`  建议：${check.suggestion}`)
    for (const item of matches.slice(0, 8)) console.log(`  - ${item.file}: ${item.count}`)
    if (matches.length > 8) console.log(`  - 其他 ${matches.length - 8} 个文件`)
  }
}

console.log('─'.repeat(56))
console.log(strict ? '模式：严格（不允许任何存量）' : '模式：基线防回归（允许存量，不允许增长）')

if (failed) process.exitCode = 1

