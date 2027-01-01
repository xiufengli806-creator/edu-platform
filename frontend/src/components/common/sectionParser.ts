/**
 * 讲解内容解析器：把 sections[].content（markdown）拆成结构化块，
 * 供 SectionReader 按形态选用版式。语法、情景对话、知识乐园共用本文件。
 *
 * variant 决定启用哪套版式：
 *   grammar  —— 段内小标题 / 表格 / ✗✓ 对照 / 正文
 *   dialogue —— 上述之外再加：中英对照分组 / 角色气泡 / 词汇 chip / 速查行
 *   park    —— 上述之外再加：原文诵读版式，并把「原文 + 白话」并成一张对照卡
 *   explanation —— 内容是一整篇（HTML 或 markdown），先分节再排句对与口诀
 */

import { marked } from 'marked'

export interface Section {
  type: string
  title: string
  content: string
}

export type Variant = 'grammar' | 'dialogue' | 'park' | 'explanation'

export interface PairLine {
  en: string
  zh: string
  /** 用法补充（讲解侧「This is a boy.（这是一个男孩。）→ 指着面前的一个男孩」这类行尾说明） */
  note?: string
}
export interface Group {
  no: string
  title: string
  lines: PairLine[]
}
export interface Turn {
  speaker: string
  initial: string
  role: number
  text: string
}
export interface Dialogue {
  title: string
  turns: Turn[]
}
export interface Word {
  word: string
  note: string
}
export interface SayRow {
  do: string
  say: string
}
export interface Mistake {
  wrong: string
  right: string
  why: string
}

export type Block =
  | { kind: 'groups'; groups: Group[] }
  | { kind: 'dialogues'; dialogues: Dialogue[] }
  | { kind: 'chips'; words: Word[] }
  | { kind: 'says'; rows: SayRow[] }
  | { kind: 'mistakes'; items: Mistake[] }
  | { kind: 'subhead'; text: string }
  | { kind: 'verse'; lines: string[] }
  | { kind: 'chant'; lines: string[] }
  | { kind: 'table'; html: string }
  | { kind: 'prose'; html: string }

export interface Item {
  type: string
  title: string
  blocks: Block[]
  /** 原始 markdown（合并卡会把几段拼在一起），供朗读等外部逻辑使用 */
  source: string
}

// ---------- 行内文本 ----------

