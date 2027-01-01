import { computed, ref } from 'vue'
import { getMathThinkingProgress, syncMathThinkingProgress } from '@/api/mathThinking'
import { useAuthStore } from '@/store/auth'
import { thinkingLessons } from '@/config/mathThinking'
import type {
  ThinkingAbility,
  ThinkingCardChoiceStage,
  ThinkingCardCourseRecord,
  ThinkingStudyPhase,
  ThinkingStudyRecord,
  ThinkingProgressState,
  ThinkingProgressSyncStatus,
} from '@/types/mathThinking'

const defaultState = (): ThinkingProgressState => ({
  completedLessonIds: [],
  attempts: {},
  hintUses: {},
  cardCourseRecords: {},
  updatedAt: null,
})

const state = ref<ThinkingProgressState>(defaultState())
const syncStatus = ref<ThinkingProgressSyncStatus>('local')
let activeKey = ''
let initializedKey = ''
let syncTimer: ReturnType<typeof setTimeout> | null = null
let syncInFlight: Promise<void> | null = null
let localRevision = 0

function safeRead(key: string): ThinkingProgressState {
  try {
    const saved = localStorage.getItem(key)
    return saved ? normalizeProgress(JSON.parse(saved)) : defaultState()
  } catch {
    return defaultState()
  }
}

function normalizeCounts(value: unknown): Record<string, number> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return {}
  return Object.fromEntries(
    Object.entries(value).map(([key, count]) => [key, Math.max(0, Number(count) || 0)]),
  )
}

function normalizeProgress(value: Partial<ThinkingProgressState> | null | undefined): ThinkingProgressState {
  return {
    completedLessonIds: Array.isArray(value?.completedLessonIds)
      ? [...new Set(value.completedLessonIds.filter((id): id is string => typeof id === 'string'))]
      : [],
    attempts: normalizeCounts(value?.attempts),
    hintUses: normalizeCounts(value?.hintUses),
    cardCourseRecords: normalizeCardCourseRecords(value?.cardCourseRecords),
    updatedAt: typeof value?.updatedAt === 'string' ? value.updatedAt : null,
  }
}

function normalizeCardCourseRecord(value: Partial<ThinkingCardCourseRecord> | null | undefined): ThinkingCardCourseRecord {
  const now = new Date().toISOString()
  const choices = value?.choices && typeof value.choices === 'object' ? value.choices : {}
  return {
    completedCardIds: Array.isArray(value?.completedCardIds)
      ? [...new Set(value.completedCardIds.filter((id): id is number => Number.isInteger(id) && id >= 0 && id < 8))]
      : [],
    cardVisits: normalizeCounts(value?.cardVisits),
    interactionCounts: normalizeCounts(value?.interactionCounts),
    choices: Object.fromEntries(
      Object.entries(choices)
        .filter(([, choice]) => choice && typeof choice === 'object')
        .map(([stage, choice]) => [stage, {
          choiceId: String(choice.choiceId ?? ''),
          correct: Boolean(choice.correct),
          attempts: Math.max(1, Number(choice.attempts) || 1),
          updatedAt: typeof choice.updatedAt === 'string' ? choice.updatedAt : now,
        }]),
    ),
    mistakeTags: Array.isArray(value?.mistakeTags)
      ? [...new Set(value.mistakeTags.filter((tag): tag is string => typeof tag === 'string'))]
      : [],
    evidenceIds: Array.isArray(value?.evidenceIds)
      ? [...new Set(value.evidenceIds.filter((id): id is string => typeof id === 'string'))]
      : [],
    retellPassed: Boolean(value?.retellPassed),
    startedAt: typeof value?.startedAt === 'string' ? value.startedAt : now,
    updatedAt: typeof value?.updatedAt === 'string' ? value.updatedAt : now,
    completedAt: typeof value?.completedAt === 'string' ? value.completedAt : null,
    study: value?.study ? normalizeStudyRecord(value.study) : undefined,
  }
}

