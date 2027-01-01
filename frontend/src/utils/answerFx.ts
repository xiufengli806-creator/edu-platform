/**
 * 答题即时特效层 — 全局单例 DOM + 纯 CSS 动画，不引入任何 npm 依赖
 *
 * 与 soundEffects 共用同一份设置存储（localStorage: edu-sound-settings），
 * 新增档位 answerFx：'off' | 'light' | 'full'
 *   full  = 迸星 + 全屏彩纸 + 数字人鼓励（默认，华丽档）
 *   light = 只保留徽章与抖动/红闪，不放粒子（学习机性能或晕动时切换）
 *   off   = 全部不渲染（仅音效，由调用方负责）
 *
 * 系统开启"减弱动态效果"时自动降级为 light，避免无视无障碍偏好。
 */
import foxTeacher from '@/assets/digital-human/fox-teacher-bust.png'
import { getSoundSettings, setSoundSettings, type AnswerFxLevel } from '@/utils/soundEffects'

const STYLE_ID = 'answer-fx-style'
const LAYER_ID = 'answer-fx-layer'
/** 同屏特效节点上限：超过则丢弃最老的，防止长时间刷题导致 DOM 堆积 */
const MAX_NODES = 140
/** 彩纸节流窗口，避免连续点击把屏幕埋了 */
const CONFETTI_THROTTLE = 400

/** 彩纸/迸星配色：沿用产品色板（同 ListeningPractice.CONFETTI_COLORS） */
const FX_COLORS = ['#12b3a6', '#7c6cf6', '#f6a609', '#22c07a', '#f2637a', '#4aa3ff']

const CHEERS = ['太棒了！', '答对了！', '真厉害！', '完全正确！', '很好，继续保持！']
const ENCOURAGE = ['没关系，再看看～', '差一点点，加油！', '想一想再来一次～', '错题也是收获！']
const CHEER_EMOJI = ['🎉', '👏', '🌟', '✨', '🏆']

let lastConfettiAt = 0
let cheerSeed = 0

export type { AnswerFxLevel }

function readLevel(): AnswerFxLevel {
  return getSoundSettings().answerFx || 'full'
}

/** 设置档位（供设置页调用，与音效共用同一份设置存储） */
export function setAnswerFxLevel(level: AnswerFxLevel) {
  setSoundSettings({ answerFx: level })
}

export function getAnswerFxLevel(): AnswerFxLevel {
  return readLevel()
}

/** 用户是否偏好减少动效 */
function prefersReduceMotion(): boolean {
  return typeof window !== 'undefined' && !!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
}

/** 当前实际生效档位 */
function effectiveLevel(): AnswerFxLevel {
  const lv = readLevel()
  if (lv === 'off') return 'off'
  if (prefersReduceMotion() && lv === 'full') return 'light'
  return lv
}

function layer(): HTMLElement | null {
  if (typeof document === 'undefined') return null
  let el = document.getElementById(LAYER_ID)
  if (!el) {
    el = document.createElement('div')
    el.id = LAYER_ID
    document.body.appendChild(el)
  }
  if (!document.getElementById(STYLE_ID)) {
    const style = document.createElement('style')
    style.id = STYLE_ID
    style.textContent = CSS_TEXT
    document.head.appendChild(style)
  }
  return el
}

/** 甩掉最老的节点，保住同屏节点数上限 */
function trim(root: HTMLElement) {
  while (root.children.length > MAX_NODES) root.removeChild(root.firstElementChild as ChildNode)
}

/** 生成一个特效节点，duration 后自动回收 */
function spawn(root: HTMLElement, cls: string, duration: number): HTMLElement {
  const el = document.createElement('div')
  el.className = cls
  root.appendChild(el)
  trim(root)
  window.setTimeout(() => el.remove(), duration)
  return el
}

/** 取锚点元素中心坐标；无锚点时落在屏幕中部偏上（视线落点） */
function anchorPoint(anchor?: HTMLElement | null): { x: number; y: number } {
  if (anchor && anchor.getBoundingClientRect) {
    const r = anchor.getBoundingClientRect()
    if (r.width || r.height) return { x: r.left + r.width / 2, y: r.top + r.height / 2 }
  }
  return { x: window.innerWidth / 2, y: window.innerHeight * 0.42 }
}

// ============ 对外效果 ============