export function escapeHtml(s: string): string {
  return s
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

/**
 * 行内 markdown：先转义再放行 **加粗** 与 `代码`。
 * 不用 marked.parseInline —— 它会原样透出内容里的 HTML 标签，
 * 而这些句子是要进 v-html 的。
 */
export function inlineMd(text: string): string {
  return escapeHtml(text || '')
    .replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
}

/**
 * 先自己处理行内加粗，再交给 marked。
 * marked 按 CommonMark 的 flanking 规则判成对，遇到中文会把相邻的两组加粗
 * `**"殷朝"**或**"殷商"**` 错开配对，渲染出断裂的 <strong>；
 * 事后再补正则已经修不了（星号之间已经插入了标签）。
 * ``` 围栏里是 ASCII 图，不参与替换。
 */
function boldOutsideFences(text: string): string {
  return text
    .split(/(```[\s\S]*?```)/)
    .map((seg) => (seg.startsWith('```') ? seg : seg.replace(/\*\*([^*\n<>]+?)\*\*/g, '<strong>$1</strong>')))
    .join('')
}

function blockMd(text: string): string {
  const html = marked.parse(boldOutsideFences(text), { async: false }) as string
  // 兜底：跨行写法等上面没接住的残留星号
  return html.replace(/\*\*([^*<>]+?)\*\*/g, '<strong>$1</strong>')
}

const FENCE = /^\s*```/
const HEADING = /^#{1,6}\s*(.+)$/
const BULLET = /^[-*•]\s+(.+)$/
const BOLD_LINE = /^\*\*([^*]+)\*\*[:：]?\s*$/
const SPEAKER = /^([A-Za-z][A-Za-z .'\-]{0,20}?)\s*[:：]\s*(.+)$/
const DIVIDER = /^-{3,}$/

function proseOf(text: string): Block {
  return { kind: 'prose', html: blockMd(text) }
}

function isBlank(line: string): boolean {
  return !line || DIVIDER.test(line)
}

/** 去掉行首序号："1. 介绍房间" → { no: '1', title: '介绍房间' } */
function splitNo(title: string): { no: string; title: string } {
  const m = title.match(/^(\d+)[.、]\s*(.+)$/)
  return m ? { no: m[1], title: m[2].trim() } : { no: '', title }
}

/** 中英对照行：优先全角空格，其次两个以上半角空格；无分隔则只留主行 */
function splitPair(raw: string): PairLine {
  const line = raw.trim()
  let parts = line.split('\u3000').map((s) => s.trim()).filter(Boolean)
  if (parts.length < 2) parts = line.split(/\s{2,}/).map((s) => s.trim()).filter(Boolean)
  if (parts.length < 2) return { en: line, zh: '' }
  return { en: parts[0], zh: parts.slice(1).join('　') }
}

// ---------- ✗ / ✓ 错误对照（两种排版、两种解释位置都吃） ----------

function stripLabel(s: string, label: string): string {
  return s.replace(new RegExp(`^(${label})\\s*[:：]\\s*`), '').trim()
}

/** 句尾中文括号里的讲解文字（≥4 字才认，避免吃掉 "…(s)" 这类词尾） */
function tailParen(s: string): { text: string; rest: string } | null {
  const m = s.match(/[（(]([^）)]{4,})[）)]\s*$/)
  return m ? { text: m[1].trim(), rest: s.replace(/[（(][^）)]{4,}[）)]\s*$/, '').trim() } : null
}

function makeMistake(rawWrong: string, rawRight: string): Mistake {
  // 先 trim：按符号切段后会带前导空格，不 trim 则下面的“错误：”标签被 ^ 锚不住
  let wrong = stripLabel(rawWrong.trim().replace(/^❌\s*/, ''), '错误|误')
  let right = stripLabel(rawRight.trim().replace(/^✅\s*/, ''), '正确|对')
  if (/^(错误|正确|对|误)?$/.test(right)) right = ''

  // 解释挂点两侧都见过：语法侧多在 ❌ 行尾，情景对话侧在 ✅ 行尾
  let why = ''
  const w = tailParen(wrong)
  if (w) {
    why = w.text
    wrong = w.rest
  } else {
    const r = tailParen(right)
    if (r) {
      why = r.text
      right = r.rest
    }
  }
  return { wrong: wrong.trim(), right: right.trim(), why }
}

/** 从 start 起收集连续的 ✗/✓ 组；返回下一行下标 */
function collectMistakes(lines: string[], start: number): { items: Mistake[]; next: number } {
  const items: Mistake[] = []
  let i = start
  while (i < lines.length) {
    const line = lines[i].trim()
    if (isBlank(line)) {
      i++
      continue
    }
    // ✅ 开头也起头：语法侧大量止于“✅ 正确…”或“✅ 例句 … ❌ 反例”同行人
    if (!line.startsWith('❌') && !line.startsWith('✅')) break

    const xi = line.indexOf('❌')
    const ki = line.indexOf('✅')
    let wrong = ''
    let right = ''
    if (xi >= 0 && ki >= 0) {
      // 同行两段，按符号位置分配，不管谁在前
      if (ki < xi) {
        right = line.slice(ki, xi)
        wrong = line.slice(xi)
      } else {
        wrong = line.slice(xi, ki)
        right = line.slice(ki)
      }
    } else {
      const solo = line.slice(1)
      const want = xi >= 0 ? '✅' : '❌'
      let paired = ''
      let j = i + 1
      while (j < lines.length && lines[j].trim() === '') j++
      if (lines[j]?.trim().startsWith(want)) {
        paired = lines[j].trim()
        i = j
      }
      if (xi >= 0) {
        wrong = solo
        right = paired
      } else {
        right = solo
        wrong = paired
      }
    }
    items.push(makeMistake(wrong, right))
    i++
  }
  return { items, next: i }
}

// ---------- 表格 ----------

function parseTableRow(line: string): string[] {
  return line
    .trim()
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((c) => c.trim())
}

/** markdown 表格 → 两列时转「想做 › 就说」速查行，否则原样交给 marked */
function tableBlock(mdTable: string, variant: Variant): Block {
  const rows = mdTable
    .split('\n')
    .map(parseTableRow)
    // 分隔行 |---|---| 必须滤掉（join 后带竖线，字符集里要含 |）
    .filter((r) => r.length && !/^[\s|:-]+$/.test(r.join('|')))
  if (variant === 'dialogue' && rows.length > 1 && rows.every((r) => r.length === 2)) {
    return { kind: 'says', rows: rows.slice(1).map((r) => ({ do: r[0], say: r[1] })) }
  }
  // 表格必须拿原始 markdown 去渲染：重组会丢分隔行，marked 就不认它是表格了
  return { kind: 'table', html: blockMd(mdTable) }
}

/** 丢掉 ``` 围栏标记行：情景对话的 ❌/✅ 整段写在围栏里，不剥会漏出多余代码块 */
function stripFences(content: string): string {
  return content
    .split('\n')
    .filter((l) => !FENCE.test(l))
    .join('\n')
}

// ================= 语法侧版式 =================

function parseGrammarBlocks(content: string): Block[] {
  const lines = content.split('\n')
  const blocks: Block[] = []
  let buf: string[] = []

  const flush = () => {
    const text = buf.join('\n').trim()
    buf = []
    if (text) blocks.push(proseOf(text))
  }

  let i = 0
  while (i < lines.length) {
    const line = lines[i].trim()

    if (isBlank(line)) {
      flush()
      i++
      continue
    }

    if (line.startsWith('❌') || line.startsWith('✅')) {
      flush()
      const { items, next } = collectMistakes(lines, i)
      if (items.length) blocks.push({ kind: 'mistakes', items })
      i = next
      continue
    }

    // 表格：连续 | 行整体抽出
    if (line.startsWith('|')) {
      flush()
      const tbl: string[] = []
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        tbl.push(lines[i])
        i++
      }
      blocks.push(tableBlock(tbl.join('\n'), 'grammar'))
      continue
    }

    // 独立加粗行 → 段内小标题，如 **注意：**
    const sub = line.match(BOLD_LINE)
    if (sub) {
      flush()
      blocks.push({ kind: 'subhead', text: sub[1].replace(/[：:]\s*$/, '') })
      i++
      continue
    }

    buf.push(lines[i])
    i++
  }
  flush()
  return blocks.length ? blocks : [proseOf(content)]
}