function normalizeStudyRecord(value: Partial<ThinkingStudyRecord> | null | undefined): ThinkingStudyRecord {
  const now = new Date().toISOString()
  const attempts = value?.practiceAttempts && typeof value.practiceAttempts === 'object'
    ? value.practiceAttempts
    : {}
  return {
    phase: ['explanation', 'example', 'practice', 'feedback'].includes(value?.phase ?? '')
      ? value!.phase as ThinkingStudyPhase
      : 'explanation',
    explanationProgress: Math.max(0, Number(value?.explanationProgress) || 0),
    exampleProgress: Math.max(0, Number(value?.exampleProgress) || 0),
    practiceAttempts: Object.fromEntries(Object.entries(attempts).map(([id, attempt]) => [id, {
      answer: String(attempt?.answer ?? ''),
      correct: Boolean(attempt?.correct),
      attempts: Math.max(1, Number(attempt?.attempts) || 1),
      hintUsed: Boolean(attempt?.hintUsed),
      durationSeconds: Math.max(0, Number(attempt?.durationSeconds) || 0),
      mistakeType: typeof attempt?.mistakeType === 'string' ? attempt.mistakeType : null,
      updatedAt: typeof attempt?.updatedAt === 'string' ? attempt.updatedAt : now,
    }])),
    completedLevels: Array.isArray(value?.completedLevels)
      ? [...new Set(value.completedLevels.filter((id): id is string => typeof id === 'string'))]
      : [],
    startedAt: typeof value?.startedAt === 'string' ? value.startedAt : now,
    updatedAt: typeof value?.updatedAt === 'string' ? value.updatedAt : now,
    completedAt: typeof value?.completedAt === 'string' ? value.completedAt : null,
  }
}

function normalizeCardCourseRecords(value: unknown): Record<string, ThinkingCardCourseRecord> {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return {}
  return Object.fromEntries(
    Object.entries(value).map(([courseId, record]) => [
      courseId,
      normalizeCardCourseRecord(record as Partial<ThinkingCardCourseRecord>),
    ]),
  )
}

function mergeCounts(
  local: Record<string, number>,
  remote: Record<string, number>,
): Record<string, number> {
  const keys = new Set([...Object.keys(local), ...Object.keys(remote)])
  return Object.fromEntries(
    [...keys].map((key) => [key, Math.max(local[key] ?? 0, remote[key] ?? 0)]),
  )
}

function mergeProgress(
  local: ThinkingProgressState,
  remote: ThinkingProgressState,
): ThinkingProgressState {
  return {
    completedLessonIds: [...new Set([
      ...local.completedLessonIds,
      ...remote.completedLessonIds,
    ])],
    attempts: mergeCounts(local.attempts, remote.attempts),
    hintUses: mergeCounts(local.hintUses, remote.hintUses),
    cardCourseRecords: mergeCardCourseRecords(local.cardCourseRecords, remote.cardCourseRecords),
    updatedAt: remote.updatedAt || local.updatedAt,
  }
}

function mergeCardCourseRecords(
  local: Record<string, ThinkingCardCourseRecord>,
  remote: Record<string, ThinkingCardCourseRecord>,
): Record<string, ThinkingCardCourseRecord> {
  const result: Record<string, ThinkingCardCourseRecord> = {}
  const courseIds = new Set([...Object.keys(local), ...Object.keys(remote)])
  courseIds.forEach((courseId) => {
    const left = local[courseId]
    const right = remote[courseId]
    if (!left || !right) {
      result[courseId] = normalizeCardCourseRecord(left || right)
      return
    }
    const newest = Date.parse(left.updatedAt) >= Date.parse(right.updatedAt) ? left : right
    result[courseId] = {
      completedCardIds: [...new Set([...left.completedCardIds, ...right.completedCardIds])].sort(),
      cardVisits: mergeCounts(left.cardVisits, right.cardVisits),
      interactionCounts: mergeCounts(left.interactionCounts, right.interactionCounts),
      choices: { ...newest.choices },
      mistakeTags: [...new Set([...left.mistakeTags, ...right.mistakeTags])],
      evidenceIds: [...new Set([...left.evidenceIds, ...right.evidenceIds])],
      retellPassed: left.retellPassed || right.retellPassed,
      startedAt: Date.parse(left.startedAt) <= Date.parse(right.startedAt) ? left.startedAt : right.startedAt,
      updatedAt: newest.updatedAt,
      completedAt: left.completedAt || right.completedAt,
      study: mergeStudyRecords(left.study, right.study),
    }
  })
  return result
}

function mergeStudyRecords(left?: ThinkingStudyRecord, right?: ThinkingStudyRecord) {
  if (!left && !right) return undefined
  if (!left || !right) return normalizeStudyRecord(left || right)
  const newest = Date.parse(left.updatedAt) >= Date.parse(right.updatedAt) ? left : right
  const practiceAttempts = { ...left.practiceAttempts }
  Object.entries(right.practiceAttempts).forEach(([id, remote]) => {
    const local = practiceAttempts[id]
    if (!local) {
      practiceAttempts[id] = remote
      return
    }
    const latest = Date.parse(local.updatedAt) >= Date.parse(remote.updatedAt) ? local : remote
    practiceAttempts[id] = {
      ...latest,
      correct: local.correct || remote.correct,
      attempts: Math.max(local.attempts, remote.attempts),
      hintUsed: local.hintUsed || remote.hintUsed,
      durationSeconds: Math.max(local.durationSeconds, remote.durationSeconds),
    }
  })
  return normalizeStudyRecord({
    ...newest,
    explanationProgress: Math.max(left.explanationProgress, right.explanationProgress),
    exampleProgress: Math.max(left.exampleProgress, right.exampleProgress),
    practiceAttempts,
    completedLevels: [...new Set([...left.completedLevels, ...right.completedLevels])],
    startedAt: Date.parse(left.startedAt) <= Date.parse(right.startedAt) ? left.startedAt : right.startedAt,
    updatedAt: newest.updatedAt,
    completedAt: left.completedAt || right.completedAt,
  })
}

