/**
 * 全局音效工具 — 使用 Web Audio API 合成音效，无需外部音频文件
 */

const STORAGE_KEY = 'edu-sound-settings'

export type ClickSoundStyle = 'bubble' | 'wood' | 'piano' | 'none'

/** 答题特效档位：off 只留音效；light 无粒子；full 全量（迸星+彩纸+数字人鼓励） */
export type AnswerFxLevel = 'off' | 'light' | 'full'

export const CLICK_SOUND_OPTIONS: { value: ClickSoundStyle; label: string; desc: string }[] = [
  { value: 'bubble', label: '💧 水泡', desc: '轻柔水泡音' },
  { value: 'wood', label: '🪵 木鱼', desc: '清脆木音' },
  { value: 'piano', label: '🎹 琴键', desc: '温暖琴音' },
  { value: 'none', label: '🔇 静音', desc: '不发声' },
]

interface SoundSettings {
  enabled: boolean       // 总开关
  clickSound: boolean    // 按键音开关
  clickSoundStyle: ClickSoundStyle  // 按键音风格
  quizSound: boolean     // 答题对错音
  recordSound: boolean   // 录音提示音
  answerFx: AnswerFxLevel // 答题视觉特效档位
}

const DEFAULT_SETTINGS: SoundSettings = {
  enabled: true,
  clickSound: true,
  clickSoundStyle: 'bubble',
  quizSound: true,
  recordSound: true,
  answerFx: 'full',
}

let cachedSettings: SoundSettings | null = null

function getSettings(): SoundSettings {
  if (cachedSettings) return cachedSettings
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    cachedSettings = raw ? { ...DEFAULT_SETTINGS, ...JSON.parse(raw) } : { ...DEFAULT_SETTINGS }
  } catch {
    cachedSettings = { ...DEFAULT_SETTINGS }
  }
  return cachedSettings!
}

export function setSoundSettings(settings: Partial<SoundSettings>) {
  const current = getSettings()
  const merged = { ...current, ...settings }
  cachedSettings = merged
  localStorage.setItem(STORAGE_KEY, JSON.stringify(merged))
}

export function getSoundSettings(): SoundSettings {
  return { ...getSettings() }
}

export function isSoundEnabled(): boolean {
  return getSettings().enabled
}

// ============ Web Audio 合成音效 ============

let audioCtx: AudioContext | null = null

function getAudioContext(): AudioContext {
  if (!audioCtx) {
    audioCtx = new (window.AudioContext || (window as any).webkitAudioContext)()
  }
  // 学习机 WebView 可能因自动播放策略把上下文置为 suspended，
  // 一旦 suspended，后续所有音效静默失败且不会抛错，这里主动唤醒
  if (audioCtx.state === 'suspended') {
    audioCtx.resume().catch(() => {
      // ignore：仍处于挂起时本次不出声，下次调用会再试
    })
  }
  return audioCtx
}

/** 通用：播放一个音符 */
function playTone(freq: number, duration: number, type: OscillatorType = 'sine', volume = 0.3) {
  const settings = getSettings()
  if (!settings.enabled) return
  try {
    const ctx = getAudioContext()
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.type = type
    osc.frequency.setValueAtTime(freq, ctx.currentTime)
    gain.gain.setValueAtTime(volume, ctx.currentTime)
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + duration)
    osc.connect(gain)
    gain.connect(ctx.destination)
    osc.start(ctx.currentTime)
    osc.stop(ctx.currentTime + duration)
  } catch {
    // ignore audio errors
  }
}

/** 按键音：根据风格播放不同音效 */
export function playClickSound() {
  const settings = getSettings()
  if (!settings.enabled || !settings.clickSound) return
  const style = settings.clickSoundStyle || 'bubble'
  if (style === 'none') return
  _lastGlobalClickTime = Date.now() // 标记已播放，防止全局重复
  try {
    const ctx = getAudioContext()
    const now = ctx.currentTime
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.connect(gain)
    gain.connect(ctx.destination)

    switch (style) {
      case 'bubble': // 轻柔水泡音
        osc.type = 'sine'
        osc.frequency.setValueAtTime(600, now)
        osc.frequency.exponentialRampToValueAtTime(900, now + 0.04)
        gain.gain.setValueAtTime(0.12, now)
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.08)
        osc.start(now)
        osc.stop(now + 0.08)
        break
      case 'wood': // 清脆木音
        osc.type = 'triangle'
        osc.frequency.setValueAtTime(1200, now)
        osc.frequency.exponentialRampToValueAtTime(400, now + 0.03)
        gain.gain.setValueAtTime(0.15, now)
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.05)
        osc.start(now)
        osc.stop(now + 0.05)
        break
      case 'piano': // 温暖琴音
        osc.type = 'sine'
        osc.frequency.setValueAtTime(523, now) // C5
        gain.gain.setValueAtTime(0.18, now)
        gain.gain.exponentialRampToValueAtTime(0.001, now + 0.12)
        osc.start(now)
        osc.stop(now + 0.12)
        break
    }
  } catch {
    // ignore audio errors
  }
}

