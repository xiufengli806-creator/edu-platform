/**
 * 学科场景纹样库（内联 SVG，禁用在线图/大位图）
 *
 * 用法：作为 CSS mask-image，SVG 内形状统一画成实心黑（取 alpha 通道），
 * 实际颜色由宿主层的 background-color（= var(--subject-illustration)）决定，
 * 浓淡由 SceneSurface 的 opacity 控制 —— 因此同一张纹样可跟随任意学科主题色。
 *
 * tile=true  → 可平铺的小图（网格 / 田字格 / 宣纸纤维 / 路线虚线）
 * tile=false → 单张装饰图（量角弧 / 笔画 / 气泡 / 地图节点），贴角 no-repeat
 */

/** 把 SVG 源编码为可直接用于 url() 的 data URL */
function encode(svg: string): string {
  const compact = svg.replace(/\n\s*/g, '').trim()
  return `url("data:image/svg+xml,${encodeURIComponent(compact)}")`
}

export interface SubjectPattern {
  /** 可直接用于 mask-image / background-image 的 url() 值 */
  url: string
  /** 是否平铺 */
  tile: boolean
  /** 平铺单元或画布尺寸（px），供组件定位参考 */
  size: number
}

// ---- 平铺类 ----

const grid: SubjectPattern = {
  tile: true,
  size: 40,
  url: encode(`
    <svg xmlns='http://www.w3.org/2000/svg' width='40' height='40'>
      <path d='M40 0H0V40' fill='none' stroke='black' stroke-width='1'/>
    </svg>`),
}

const tianzige: SubjectPattern = {
  tile: true,
  size: 60,
  url: encode(`
    <svg xmlns='http://www.w3.org/2000/svg' width='60' height='60'>
      <rect x='1' y='1' width='58' height='58' fill='none' stroke='black' stroke-width='1.5'/>
      <path d='M30 2V58M2 30H58' stroke='black' stroke-width='1' stroke-dasharray='4 4' fill='none'/>
    </svg>`),
}

const paper: SubjectPattern = {
  tile: true,
  size: 24,
  url: encode(`
    <svg xmlns='http://www.w3.org/2000/svg' width='24' height='24'>
      <circle cx='4' cy='7' r='0.6' fill='black'/>
      <circle cx='15' cy='3' r='0.5' fill='black'/>
      <circle cx='20' cy='14' r='0.6' fill='black'/>
      <circle cx='9' cy='19' r='0.5' fill='black'/>
    </svg>`),
}

// ---- 装饰类 ----

const route: SubjectPattern = {
  // 虚线路线 + 站点圆点，横向可平铺
  tile: true,
  size: 120,
  url: encode(`
    <svg xmlns='http://www.w3.org/2000/svg' width='120' height='40'>
      <path d='M2 20h116' stroke='black' stroke-width='2' stroke-dasharray='2 8' fill='none' stroke-linecap='round'/>
      <circle cx='20' cy='20' r='4' fill='black'/>
      <circle cx='100' cy='20' r='4' fill='black'/>
    </svg>`),
}

const protractor: SubjectPattern = {
  tile: false,
  size: 160,
  url: encode(`
    <svg xmlns='http://www.w3.org/2000/svg' width='160' height='160' viewBox='0 0 160 160'>
      <path d='M20 140a60 60 0 0 1 120 0' fill='none' stroke='black' stroke-width='3'/>
      <path d='M20 140a60 60 0 0 1 120 0' fill='none' stroke='black' stroke-width='1' transform='scale(0.8) translate(20 22)'/>
      ${Array.from({ length: 7 })
        .map((_, i) => {
          const a = (Math.PI * i) / 6
          const x1 = 80 - 60 * Math.cos(a)
          const y1 = 140 - 60 * Math.sin(a)
          const x2 = 80 - 52 * Math.cos(a)
          const y2 = 140 - 52 * Math.sin(a)
          return `<path d='M${x1.toFixed(1)} ${y1.toFixed(1)}L${x2.toFixed(1)} ${y2.toFixed(1)}' stroke='black' stroke-width='2'/>`
        })
        .join('')}
    </svg>`),
}

const stroke: SubjectPattern = {
  // 一笔书法轨迹
  tile: false,
  size: 140,
  url: encode(`
    <svg xmlns='http://www.w3.org/2000/svg' width='140' height='140' viewBox='0 0 140 140'>
      <path d='M24 110C40 60 78 40 118 30' fill='none' stroke='black' stroke-width='10' stroke-linecap='round'/>
      <path d='M30 116c26-8 54-20 74-40' fill='none' stroke='black' stroke-width='3' stroke-linecap='round' opacity='0.6'/>
    </svg>`),
}

const bubble: SubjectPattern = {
  // 两个对话气泡线稿
  tile: false,
  size: 150,
  url: encode(`
    <svg xmlns='http://www.w3.org/2000/svg' width='150' height='150' viewBox='0 0 150 150'>
      <path d='M18 30h78a10 10 0 0 1 10 10v34a10 10 0 0 1-10 10H52l-18 16V84H18a10 10 0 0 1-10-10V40a10 10 0 0 1 10-10z' fill='none' stroke='black' stroke-width='3'/>
      <path d='M96 84h34a8 8 0 0 1 8 8v22a8 8 0 0 1-8 8h-6v14l-16-14H96' fill='none' stroke='black' stroke-width='3'/>
    </svg>`),
}

const waypoint: SubjectPattern = {
  // 地图路径 + 旗帜节点 + 星点
  tile: false,
  size: 170,
  url: encode(`
    <svg xmlns='http://www.w3.org/2000/svg' width='170' height='170' viewBox='0 0 170 170'>
      <path d='M22 140C60 120 40 70 90 60s40-30 60-34' fill='none' stroke='black' stroke-width='3' stroke-dasharray='2 9' stroke-linecap='round'/>
      <circle cx='22' cy='140' r='6' fill='black'/>
      <circle cx='90' cy='60' r='5' fill='black'/>
      <path d='M150 26v34' stroke='black' stroke-width='3'/>
      <path d='M150 26l-22 8 22 8z' fill='black'/>
      <path d='M60 108l3 7 7 3-7 3-3 7-3-7-7-3 7-3z' fill='black'/>
    </svg>`),
}

const PATTERNS = {
  grid,
  tianzige,
  paper,
  route,
  protractor,
  stroke,
  bubble,
  waypoint,
} satisfies Record<string, SubjectPattern>

export type PatternName = keyof typeof PATTERNS

/** 取纹样定义（未知名称返回 undefined） */
export function getPattern(name?: string | null): SubjectPattern | undefined {
  if (!name) return undefined
  return PATTERNS[name as PatternName]
}

/** 取纹样 url（供直接写进 style 的便捷方法） */
export function pattern(name?: string | null): string | undefined {
  return getPattern(name)?.url
}

/** 支持的纹样名清单，便于校验/提示 */
export const patternNames = Object.keys(PATTERNS) as PatternName[]