// ================= 情景对话侧版式 =================

/** 交际规则：### 分组 + 「英文　中文」句对 */
function parseRuleGroups(content: string): Block[] {
  const groups: Group[] = []
  let cur: Group | null = null
  const stray: string[] = []

  const ensure = (): Group => {
    if (!cur) {
      cur = { no: '', title: '', lines: [] }
      groups.push(cur)
    }
    return cur
  }

  for (const raw of content.split('\n')) {
    const line = raw.trim()
    if (isBlank(line) || FENCE.test(line)) continue

    const h = line.match(HEADING)
    if (h) {
      const { no, title } = splitNo(h[1].trim())
      cur = { no, title, lines: [] }
      groups.push(cur)
      continue
    }

    const b = line.match(BULLET)
    if (b) {
      ensure().lines.push(splitPair(b[1]))
      continue
    }

    const bold = line.match(BOLD_LINE)
    if (bold) {
      const { no, title } = splitNo(bold[1].trim())
      cur = { no, title, lines: [] }
      groups.push(cur)
      continue
    }

    // 无列表符号但能拆出中英的行，仍算句对
    const pair = splitPair(line)
    if (pair.zh && /^[A-Za-z]/.test(pair.en)) ensure().lines.push(pair)
    else stray.push(line)
  }

  const usable = groups.filter((g) => g.lines.length || g.title)
  if (!usable.length) return parseGrammarBlocks(content)

  const blocks: Block[] = [{ kind: 'groups', groups: usable }]
  if (stray.length) blocks.push(proseOf(stray.join('\n')))
  return blocks
}

/** 场景对话：**① 情景** + 代码块内的「说话人: 句子」 */
function parseDialogues(content: string): Block[] {
  const dialogues: Dialogue[] = []
  const prose: string[] = []
  let cur: Dialogue | null = null
  let inFence = false
  // 说话人 → 角色位（同一情景内配色稳定，主/客左右分列）
  let roleMap = new Map<string, number>()

  const addTurn = (speaker: string, text: string) => {
    if (!cur) {
      cur = { title: '', turns: [] }
      dialogues.push(cur)
    }
    const dlg = cur
    if (speaker && !roleMap.has(speaker)) roleMap.set(speaker, roleMap.size)
    const role = speaker ? roleMap.get(speaker)! % 3 : 2
    const last = dlg.turns[dlg.turns.length - 1]
    // 无说话人前缀的紧接行属于上一句，避免句子被拆碎
    if (!speaker && last) {
      last.text = `${last.text} ${text}`.trim()
      return
    }
    dlg.turns.push({
      speaker: speaker || '叙述',
      initial: speaker ? speaker.trim()[0].toUpperCase() : '·',
      role,
      text,
    })
  }

  for (const raw of content.split('\n')) {
    const line = raw.trim()

    if (FENCE.test(line)) {
      inFence = !inFence
      continue
    }
    if (inFence) {
      if (!line) continue
      const sp = line.match(SPEAKER)
      if (sp) addTurn(sp[1].trim(), sp[2].trim())
      else addTurn('', line)
      continue
    }

    if (isBlank(line)) continue
    const tag = line.match(BOLD_LINE) || line.match(HEADING)
    if (tag) {
      cur = { title: tag[1].trim(), turns: [] }
      dialogues.push(cur)
      roleMap = new Map()
      continue
    }
    prose.push(line)
  }

  const usable = dialogues.filter((d) => d.turns.length)
  const blocks: Block[] = []
  if (usable.length) blocks.push({ kind: 'dialogues', dialogues: usable })
  if (prose.length) blocks.push(proseOf(prose.join('\n')))
  return blocks.length ? blocks : parseGrammarBlocks(content)
}