/** 答对：绿色光环 + ✓ 徽章 +（full）迸星 */
export function fxCorrect(anchor?: HTMLElement | null, opts?: { streak?: number }) {
  const lv = effectiveLevel()
  if (lv === 'off') return
  const root = layer()
  if (!root) return
  const { x, y } = anchorPoint(anchor)

  const ring = spawn(root, 'fx-ring ok', 620)
  ring.style.left = `${x}px`
  ring.style.top = `${y}px`

  const badge = spawn(root, 'fx-badge ok', 900)
  badge.style.left = `${x}px`
  badge.style.top = `${y}px`
  badge.textContent = '✓'

  if (lv === 'full') burst(root, x, y, opts?.streak && opts.streak >= 3 ? 12 : 8)
}

/**
 * 锚点抖动 + 红闪。
 * 用 Web Animations API 而不是加 class：答题后选项的 class 会被 Vue 重新 patch（对错高亮），
 * 注入的动画类会被冲掉，抖动就失效了；WAAPI 走独立的 animation 通道，不受 class 变化影响。
 */
function shakeAnchor(anchor: HTMLElement) {
  anchor.dataset.fxWrong = '1'
  if (typeof anchor.animate === 'function') {
    anchor.animate(
      [
        { transform: 'translateX(0)' },
        { transform: 'translateX(-7px)' },
        { transform: 'translateX(6px)' },
        { transform: 'translateX(-4px)' },
        { transform: 'translateX(3px)' },
        { transform: 'translateX(0)' },
      ],
      { duration: 460, easing: 'ease-in-out' }
    )
    anchor.animate(
      [
        { boxShadow: '0 0 0 0 rgba(220, 38, 38, 0.55)' },
        { boxShadow: '0 0 0 14px rgba(220, 38, 38, 0)' },
      ],
      { duration: 620, easing: 'ease-out' }
    )
  } else {
    // 极老内核兜底：退回类名（可能被 Vue patch 冲掉，只是少个动效）
    anchor.classList.remove('fx-shake', 'fx-flash-no')
    void anchor.offsetWidth
    anchor.classList.add('fx-shake', 'fx-flash-no')
  }
  window.setTimeout(() => delete anchor.dataset.fxWrong, 700)
}

/** 答错：锚点抖动 + 红闪 + ✗ 徽章 */
export function fxWrong(anchor?: HTMLElement | null) {
  const lv = effectiveLevel()
  if (lv === 'off') return
  const root = layer()
  if (!root) return
  const { x, y } = anchorPoint(anchor)

  const badge = spawn(root, 'fx-badge no', 820)
  badge.style.left = `${x}px`
  badge.style.top = `${y}px`
  badge.textContent = '✗'

  if (anchor && anchor.dataset) {
    shakeAnchor(anchor)
  } else {
    const ring = spawn(root, 'fx-ring no', 560)
    ring.style.left = `${x}px`
    ring.style.top = `${y}px`
  }
}

/** 迸发小星星（星形用文字字符，零图片零 svg，学习机友好） */
function burst(root: HTMLElement, x: number, y: number, count: number) {
  for (let i = 0; i < count; i++) {
    const el = document.createElement('span')
    el.className = 'fx-star'
    el.textContent = i % 3 === 0 ? '✦' : '★'
    el.style.color = FX_COLORS[i % FX_COLORS.length]
    const ang = (Math.PI * 2 * i) / count + Math.random() * 0.4
    const dist = 46 + Math.random() * 40
    el.style.setProperty('--tx', `${Math.cos(ang) * dist}px`)
    el.style.setProperty('--ty', `${Math.sin(ang) * dist}px`)
    el.style.left = `${x}px`
    el.style.top = `${y}px`
    root.appendChild(el)
    window.setTimeout(() => el.remove(), 760)
  }
  trim(root)
}

/** 连击角标：右上角 🔥 x N，答错时由调用方 resetCombo 清除 */
export function fxCombo(streak: number) {
  if (effectiveLevel() === 'off' || streak < 2) return
  const root = layer()
  if (!root) return
  const old = root.querySelector('.fx-combo')
  if (old) old.remove()
  const el = spawn(root, `fx-combo${streak >= 5 ? ' hot' : ''}`, 1400)
  el.textContent = `🔥 连对 ${streak}`
}

export function resetCombo() {
  const root = document.getElementById(LAYER_ID)
  root?.querySelector('.fx-combo')?.remove()
}

