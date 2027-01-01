/**
 * 更新日志（changelog）解析与渲染
 *
 * 背景：
 * - 新版本发布后 changelog 带真实换行（### 标题 / - 条目）；
 * - 历史版本发布脚本曾把换行压成空格（tr '\n' ' '），线上存在大量单行文本，
 *   如 "### 本次更新 - 修复xxx - 新增yyy"。解析器需兼容两种形态。
 */

export interface ChangelogGroup {
  heading: string
  items: string[]
}

/** 解析为分组结构；兼容多行 markdown 与被压扁的单行文本 */
export function parseChangelog(raw: string): ChangelogGroup[] {
  if (!raw || !raw.trim()) return []

  let text = raw.replace(/[\r\u200b]/g, '').trim()
  // 单行文本：在 "###" 与 " - " 分隔处还原换行（中文描述里极少出现独立 " - "）
  if (!text.includes('\n')) {
    text = text
      .replace(/(?<!^)###\s*/g, '\n### ')
      .replace(/ - (?=\S)/g, '\n- ')
  }

  const groups: ChangelogGroup[] = []
  let cur: ChangelogGroup | null = null
  const ensure = () => {
    if (!cur) {
      cur = { heading: '更新内容', items: [] }
      groups.push(cur)
    }
    return cur
  }

  for (const line of text.split('\n')) {
    const l = line.trim()
    if (!l || /^-{3,}$/.test(l)) continue
    const heading = l.match(/^#{2,4}\s*(.+)$/)
    if (heading) {
      cur = { heading: heading[1].trim(), items: [] }
      groups.push(cur)
      continue
    }
    const item = l.match(/^[-*]\s+(.+)$/)
    if (item) {
      ensure().items.push(item[1].trim())
    } else {
      ensure().items.push(l)
    }
  }
  return groups
}

function esc(s: string): string {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}

/**
 * 渲染为带样式的 HTML（弹窗与页内展示共用）。
 * 全部使用内联样式 + CSS 变量（带 fallback），可安全注入 ElMessageBox。
 */
export function renderChangelogHtml(raw: string): string {
  const groups = parseChangelog(raw)
  if (!groups.length) {
    return '<div style="font-size:13px;color:var(--text-secondary,#64748b)">修复问题，优化体验</div>'
  }
  return groups
    .map((g) => {
      const heading = `
        <div style="display:flex;align-items:center;gap:6px;margin:0 0 6px">
          <span style="width:3px;height:12px;border-radius:2px;background:linear-gradient(180deg,#fbbf24,#f97316)"></span>
          <span style="font-size:13px;font-weight:800;color:var(--color-primary,#b45309)">${esc(g.heading)}</span>
        </div>`
      const items = g.items
        .map(
          (i) => `
        <div style="display:flex;gap:7px;margin:4px 0;font-size:13px;line-height:1.65;color:var(--text-secondary,#475569)">
          <span style="flex-shrink:0;color:#f97316;font-size:11px;line-height:1.9">●</span>
          <span>${esc(i)}</span>
        </div>`
        )
        .join('')
      return `<div style="margin-bottom:10px">${heading}${items}</div>`
    })
    .join('')
}