/** 地道提示：词汇表行 → chip 墙；表格 → 速查行；其余正文 */
function parseTipDialogue(content: string): Block[] {
  const blocks: Block[] = []
  const prose: string[] = []
  let table: string[] = []

  const flushProse = () => {
    if (!prose.length) return
    blocks.push(proseOf(prose.join('\n')))
    prose.length = 0
  }
  const flushTable = () => {
    if (!table.length) return
    blocks.push(tableBlock(table.join('\n'), 'dialogue'))
    table = []
  }

  for (const raw of content.split('\n')) {
    const line = raw.trim()

    if (line.startsWith('|')) {
      flushProse()
      table.push(line)
      continue
    }
    flushTable()
    if (isBlank(line)) continue

    const vocab = line.match(/^(?:词汇表|核心词汇|Words)\s*[:：]\s*(.+)$/)
    if (vocab) {
      const words = vocab[1]
        .split(/[·•、]/)
        .map((s) => s.trim())
        .filter(Boolean)
        .map((s) => {
          const m = s.match(/^(.*?)[（(]([^）)]+)[）)]\s*$/)
          return m ? { word: m[1].trim(), note: m[2].trim() } : { word: s, note: '' }
        })
      if (words.length) {
        flushProse()
        blocks.push({ kind: 'chips', words })
        continue
      }
    }
    prose.push(line)
  }
  flushTable()
  flushProse()
  return blocks.length ? blocks : parseGrammarBlocks(content)
}

function parseDialogueSection(sec: Section): Block[] {
  const content = (sec.content || '').trim()
  if (!content) return []
  switch (sec.type) {
    case 'rule':
      return parseRuleGroups(content)
    case 'example':
      return parseDialogues(content)
    case 'tip':
      return parseTipDialogue(content)
    case 'mistake':
      // ✗✓ 收集器已兼容同行/分行两种排版，只需先去掉围栏
      return parseGrammarBlocks(stripFences(content))
    default:
      break
  }
  if (/^\s*\|/m.test(content)) return parseTipDialogue(content)
  const firstSpeaker = content.split('\n').find((l) => l.includes(':'))
  if (firstSpeaker && SPEAKER.test(firstSpeaker.trim())) return parseDialogues(content)
  return parseGrammarBlocks(content)
}

// ================= 知识乐园侧版式 =================

const QUOTE = /^>\s?(.*)$/

/** 原文诵读：把 > 引用行抽成诵读块，剩下的照常走正文 */
function parseParkOriginal(content: string): Block[] {
  const lines: string[] = []
  const rest: string[] = []
  for (const raw of content.split('\n')) {
    const line = raw.trim()
    const q = line.match(QUOTE)
    if (q) {
      const text = q[1].trim()
      if (text) lines.push(text)
    } else if (line) {
      rest.push(line)
    }
  }
  const blocks: Block[] = []
  if (lines.length) blocks.push({ kind: 'verse', lines })
  if (rest.length) blocks.push(...parseGrammarBlocks(rest.join('\n')))
  return blocks.length ? blocks : parseGrammarBlocks(content)
}

function parseParkSection(sec: Section): Block[] {
  const content = (sec.content || '').trim()
  if (!content) return []
  if (sec.type === 'original') return parseParkOriginal(content)
  // 乐园的 ``` 围栏里是井田格、政权树这类 ASCII 图，不能剥，当代码块展出
  return parseGrammarBlocks(content)
}

/** 「原文诵读」后面紧跟的「白话意思」并成一张对读卡（库里 13 对全部相邻） */
function mergeParkPairs(items: Item[]): Item[] {
  const out: Item[] = []
  for (let i = 0; i < items.length; i++) {
    const cur = items[i]
    const next = items[i + 1]
    if (cur.type === 'original' && next?.type === 'translation') {
      out.push({
        type: cur.type,
        title: cur.title,
        source: [cur.source, next.source].filter(Boolean).join('\n\n'),
        blocks: [
          ...cur.blocks,
          { kind: 'subhead', text: '白话意思' },
          ...next.blocks,
        ],
      })
      i++
      continue
    }
    out.push(cur)
  }
  return out
}