/**
 * 全屏彩纸：只在过关/全对/连击满 5 时放，避免每题都炸屏
 * big 用于过关（更密更久），small 用于连击庆祝
 */
export function fxConfetti(size: 'small' | 'big' = 'big') {
  if (effectiveLevel() !== 'full') return
  const now = Date.now()
  if (now - lastConfettiAt < CONFETTI_THROTTLE) return
  lastConfettiAt = now

  const root = layer()
  if (!root) return
  const pieces = size === 'big' ? 40 : 24
  const wrap = document.createElement('div')
  wrap.className = 'fx-confetti'
  for (let i = 0; i < pieces; i++) {
    const p = document.createElement('span')
    p.className = 'fx-piece'
    p.style.left = `${(i * 6.3 + ((i * 37) % 9)) % 100}%`
    p.style.background = FX_COLORS[i % FX_COLORS.length]
    p.style.animationDelay = `${(((i * 53) % 10) / 25) * 0.6}s`
    p.style.animationDuration = `${0.9 + ((i * 17) % 5) / 10}s`
    p.style.transform = `rotate(${(i * 47) % 360}deg)`
    wrap.appendChild(p)
  }
  root.appendChild(wrap)
  window.setTimeout(() => wrap.remove(), size === 'big' ? 2000 : 1600)
}

/**
 * 数字人鼓励气泡：狐狸老师 + 一句话，3 秒自动收
 * 不依赖页面是否渲染 DigitalTeacher 组件，所以任何闯关页都能用
 * @param placement 气泡位置：默认右下（bottom: 84px）；口算这类下半屏全是数字键盘的页面
 *                  传 'top' 改到左上，否则气泡正好压在末排按键和「确认」键上
 */
export function fxCheer(kind: 'ok' | 'no', text?: string, placement: 'bottom' | 'top' = 'bottom') {
  if (effectiveLevel() === 'off') return
  const root = layer()
  if (!root) return

  const pool = kind === 'ok' ? CHEERS : ENCOURAGE
  const msg = text || pool[cheerSeed++ % pool.length]
  const emoji = CHEER_EMOJI[(kind === 'ok' ? cheerSeed : 0) % CHEER_EMOJI.length]

  const old = root.querySelector('.fx-cheer')
  if (old) old.remove()

  const el = document.createElement('div')
  el.className = `fx-cheer ${kind}${placement === 'top' ? ' at-top' : ''}`
  el.innerHTML =
    `<img class="fx-cheer-face" src="${foxTeacher}" alt="" draggable="false" />` +
    `<span class="fx-cheer-bubble">${emoji} ${msg}</span>`
  root.appendChild(el)
  window.setTimeout(() => el.remove(), 2600)
  trim(root)
}

/** 路由切换兜底：清掉所有残留特效节点 */
export function clearAnswerFx() {
  const root = document.getElementById(LAYER_ID)
  if (root) root.innerHTML = ''
}

// ============ 样式（注入一次，全局生效） ============

