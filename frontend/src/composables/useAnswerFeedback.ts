/**
 * 答题即时反馈统一入口：一次调用同时驱动「音效 + 特效 + 连击 + 数字人鼓励」
 *
 * 用法（在任何闯关页）：
 *   const fb = useAnswerFeedback()
 *   fb.correct({ anchor: btnEl })          // 答对
 *   fb.wrong({ anchor: btnEl })            // 答错
 *   fb.correct({ celebrate: true })        // 这一题就是过关/全对 → 全屏彩纸
 *   fb.finish(true)                        // 交卷结算：过关放彩纸，未过关给挫败音
 *   fb.reset()                             // 重新开始一组题时清连击
 *
 * 整卷提交制的页面（乐园测验/关卡、阅读闯关、英语练习）用后端逐题判分：
 *   const res = await fb.checkAndJudge(q.id, 'A', { anchor: btnEl })
 *   // res 为 null 表示判分接口失败，页面照常放行，最终 submit 仍会判分
 *   // 结果会存进 fb.judged[q.id]，页面据此锁题并高亮对错/正确答案
 *
 * 设计约束：
 * - 不改变各页面原有的判分逻辑与落库流程，只负责"反馈"这一件事
 * - 鼓励气泡不每题都冒（会挡屏且聒噪）：前 2 题必冒、之后每 3 连击冒一次、答错必冒
 * - 音效与特效档位分别由 soundEffects / answerFx 的设置控制，这里只负责触发
 */
import { ref } from 'vue'
import { checkAnswer, type AnswerCheckResult } from '@/api/answerCheck'
import { playCelebrationSound, playCorrectSound, playWrongSound } from '@/utils/soundEffects'
import { fxCheer, fxCombo, fxConfetti, fxCorrect, fxWrong, resetCombo } from '@/utils/answerFx'

export interface FeedbackOptions {
  /** 反馈特效的锚点（一般传刚点中的选项元素），不传则落在屏幕中部 */
  anchor?: HTMLElement | null
  /** 本题即过关/全对，立即放全屏彩纸 */
  celebrate?: boolean
  /** 自定义鼓励文案（不传则从文案池随机） */
  text?: string
  /** 只放视觉、不出声（自动跳题等场景） */
  silent?: boolean
  /** 鼓励气泡位置：下半屏是数字键盘的答题页用 'top'，免得压在按键区上 */
  cheerAt?: 'bottom' | 'top'
  /** 是否允许撒彩纸（默认 true；答题中可关掉，只保留到结算时放） */
  confetti?: boolean
}

/** 判断题的各种书写形式归一（正确答案可能存 '对'/'正确'/'TRUE'，选项存 '对'） */
const TRUE_WORDS = ['对', '正确', '是的', 'TRUE', 'T', 'YES', 'Y', '√']
const FALSE_WORDS = ['错', '错误', 'FALSE', 'F', 'NO', 'N', '×', '✗']

function normJudge(v: string): string | null {
  const u = (v || '').trim().toUpperCase()
  if (!u) return null
  if (TRUE_WORDS.includes(u) || TRUE_WORDS.includes(v.trim())) return 'T'
  if (FALSE_WORDS.includes(u) || FALSE_WORDS.includes(v.trim())) return 'F'
  return null
}

/**
 * 判分后判断「某个选项是不是正确答案」，用于把正确项高亮出来。
 * 各模块存的选项 key 形态不一：choice 存字母（A/B/C/D）或纯文本，判断题存 '对'/'错'，
 * 填空题存单词；后端答案可能是 'A'、'A. am'、'对'、'am'，这里几种写法都兼容。
 */
export function isCorrectKey(correctAnswer: string | undefined, key: string): boolean {
  const c = (correctAnswer || '').trim()
  const k = (key || '').trim()
  if (!c || !k) return false
  if (c.toLowerCase() === k.toLowerCase()) return true
  const jc = normJudge(c)
  if (jc && jc === normJudge(k)) return true
  if (k.length === 1 && /[A-D]/i.test(k) && c[0].toUpperCase() === k.toUpperCase()) return true
  return c.replace(/^([A-Da-d])[.、:：]\s*/, '').trim().toLowerCase() === k.toLowerCase()
}

/** 连击满 N 触发一次小彩纸 */
const COMBO_CELEBRATE_EVERY = 5

export function useAnswerFeedback() {
  const streak = ref(0)
  const bestStreak = ref(0)
  /** 逐题判分结果缓存：qid -> 结果，页面用来锁题 + 高亮对错（不落库，仅本次会话） */
  const judged = ref<Record<string, AnswerCheckResult>>({})

  function correct(opts: FeedbackOptions = {}) {
    streak.value += 1
    if (streak.value > bestStreak.value) bestStreak.value = streak.value
    if (!opts.silent) playCorrectSound()
    fxCorrect(opts.anchor, { streak: streak.value })
    fxCombo(streak.value)

    // 彩纸会盖满全屏（包括下半屏的键盘），页面可用 confetti: false 只留连击角标与气泡
    const confetti = opts.confetti !== false
    if (opts.celebrate) {
      if (confetti) fxConfetti('big')
      fxCheer('ok', opts.text, opts.cheerAt)
    } else if (streak.value % COMBO_CELEBRATE_EVERY === 0) {
      if (confetti) fxConfetti('small')
      fxCheer('ok', opts.text, opts.cheerAt)
    } else if (streak.value <= 2 || streak.value % 3 === 0) {
      fxCheer('ok', opts.text, opts.cheerAt)
    }
    return streak.value
  }

  function wrong(opts: FeedbackOptions = {}) {
    streak.value = 0
    resetCombo()
    if (!opts.silent) playWrongSound()
    fxWrong(opts.anchor)
    fxCheer('no', opts.text, opts.cheerAt)
    return streak.value
  }

  /** 按布尔结果分派，适合直接接在判分之后 */
  function judge(isCorrect: boolean, opts: FeedbackOptions = {}) {
    return isCorrect ? correct(opts) : wrong(opts)
  }

  /**
   * 调后端单题判分并立即出反馈，供「整卷提交制」页面改成逐题确认用。
   * 锚点在这里就已完成同步求值，不会出现 await 后 e.currentTarget 变 null 的问题。
   * @returns 判分结果；接口异常时返回 null（不阻断答题流程）
   */
  async function checkAndJudge(
    questionId: string,
    studentAnswer: string,
    opts: FeedbackOptions = {}
  ): Promise<AnswerCheckResult | null> {
    const anchor = opts.anchor ?? null
    try {
      const res = await checkAnswer(questionId, studentAnswer)
      judged.value[questionId] = res
      judge(!!res.is_correct, { ...opts, anchor })
      return res
    } catch (err) {
      console.error('单题判分失败:', err)
      return null
    }
  }

  /** 本题是否已即时判过分（已判 → 锁题，不允许改答案） */
  function isJudged(questionId: string): boolean {
    return !!judged.value[questionId]
  }

  /** 结算：过关放彩纸 + 庆祝音；未过关给挫败音（沿用 ParkLevel 既有口径） */
  function finish(passed: boolean, opts: { silent?: boolean } = {}) {
    if (!opts.silent) {
      if (passed) playCelebrationSound()
      else playWrongSound()
    }
    if (passed) fxConfetti('big')
  }

  function reset() {
    streak.value = 0
    judged.value = {}
    resetCombo()
  }

  return {
    streak, bestStreak, judged, isJudged,
    correct, wrong, judge, checkAndJudge, finish, reset,
  }
}