// ================= 知识讲解侧版式 =================

const CJK = /[\u4e00-\u9fff]/
// 行首的装饰符号（✅ ✨ 💡 ～），刻意不含 * # > - 这些 markdown 标记
const LEAD_MARK = /^[^0-9A-Za-z\u4e00-\u9fff*#>_-]+/
const HTML_HEAD = /^<h[23][^>]*>([\s\S]*?)<\/h[23]>$/
const HTML_ITEM = /^<div class="[a-z]+-item"[^>]*>([\s\S]*?)<\/div>$/
const HTML_P = /^<p[^>]*>([\s\S]*?)<\/p>$/
const TAG_RUN = /<(code|strong|b|em|span|p)[^>]*>([\s\S]*?)<\/\1>/g

/** 讲解卡片没有 type 字段，按标题关键词判，色板和标签跟着类型走 */
const EX_TYPES: [RegExp, string][] = [
  [/易错|错误|容易错|注意/, 'mistake'],
  [/建议|贴士|小技巧|秘诀/, 'tip'],
  [/词汇|单词|词语/, 'word'],
  [/拼读|发音/, 'phonics'],
  [/句型/, 'pattern'],
  [/例句|示例|例题/, 'example'],
  [/课文|故事|对话/, 'story'],
  [/跨学科/, 'cross'],
  [/文学/, 'lit'],
  [/规则|法则|方法|步骤/, 'rule'],
]

function exTypeOf(title: string): string {
  for (const [re, t] of EX_TYPES) if (re.test(title)) return t
  return 'body'
}

/** 取标签内文本：讲解库里存的是整页 HTML，必须先实体还原 */
function plainText(html: string): string {
  return (html || '')
    .replace(/<[^>]*>/g, '')
    .replace(/&nbsp;/g, ' ')
    .replace(/&quot;/g, '"')
    .replace(/&#0?39;|&apos;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&amp;/g, '&')
    .replace(/\s+/g, ' ')
    .trim()
}

function stripMarks(line: string): string {
  return line.replace(LEAD_MARK, '').trim()
}

/** 「英文在前、中文在后」才算句对；中文在前的规则句留给正文，不强行左右分栏 */
function isEnLead(s: string): boolean {
  const t = stripMarks((s || '').trim())
  return !!t && /^[A-Za-z]/.test(t) && !CJK.test(t)
}

function exPair(raw: string): PairLine | null {
  const line = (raw || '').trim()
  const arrow = line.indexOf('→')
  if (arrow > 0) {
    const en = line.slice(0, arrow).trim()
    const zh = line.slice(arrow + 1).trim()
    if (isEnLead(en) && CJK.test(zh)) return { en, zh }
  }
  const m = line.match(/^(.*?)[（(]([^）)]*)[）)]\s*(.*)$/)
  if (m && CJK.test(m[2] || '') && isEnLead(m[1])) {
    return { en: m[1].trim(), zh: m[2].trim(), note: m[3].replace(/^[→:：、,，]\s*/, '').trim() }
  }
  return null
}

/** 一个 item 里的标签串：第一个标签是主行，其余拼成释义 */
function htmlPair(inner: string): PairLine | null {
  const runs: string[] = []
  const re = new RegExp(TAG_RUN.source, 'g')
  let m: RegExpExecArray | null
  while ((m = re.exec(inner))) {
    const text = plainText(m[2])
    if (text) runs.push(text)
  }
  if (!runs.length) return null
  return { en: runs[0], zh: runs.slice(1).join(' ') }
}

/** 独立加粗行 / # 标题 → 卡片标题；过长的当段内小标题 */
const MAX_TITLE = 24

function exHead(line: string): string {
  const h = line.match(HEADING)
  if (h) return h[1].trim()
  const b = stripMarks(line).match(BOLD_LINE)
  if (b) return b[1].replace(/[：:]\s*$/, '').trim()
  return ''
}

function newChunk(): { title: string; lines: string[] } {
  return { title: '', lines: [] }
}

/**
 * 一整篇讲解内容切成节：库里一半是 HTML（<h3> + item div），一半是 markdown。
 * HTML 按 <h3> 切；markdown 按标题行 / 独立加粗行切，切不动就整篇一节。
 */
export function explainSections(content: string): Section[] {
  const text = (content || '').trim()
  if (!text) return []
  const isHtml = /^\s*</.test(text)
  const out: Section[] = []
  let cur = newChunk()

  const push = () => {
    const body = cur.lines.join('\n').trim()
    if (cur.title || body) {
      out.push({ type: exTypeOf(cur.title), title: cur.title, content: body })
    }
    cur = newChunk()
  }

  for (const raw of text.split('\n')) {
    const line = raw.trim()
    // markdown 的空行是分段依据，得带着；HTML 的空行没有意义
    if (!line) {
      if (!isHtml) cur.lines.push('')
      continue
    }
    const head = isHtml ? line.match(HTML_HEAD) : null
    if (head) {
      push()
      cur.title = plainText(head[1])
      continue
    }
    if (isHtml) {
      // HTML 侧只留内容行，容器 div（rules / word-list 等）直接丢弃
      if (HTML_ITEM.test(line) || HTML_P.test(line)) cur.lines.push(line)
      continue
    }
    const title = exHead(line)
    if (title && title.length <= MAX_TITLE) {
      push()
      cur.title = title
      continue
    }
    cur.lines.push(line)
  }
  push()
  // 只有标题、没有正文的节不占一张卡（讲解正文首行常是与页面大标题重复的 ####）；
  // 但整篇都是空节时原样返回，避免页面空白。
  const filled = out.filter((s) => s.content.trim())
  return filled.length ? filled : out
}

/** HTML 一节：item → 句对墙，编号 <p> → 分步列表 */
function parseExplanationHtml(content: string): Block[] {
  const pairs: PairLine[] = []
  const steps: Group[] = []
  for (const raw of content.split('\n')) {
    const line = raw.trim()
    const it = line.match(HTML_ITEM)
    if (it) {
      const p = htmlPair(it[1])
      if (p) pairs.push(p)
      continue
    }
    const p = line.match(HTML_P)
    if (p) {
      const { no, title } = splitNo(plainText(p[1]))
      if (title) steps.push({ no, title, lines: [] })
    }
  }
  const blocks: Block[] = []
  if (pairs.length) blocks.push({ kind: 'groups', groups: [{ no: '', title: '', lines: pairs }] })
  if (steps.length) blocks.push({ kind: 'groups', groups: steps })
  return blocks
}

/** markdown 一节：句对成组、> 引用成口诀块，其余交回 marked */
function parseExplanationMd(content: string): Block[] {
  const lines = content.split('\n')
  const blocks: Block[] = []
  const para: string[] = []
  const pairs: PairLine[] = []
  const chant: string[] = []

  const flushPairs = () => {
    if (!pairs.length) return
    blocks.push({ kind: 'groups', groups: [{ no: '', title: '', lines: pairs.splice(0) }] })
  }
  const flushPara = () => {
    const t = para.join('\n').trim()
    para.length = 0
    if (t) blocks.push(proseOf(t))
  }
  const flushChant = () => {
    if (!chant.length) return
    blocks.push({ kind: 'chant', lines: chant.splice(0) })
  }
  const flushAll = () => {
    flushPairs()
    flushChant()
    flushPara()
  }

  let i = 0
  while (i < lines.length) {
    const line = lines[i].trim()

    if (isBlank(line)) {
      flushAll()
      i++
      continue
    }
    // 讲解侧大量用「✅ 记住：…」开头讲道理，只有同行出现 ❌ 才当错对处理
    if ((line.startsWith('❌') || line.startsWith('✅')) && line.includes('❌')) {
      flushAll()
      const { items, next } = collectMistakes(lines, i)
      if (items.length && next > i) {
        blocks.push({ kind: 'mistakes', items })
        i = next
        continue
      }
    }
    if (line.startsWith('|')) {
      flushAll()
      const tbl: string[] = []
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        tbl.push(lines[i])
        i++
      }
      blocks.push(tableBlock(tbl.join('\n'), 'explanation'))
      continue
    }
    const q = line.match(QUOTE)
    if (q) {
      flushPairs()
      flushPara()
      const t = q[1].trim()
      if (t) chant.push(t)
      i++
      continue
    }
    // 被分节判成“太长不当标题”的标题行，这里降级成段内小标题
    if (exHead(line)) {
      flushAll()
      blocks.push({ kind: 'subhead', text: exHead(line) })
      i++
      continue
    }
    const b = line.match(BULLET)
    if (b) {
      const p = exPair(b[1])
      if (p) {
        flushPara()
        flushChant()
        pairs.push(p)
        i++
        continue
      }
    }
    para.push(lines[i])
    i++
  }
  flushAll()
  return blocks.length ? blocks : [proseOf(content)]
}