function writeLocal(storageKey: string) {
  localStorage.setItem(storageKey, JSON.stringify(state.value))
}

export function useMathThinkingProgress() {
  const authStore = useAuthStore()
  const storageKey = `math-thinking-progress:${authStore.user?.id ?? authStore.user?.username ?? 'guest'}`

  if (activeKey !== storageKey) {
    activeKey = storageKey
    initializedKey = ''
    state.value = safeRead(storageKey)
    syncStatus.value = 'local'
  }

  const canSync = () => Boolean(localStorage.getItem('token')) && storageKey !== 'math-thinking-progress:guest'

  async function synchronize(fetchRemote = false) {
    if (!canSync()) {
      syncStatus.value = 'local'
      return
    }
    if (syncInFlight) return syncInFlight

    syncInFlight = (async () => {
      syncStatus.value = 'syncing'
      try {
        if (fetchRemote) {
          const remote = normalizeProgress(await getMathThinkingProgress())
          state.value = mergeProgress(state.value, remote)
          writeLocal(storageKey)
        }

        // 若上传期间又产生了新进度，再上传一次最新状态，避免覆盖刚完成的关卡。
        let uploadedRevision = -1
        do {
          uploadedRevision = localRevision
          const remote = normalizeProgress(await syncMathThinkingProgress(state.value))
          state.value = mergeProgress(state.value, remote)
          writeLocal(storageKey)
        } while (uploadedRevision !== localRevision)

        syncStatus.value = 'synced'
      } catch {
        // 离线不影响学习；下次进入页面或产生新记录时会自动重试。
        syncStatus.value = 'offline'
      } finally {
        syncInFlight = null
      }
    })()

    return syncInFlight
  }

  function scheduleSync() {
    if (syncTimer) clearTimeout(syncTimer)
    syncTimer = setTimeout(() => {
      syncTimer = null
      void synchronize(false)
    }, 450)
  }

  function persist() {
    state.value.updatedAt = new Date().toISOString()
    localRevision += 1
    writeLocal(storageKey)
    scheduleSync()
  }

  async function initializeProgress() {
    if (initializedKey === storageKey) return
    initializedKey = storageKey
    await synchronize(true)
  }

  function recordAttempt(lessonId: string) {
    state.value.attempts[lessonId] = (state.value.attempts[lessonId] ?? 0) + 1
    persist()
  }

  function recordHint(lessonId: string) {
    state.value.hintUses[lessonId] = (state.value.hintUses[lessonId] ?? 0) + 1
    persist()
  }

  function completeLesson(lessonId: string) {
    if (!state.value.completedLessonIds.includes(lessonId)) {
      state.value.completedLessonIds.push(lessonId)
    }
    persist()
  }

  function ensureCardCourse(courseId: string): ThinkingCardCourseRecord {
    if (!state.value.cardCourseRecords[courseId]) {
      const now = new Date().toISOString()
      state.value.cardCourseRecords[courseId] = normalizeCardCourseRecord({ startedAt: now, updatedAt: now })
    }
    return state.value.cardCourseRecords[courseId]
  }

  function touchCardCourse(courseId: string, mutate: (record: ThinkingCardCourseRecord) => void) {
    const record = ensureCardCourse(courseId)
    mutate(record)
    record.updatedAt = new Date().toISOString()
    if (record.completedCardIds.length === 8 && !record.completedAt) record.completedAt = record.updatedAt
    persist()
  }

  function recordCardVisit(courseId: string, cardId: number) {
    touchCardCourse(courseId, (record) => {
      const key = String(cardId)
      record.cardVisits[key] = (record.cardVisits[key] ?? 0) + 1
    })
  }

  function completeCard(courseId: string, cardId: number) {
    touchCardCourse(courseId, (record) => {
      if (!record.completedCardIds.includes(cardId)) record.completedCardIds.push(cardId)
      record.completedCardIds.sort()
    })
  }

  function recordCardInteraction(courseId: string, interaction: string) {
    touchCardCourse(courseId, (record) => {
      record.interactionCounts[interaction] = (record.interactionCounts[interaction] ?? 0) + 1
    })
  }

  function recordCardChoice(
    courseId: string,
    stage: ThinkingCardChoiceStage,
    choiceId: string,
    correct: boolean,
  ) {
    touchCardCourse(courseId, (record) => {
      const previousAttempts = record.choices[stage]?.attempts ?? 0
      record.choices[stage] = {
        choiceId,
        correct,
        attempts: previousAttempts + 1,
        updatedAt: new Date().toISOString(),
      }
      if (!correct) {
        const tag = `${stage}:${choiceId}`
        if (!record.mistakeTags.includes(tag)) record.mistakeTags.push(tag)
      }
      if (stage === 'retell' && correct) record.retellPassed = true
    })
  }

  function earnCardEvidence(courseId: string, evidenceId: string) {
    touchCardCourse(courseId, (record) => {
      if (!record.evidenceIds.includes(evidenceId)) record.evidenceIds.push(evidenceId)
    })
  }

  function ensureStudyCourse(courseId: string): ThinkingStudyRecord {
    const record = ensureCardCourse(courseId)
    if (!record.study) record.study = normalizeStudyRecord({})
    return record.study
  }

  function updateStudyProgress(
    courseId: string,
    update: Partial<Pick<ThinkingStudyRecord, 'phase' | 'explanationProgress' | 'exampleProgress'>>,
  ) {
    touchCardCourse(courseId, (record) => {
      const study = record.study ?? normalizeStudyRecord({})
      record.study = { ...study, ...update, updatedAt: new Date().toISOString() }
    })
  }

  function recordStudyPracticeAttempt(
    courseId: string,
    questionId: string,
    answer: string,
    correct: boolean,
    hintUsed: boolean,
    durationSeconds: number,
    mistakeType: string | null,
  ) {
    touchCardCourse(courseId, (record) => {
      const study = record.study ?? normalizeStudyRecord({ phase: 'practice' })
      const previous = study.practiceAttempts[questionId]
      study.phase = 'practice'
      study.practiceAttempts[questionId] = {
        answer,
        correct,
        attempts: (previous?.attempts ?? 0) + 1,
        hintUsed: Boolean(previous?.hintUsed || hintUsed),
        durationSeconds: Math.max(previous?.durationSeconds ?? 0, durationSeconds),
        mistakeType: correct ? previous?.mistakeType ?? null : mistakeType,
        updatedAt: new Date().toISOString(),
      }
      study.updatedAt = new Date().toISOString()
      record.study = study
    })
  }

  function completeStudyLevel(courseId: string, levelId: string) {
    touchCardCourse(courseId, (record) => {
      const study = record.study ?? normalizeStudyRecord({ phase: 'practice' })
      if (!study.completedLevels.includes(levelId)) study.completedLevels.push(levelId)
      study.updatedAt = new Date().toISOString()
      record.study = study
    })
  }

  function completeStudyCourse(courseId: string) {
    touchCardCourse(courseId, (record) => {
      const study = record.study ?? normalizeStudyRecord({})
      study.phase = 'feedback'
      study.updatedAt = new Date().toISOString()
      study.completedAt = study.completedAt ?? study.updatedAt
      record.study = study
      record.completedAt = record.completedAt ?? study.completedAt
    })
  }

  function isLessonUnlocked(lessonId: string) {
    // 已发布的关卡全部开放：低龄学习允许自由选择，完成记录只用于展示成长，不作为门槛。
    return thinkingLessons.some((lesson) => lesson.id === lessonId)
  }

  const completedCount = computed(() => state.value.completedLessonIds.length)
  const nextLesson = computed(() => thinkingLessons.find((lesson) => (
    !state.value.completedLessonIds.includes(lesson.id) && isLessonUnlocked(lesson.id)
  )) ?? thinkingLessons[thinkingLessons.length - 1])

  const abilityScores = computed<Record<ThinkingAbility, number>>(() => {
    const scores: Record<ThinkingAbility, number> = { number: 18, pattern: 8, space: 6, reasoning: 10 }
    thinkingLessons.forEach((lesson) => {
      if (state.value.completedLessonIds.includes(lesson.id)) scores[lesson.ability] += 18
    })
    return scores
  })

  void initializeProgress()

  return {
    state,
    syncStatus,
    completedCount,
    nextLesson,
    abilityScores,
    initializeProgress,
    recordAttempt,
    recordHint,
    completeLesson,
    recordCardVisit,
    completeCard,
    recordCardInteraction,
    recordCardChoice,
    earnCardEvidence,
    ensureStudyCourse,
    updateStudyProgress,
    recordStudyPracticeAttempt,
    completeStudyLevel,
    completeStudyCourse,
    isLessonUnlocked,
  }
}