/** 答对音：上行叮咚 */
export function playCorrectSound() {
  const settings = getSettings()
  if (!settings.enabled || !settings.quizSound) return
  try {
    const ctx = getAudioContext()
    const now = ctx.currentTime

    // 第一个音
    const osc1 = ctx.createOscillator()
    const gain1 = ctx.createGain()
    osc1.type = 'sine'
    osc1.frequency.setValueAtTime(523, now) // C5
    gain1.gain.setValueAtTime(0.3, now)
    gain1.gain.exponentialRampToValueAtTime(0.001, now + 0.15)
    osc1.connect(gain1)
    gain1.connect(ctx.destination)
    osc1.start(now)
    osc1.stop(now + 0.15)

    // 第二个音（更高）
    const osc2 = ctx.createOscillator()
    const gain2 = ctx.createGain()
    osc2.type = 'sine'
    osc2.frequency.setValueAtTime(784, now + 0.12) // G5
    gain2.gain.setValueAtTime(0.001, now)
    gain2.gain.setValueAtTime(0.35, now + 0.12)
    gain2.gain.exponentialRampToValueAtTime(0.001, now + 0.35)
    osc2.connect(gain2)
    gain2.connect(ctx.destination)
    osc2.start(now + 0.12)
    osc2.stop(now + 0.35)
  } catch {
    // ignore
  }
}

/** 答错音：八音盒小调下行三音（柔和优雅） */
export function playWrongSound() {
  const settings = getSettings()
  if (!settings.enabled || !settings.quizSound) return
  try {
    const ctx = getAudioContext()
    const now = ctx.currentTime

    // 三音下行：C5 → G4 → E4（八音盒小调，温和不刺耳）
    const notes = [
      { freq: 523, start: 0.0, dur: 0.16, vol: 0.3 }, // C5
      { freq: 392, start: 0.16, dur: 0.16, vol: 0.3 }, // G4
      { freq: 330, start: 0.32, dur: 0.28, vol: 0.32 }, // E4 稍长收尾
    ]

    notes.forEach((n) => {
      const osc = ctx.createOscillator()
      const gain = ctx.createGain()
      osc.type = 'sine'
      osc.frequency.setValueAtTime(n.freq, now + n.start)
      gain.gain.setValueAtTime(0.001, now)
      gain.gain.setValueAtTime(n.vol, now + n.start + 0.01)
      gain.gain.exponentialRampToValueAtTime(0.001, now + n.start + n.dur)
      osc.connect(gain)
      gain.connect(ctx.destination)
      osc.start(now + n.start)
      osc.stop(now + n.start + n.dur)
    })
  } catch {
    // ignore
  }
}

/** 录音开始提示音 */
export function playRecordStartSound() {
  const settings = getSettings()
  if (!settings.enabled || !settings.recordSound) return
  playTone(440, 0.1, 'sine', 0.2)
  setTimeout(() => playTone(660, 0.1, 'sine', 0.2), 120)
}

/** 录音结束提示音 */
export function playRecordEndSound() {
  const settings = getSettings()
  if (!settings.enabled || !settings.recordSound) return
  playTone(660, 0.1, 'sine', 0.2)
  setTimeout(() => playTone(440, 0.15, 'sine', 0.2), 120)
}

/** 闯关完成/全对庆祝音 */
export function playCelebrationSound() {
  const settings = getSettings()
  if (!settings.enabled || !settings.quizSound) return
  try {
    const ctx = getAudioContext()
    const now = ctx.currentTime
    const notes = [523, 659, 784, 1047] // C5, E5, G5, C6

    notes.forEach((freq, i) => {
      const osc = ctx.createOscillator()
      const gain = ctx.createGain()
      osc.type = 'sine'
      osc.frequency.setValueAtTime(freq, now + i * 0.12)
      gain.gain.setValueAtTime(0.001, now)
      gain.gain.setValueAtTime(0.3, now + i * 0.12)
      gain.gain.exponentialRampToValueAtTime(0.001, now + i * 0.12 + 0.25)
      osc.connect(gain)
      gain.connect(ctx.destination)
      osc.start(now + i * 0.12)
      osc.stop(now + i * 0.12 + 0.25)
    })
  } catch {
    // ignore
  }
}

// ============ 全局按键音效（事件委托） ============

let _globalSoundInited = false
let _lastGlobalClickTime = 0

/** 按钮类元素选择器 */
const BUTTON_SELECTOR = 'button, .el-button, [role="button"], .tab-item, .mark-btn, .nav-btn, .speak-btn, .grade-select, select, .cw-tag'

/**
 * 初始化全局按键音效：所有按钮/可点击元素自动播放按键音。
 * 应在 App 根组件 onMounted 中调用一次。
 */
export function initGlobalClickSound() {
  if (_globalSoundInited) return
  _globalSoundInited = true

  document.addEventListener('click', (e: MouseEvent) => {
    const target = e.target as HTMLElement
    if (!target || !target.closest) return
    // 查找点击目标是否为按钮类元素
    const btn = target.closest(BUTTON_SELECTOR)
    if (!btn) return
    // 50ms 防重复：与显式 playClickSound() 调用不重复播放
    const now = Date.now()
    if (now - _lastGlobalClickTime < 50) return
    _lastGlobalClickTime = now
    playClickSound()
  }, true) // capture phase：优先于 Vue @click 处理
}

/** 供显式调用处标记已播放，避免全局重复 */
export function markClickSoundPlayed() {
  _lastGlobalClickTime = Date.now()
}