function parseExplanationSection(sec: Section): Block[] {
  const content = (sec.content || '').trim()
  if (!content) return []
  try {
    if (/^\s*</.test(content)) {
      const blocks = parseExplanationHtml(content)
      if (blocks.length) return blocks
    }
    return parseExplanationMd(content)
  } catch {
    return [proseOf(content)]
  }
}

// ---------- 入口 ----------

export function parseSections(sections: Section[] | undefined, variant: Variant): Item[] {
  const list = sections || []
  let items: Item[] = list.map((sec) => {
    const source = sec.content || ''
    let blocks: Block[] = []
    try {
      if (variant === 'dialogue') blocks = parseDialogueSection(sec)
      else if (variant === 'park') blocks = parseParkSection(sec)
      else if (variant === 'explanation') blocks = parseExplanationSection(sec)
      else blocks = parseGrammarBlocks(source.trim())
    } catch {
      // 单条内容解析异常不能拖垮整页
      const text = source.trim()
      blocks = text ? [proseOf(text)] : []
    }
    return { type: sec.type, title: sec.title || '', blocks, source }
  })
  if (variant === 'park') items = mergeParkPairs(items)
  return items
}

// ---------- 听力原文 ----------

export interface TranscriptLine {
  speaker: string
  role: number
  text: string
}

