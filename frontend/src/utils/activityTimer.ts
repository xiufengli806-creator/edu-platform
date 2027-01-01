/**
 * 超时与活动计时工具
 */

type TimerCallback = () => void

let idleTimer: ReturnType<typeof setTimeout> | null = null
let idleCallback: TimerCallback | null = null
const IDLE_EVENTS = ['mousedown', 'mousemove', 'keydown', 'touchstart', 'scroll', 'click']

/**
 * 启动空闲计时器 — 无操作超时后触发回调
 * @param minutes 超时分钟数
 * @param callback 超时回调
 */
export function startIdleTimer(minutes: number, callback: TimerCallback) {
  clearIdleTimer()
  idleCallback = callback
  const ms = minutes * 60 * 1000

  function resetTimer() {
    if (idleTimer) clearTimeout(idleTimer)
    idleTimer = setTimeout(() => {
      idleCallback?.()
    }, ms)
  }

  IDLE_EVENTS.forEach(evt => window.addEventListener(evt, resetTimer, { passive: true }))
  resetTimer()
}

/** 清除空闲计时器 */
export function clearIdleTimer() {
  if (idleTimer) {
    clearTimeout(idleTimer)
    idleTimer = null
  }
  IDLE_EVENTS.forEach(evt => window.removeEventListener(evt, () => {}))
  idleCallback = null
}

/**
 * 启动录音计时器 — 录音时长上限
 * @param maxSeconds 最大秒数
 * @param onTimeout 超时回调（自动停止录音）
 * @param onTick 每秒回调（可选，用于 UI 倒计时显示）
 * @returns 停止函数
 */
export function startRecordingTimer(
  maxSeconds: number,
  onTimeout: () => void,
  onTick?: (remaining: number) => void
): () => void {
  let remaining = maxSeconds
  const interval = setInterval(() => {
    remaining--
    onTick?.(remaining)
    if (remaining <= 0) {
      clearInterval(interval)
      onTimeout()
    }
  }, 1000)

  return () => clearInterval(interval)
}

// ============ 连续使用时长提醒 ============

let sessionTimer: ReturnType<typeof setInterval> | null = null
let sessionCallback: TimerCallback | null = null
const SESSION_STORAGE_KEY = 'edu-session-start'

/**
 * 启动连续使用计时器 — 超过指定分钟数弹窗提醒
 * @param minutes 提醒间隔（分钟）
 * @param callback 提醒回调
 */
export function startSessionTimer(minutes: number, callback: TimerCallback) {
  clearSessionTimer()
  sessionCallback = callback
  const ms = minutes * 60 * 1000

  // 记录开始时间
  if (!sessionStorage.getItem(SESSION_STORAGE_KEY)) {
    sessionStorage.setItem(SESSION_STORAGE_KEY, String(Date.now()))
  }

  sessionTimer = setInterval(() => {
    const start = Number(sessionStorage.getItem(SESSION_STORAGE_KEY) || Date.now())
    const elapsed = Date.now() - start
    if (elapsed >= ms) {
      sessionCallback?.()
      // 重置计时
      sessionStorage.setItem(SESSION_STORAGE_KEY, String(Date.now()))
    }
  }, 30 * 1000) // 每30秒检查一次
}

/** 清除连续使用计时器 */
export function clearSessionTimer() {
  if (sessionTimer) {
    clearInterval(sessionTimer)
    sessionTimer = null
  }
  sessionCallback = null
}

/** 清除所有计时器 */
export function clearAllTimers() {
  clearIdleTimer()
  clearSessionTimer()
}
