/** Subject-aware practice / retest entry for learning loops (W4). */

export type PracticeEntryKind =
  | 'math_practice'
  | 'english_practice'
  | 'explanation_practice'
  | 'practice_set'

export interface PracticeEntry {
  kind: PracticeEntryKind | string
  subject?: string | null
  label?: string
  route_name: string
  path: string
  query?: Record<string, string>
}

const SUBJECT_ALIASES: Record<string, string> = {
  ma: 'MA',
  math: 'MA',
  mathematics: 'MA',
  数学: 'MA',
  en: 'EN',
  eng: 'EN',
  english: 'EN',
  英语: 'EN',
  zh: 'ZH',
  chinese: 'ZH',
  语文: 'ZH',
  ph: 'PH',
  physics: 'PH',
  物理: 'PH',
  ch: 'CH',
  chemistry: 'CH',
  化学: 'CH',
  hi: 'HI',
  history: 'HI',
  历史: 'HI',
  bi: 'BI',
  biology: 'BI',
  生物: 'BI',
  ge: 'GE',
  geography: 'GE',
  地理: 'GE',
  po: 'PO',
  politics: 'PO',
  政治: 'PO',
  道德与法治: 'PO',
  道法: 'PO',
}

export function normalizeSubject(subject?: string | null): string | null {
  if (!subject) return null
  const raw = subject.trim()
  if (!raw) return null
  const upper = raw.toUpperCase()
  if (['MA', 'EN', 'ZH', 'PH', 'CH', 'HI', 'BI', 'GE', 'PO'].includes(upper)) return upper
  return SUBJECT_ALIASES[raw.toLowerCase()] || SUBJECT_ALIASES[raw] || upper
}

export function resolvePracticeEntry(opts: {
  subject?: string | null
  knowledgePointId?: string | null
  purpose?: 'practice' | 'retest'
  /** Prefer server-provided entry when present */
  serverEntry?: PracticeEntry | null
}): PracticeEntry {
  if (opts.serverEntry?.route_name && opts.serverEntry?.path) {
    return opts.serverEntry
  }
  const code = normalizeSubject(opts.subject)
  const fromTag = opts.purpose === 'retest' ? 'loop_retest' : 'loop'
  const kp = (opts.knowledgePointId || '').trim() || undefined

  if (code === 'MA') {
    const query: Record<string, string> = { from: fromTag }
    if (kp) query.kp = kp
    return {
      kind: 'math_practice',
      subject: 'MA',
      label: '数学随手练',
      route_name: 'MathPracticeHome',
      path: '/student/math/practice-home',
      query,
    }
  }

  if (code === 'EN') {
    const query: Record<string, string> = { from: fromTag }
    if (kp) query.kp = kp
    return {
      kind: 'english_practice',
      subject: 'EN',
      label: '英语每日精练',
      route_name: 'PracticeSelect',
      path: '/student/english/practice-select',
      query,
    }
  }

  if (kp) {
    return {
      kind: 'explanation_practice',
      subject: code,
      label: '讲解页相关练',
      route_name: 'ExplanationByKp',
      path: `/explanations/kp/${kp}`,
      query: { from: fromTag },
    }
  }

  const query: Record<string, string> = { from: fromTag }
  if (code) query.subject = code
  return {
    kind: 'practice_set',
    subject: code,
    label: '练习推荐 / practice-set',
    route_name: 'StudentRecommendations',
    path: '/student/recommendations',
    query,
  }
}