// 行首的说话人标记：Mike: … / Shop assistant：…
const SPK_LINE = /^([A-Za-z][A-Za-z .]{0,14}?)[：:]\s*(.*)$/

/**
 * 把听力原文切成可渲染的行
 * - 对话（每行都带说话人）：一行一句，同一个说话人固定同一个 role，用来分左右侧
 * - 独白：先并成整篇再按句切，两句一行，避免整段糊成一坨
 */
export function parseTranscript(raw: string): { dialogue: boolean; lines: TranscriptLine[] } {
  const text = (raw || '').trim()
  if (!text) return { dialogue: false, lines: [] }

  const rows = text.split('\n').map((l) => l.trim()).filter(Boolean)
  const hits = rows.map((l) => SPK_LINE.exec(l))
  // 只有一行带说话人的（比如 "Note: …"）不算对话，免得把独白拆歪
  const dialogue = rows.length > 1 && hits.filter(Boolean).length >= rows.length - 1

  if (dialogue) {
    const roles = new Map<string, number>()
    const lines: TranscriptLine[] = []
    rows.forEach((l, i) => {
      const m = hits[i]
      const body = (m ? m[2] : l).trim()
      if (!body) return
      const spk = m ? m[1].trim() : ''
      if (spk && !roles.has(spk)) roles.set(spk, roles.size)
      lines.push({ speaker: spk, role: spk ? (roles.get(spk) ?? 0) : 0, text: body })
    })
    return { dialogue: true, lines }
  }

  const joined = rows.join(' ')
  const sentences = joined.match(/[^.!?]+[.!?]+|\S[^.!?]*$/g) || [joined]
  const lines: TranscriptLine[] = []
  for (let i = 0; i < sentences.length; i += 2) {
    const body = sentences.slice(i, i + 2).join(' ').trim()
    if (body) lines.push({ speaker: '', role: 0, text: body })
  }
  return { dialogue: false, lines }
}

// ---------- 导出（Word / PDF）用的线性大纲 ----------

export type OutlineNode =
  | { t: 'head'; text: string }
  | { t: 'sub'; text: string }
  | { t: 'pairs'; rows: { en: string; zh: string; note: string }[] }
  | { t: 'steps'; items: string[] }
  | { t: 'chant'; lines: string[] }
  | { t: 'mm'; items: { wrong: string; right: string; why: string }[] }
  | { t: 'table'; head: string[]; rows: string[][] }
  | { t: 'text'; text: string }