const CSS_TEXT = `
#${LAYER_ID} { position: fixed; inset: 0; pointer-events: none; z-index: 9998; overflow: hidden; }
#${LAYER_ID} .fx-ring {
  position: absolute; width: 28px; height: 28px; margin: -14px 0 0 -14px; border-radius: 50%;
  border: 3px solid var(--color-success, #16a34a); animation: fxRing 0.6s ease-out forwards;
}
#${LAYER_ID} .fx-ring.no { border-color: var(--color-danger, #dc2626); }
@keyframes fxRing { to { transform: scale(3.2); opacity: 0; } }

#${LAYER_ID} .fx-badge {
  position: absolute; margin: -22px 0 0 -22px; width: 44px; height: 44px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  font-size: 24px; font-weight: 700; color: #fff; animation: fxBadge 0.9s ease-out forwards;
  box-shadow: 0 4px 14px rgba(0, 0, 0, 0.18);
}
#${LAYER_ID} .fx-badge.ok { background: var(--color-success, #16a34a); }
#${LAYER_ID} .fx-badge.no { background: var(--color-danger, #dc2626); }
@keyframes fxBadge {
  0% { transform: scale(0.4) translateY(0); opacity: 0; }
  28% { transform: scale(1.15) translateY(-6px); opacity: 1; }
  70% { transform: scale(1) translateY(-16px); opacity: 1; }
  100% { transform: scale(0.9) translateY(-30px); opacity: 0; }
}

#${LAYER_ID} .fx-star {
  position: absolute; margin: -8px 0 0 -8px; font-size: 16px; line-height: 1;
  animation: fxStar 0.72s cubic-bezier(0.22, 0.8, 0.3, 1) forwards;
}
@keyframes fxStar {
  0% { transform: translate(0, 0) scale(0.4); opacity: 1; }
  100% { transform: translate(var(--tx), var(--ty)) scale(1.1) rotate(180deg); opacity: 0; }
}

.fx-shake { animation: fxShake 0.5s cubic-bezier(0.36, 0.07, 0.19, 0.97) !important; }
@keyframes fxShake {
  10%, 90% { transform: translateX(-2px); }
  20%, 80% { transform: translateX(4px); }
  30%, 50%, 70% { transform: translateX(-7px); }
  40%, 60% { transform: translateX(7px); }
}
.fx-flash-no { animation: fxShake 0.5s cubic-bezier(0.36, 0.07, 0.19, 0.97), fxDanger 0.6s ease-out !important; }
@keyframes fxDanger {
  0% { box-shadow: 0 0 0 0 rgba(220, 38, 38, 0.55); }
  100% { box-shadow: 0 0 0 14px rgba(220, 38, 38, 0); }
}

#${LAYER_ID} .fx-combo {
  position: absolute; top: 12px; right: 14px; padding: 6px 12px; border-radius: 999px;
  background: rgba(21, 32, 43, 0.86); color: #fff; font-size: 14px; font-weight: 600;
  animation: fxCombo 1.4s ease-out forwards;
}
#${LAYER_ID} .fx-combo.hot { background: linear-gradient(135deg, #f6a609, #f2637a); }
@keyframes fxCombo {
  0% { transform: translateY(-10px) scale(0.8); opacity: 0; }
  18% { transform: translateY(0) scale(1.06); opacity: 1; }
  78% { opacity: 1; }
  100% { transform: translateY(6px); opacity: 0; }
}

#${LAYER_ID} .fx-confetti { position: absolute; inset: 0; overflow: hidden; }
#${LAYER_ID} .fx-piece {
  position: absolute; top: -14px; width: 9px; height: 14px; border-radius: 2px; opacity: 0.92;
  animation-name: fxFall; animation-timing-function: linear; animation-fill-mode: forwards;
}
@keyframes fxFall { to { transform: translateY(105vh) rotate(540deg); opacity: 0.85; } }

#${LAYER_ID} .fx-cheer {
  position: absolute; right: 14px; bottom: 84px; display: flex; align-items: flex-end; gap: 8px;
  animation: fxCheerIn 2.6s ease-out forwards;
}
#${LAYER_ID} .fx-cheer-face {
  width: 46px; height: 46px; border-radius: 50%; object-fit: cover; object-position: top;
  background: #fff; border: 2px solid var(--color-primary, #0f766e); flex: none;
}
#${LAYER_ID} .fx-cheer-bubble {
  max-width: 210px; padding: 8px 12px; border-radius: 14px 14px 4px 14px;
  font-size: 14px; line-height: 1.4; color: var(--text-primary, #15202b);
  background: var(--bg-elevated, #fff); border: 1px solid var(--border-light, #e8ecf0);
  box-shadow: 0 6px 18px rgba(21, 32, 43, 0.12);
}
#${LAYER_ID} .fx-cheer.no .fx-cheer-bubble { border-color: #fbd5d5; }
/* 键盘占满下半屏的答题页：气泡换到左上，并下移到顶栏之下（顶栏 56px + 安全区），免得盖住标题与返回键 */
#${LAYER_ID} .fx-cheer.at-top { top: calc(env(safe-area-inset-top, 0px) + 64px); right: auto; bottom: auto; left: 14px; }
@keyframes fxCheerIn {
  0% { transform: translateY(14px) scale(0.9); opacity: 0; }
  12% { transform: translateY(0) scale(1); opacity: 1; }
  84% { opacity: 1; }
  100% { transform: translateY(4px); opacity: 0; }
}

@media (prefers-reduced-motion: reduce) {
  #${LAYER_ID} .fx-star, #${LAYER_ID} .fx-confetti { display: none; }
}
`