// 导出文本里没有 markdown 记号：屏幕上靠 inlineMd 还原，落到文档就得先摘掉
function outText(s: string): string {
  return plainText(s).replace(/\*\*|__|`/g, '')
}

/** marked 生成的表格 HTML 拆成表头 + 数据行（docx 与 PDF 都得重排，不能整块塞 HTML） */
function tableCells(html: string): { head: string[]; rows: string[][] } {
  const head: string[] = []
  const rows: string[][] = []
  const trRe = /<tr[^>]*>([\s\S]*?)<\/tr>/gi
  let tr: RegExpExecArray | null
  while ((tr = trRe.exec(html))) {
    const cellRe = /<t([dh])[^>]*>([\s\S]*?)<\/t\1>/gi
    const cells: string[] = []
    let isHead = false
    let c: RegExpExecArray | null
    while ((c = cellRe.exec(tr[1]))) {
      if (c[1].toLowerCase() === 'h') isHead = true
      cells.push(outText(c[2]))
    }
    if (!cells.some((x) => x)) continue
    if (isHead && !head.length) head.push(...cells)
    else rows.push(cells)
  }
  return { head, rows }
}

/**
 * marked 的正文 HTML 只认 h2/h3/p/ol/ul 这几种壳。
 * 有序列表要按原顺序补回编号，否则「分三步走」落到文档里就成了不分先后的圆点。
 */
function proseNodes(html: string): OutlineNode[] {
  const out: OutlineNode[] = []
  const blockRe = /<(ol|ul)[^>]*>([\s\S]*?)<\/\1>|<(h[23]|p)[^>]*>([\s\S]*?)<\/\3>/gi
  let m: RegExpExecArray | null
  while ((m = blockRe.exec(html))) {
    if (m[1]) {
      const listRe = /<li[^>]*>([\s\S]*?)<\/li>/gi
      const items: string[] = []
      let li: RegExpExecArray | null
      while ((li = listRe.exec(m[2]))) {
        const text = outText(li[1])
        if (text) items.push(text)
      }
      if (!items.length) continue
      if (m[1] === 'ol') out.push({ t: 'steps', items: items.map((x, i) => `${i + 1}. ${x}`) })
      else out.push(...items.map((x): OutlineNode => ({ t: 'text', text: '• ' + x })))
      continue
    }
    const text = outText(m[4])
    if (!text) continue
    out.push({ t: m[3][0] === 'h' ? 'sub' : 'text', text })
  }
  if (!out.length) {
    const text = outText(html)
    if (text) out.push({ t: 'text', text })
  }
  return out
}

function mergeSteps(nodes: OutlineNode[]): OutlineNode[] {
  const out: OutlineNode[] = []
  for (const n of nodes) {
    const prev = out[out.length - 1]
    if (n.t === 'steps' && prev && prev.t === 'steps') prev.items.push(...n.items)
    else out.push(n)
  }
  return out
}

/**
 * 把整篇讲解内容压成线性大纲，供 Word / PDF 导出使用。
 * 屏幕版式和文档版式共用同一个 parser，导出的时候才不会把 <div> 或 ** 当文字打出来。
 */
export function outlineOf(content: string): OutlineNode[] {
  const items = parseSections(explainSections(content), 'explanation')
  const out: OutlineNode[] = []
  for (const it of items) {
    const title = outText(it.title)
    if (title) out.push({ t: 'head', text: title })
    for (const b of it.blocks) {
      if (b.kind === 'groups') {
        for (const g of b.groups) {
          if (g.lines.length) {
            out.push({
              t: 'pairs',
              rows: g.lines.map((l) => ({ en: outText(l.en), zh: outText(l.zh), note: outText(l.note || '') })),
            })
          } else if (g.title) {
            out.push({ t: 'steps', items: [`${g.no ? g.no + '. ' : ''}${outText(g.title)}`] })
          }
        }
      } else if (b.kind === 'chant') {
        out.push({ t: 'chant', lines: b.lines.map(outText) })
      } else if (b.kind === 'mistakes') {
        out.push({
          t: 'mm',
          items: b.items.map((m) => ({ wrong: outText(m.wrong), right: outText(m.right), why: outText(m.why) })),
        })
      } else if (b.kind === 'subhead') {
        const text = outText(b.text)
        if (text) out.push({ t: 'sub', text })
      } else if (b.kind === 'table') {
        const { head, rows } = tableCells(b.html)
        if (head.length || rows.length) out.push({ t: 'table', head, rows })
      } else if (b.kind === 'prose') {
        out.push(...proseNodes(b.html))
      } else if (b.kind === 'dialogues') {
        out.push({
          t: 'steps',
          items: b.dialogues.flatMap((d) => d.turns.map((t) => `${t.speaker ? t.speaker + ': ' : ''}${outText(t.text)}`)),
        })
      } else if (b.kind === 'chips') {
        out.push({ t: 'text', text: b.words.map((w) => (w.note ? `${w.word} ${w.note}` : w.word)).join('、') })
      } else if (b.kind === 'says') {
        out.push({ t: 'steps', items: b.rows.map((r) => outText(`${r.do} → ${r.say}`)) })
      } else {
        out.push({ t: 'text', text: outText(b.lines.join('\n')) })
      }
    }
  }
  return mergeSteps(out)
}
