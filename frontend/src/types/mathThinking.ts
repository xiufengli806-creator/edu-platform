export type ThinkingAbility = 'number' | 'pattern' | 'space' | 'reasoning'

export type CompareAnswer = 'equal' | 'more' | 'less'

export interface ThinkingAnswerChoice {
  value: string
  label: string
}

export interface ThinkingSortItem {
  id: string
  shape: 'circle' | 'triangle' | 'square'
  color: 'orange' | 'green' | 'indigo'
  category: string
  label: string
}

export interface ThinkingSortCategory {
  id: string
  label: string
}

export interface ThinkingLesson {
  id: string
  themeId: string
  kind: 'matching' | 'composition' | 'number-line' | 'whole-part' | 'balance' | 'classification'
  order: number
  title: string
  question: string
  instruction: string
  rabbitCount?: number
  carrotCount?: number
  totalCount?: number
  targetLeftCounts?: number[]
  lineStart?: number
  lineEnd?: number
  startPosition?: number
  targetPosition?: number
  wholePartMode?: 'combine' | 'missing' | 'remove'
  wholeCount?: number
  knownPart?: number
  targetPart?: number
  startPartCount?: number
  balanceMode?: 'fill' | 'unknown' | 'substitute'
  balanceLeftFixed?: number
  balanceRightCount?: number
  balanceTargetValue?: number
  balanceStartValue?: number
  boxValue?: number
  sortMode?: 'color' | 'shape' | 'record'
  sortItems?: ThinkingSortItem[]
  sortCategories?: ThinkingSortCategory[]
  choices?: ThinkingAnswerChoice[]
  answer: string
  answerLabel: string
  discovery: string
  method: string
  methodNote?: string
  hints: string[]
  ability: ThinkingAbility
  minutes: number
}

export interface ThinkingTheme {
  id: string
  order: number
  title: string
  subtitle: string
  ability: ThinkingAbility
  lessonIds: string[]
  available: boolean
}

export interface ThinkingProgressState {
  completedLessonIds: string[]
  attempts: Record<string, number>
  hintUses: Record<string, number>
  cardCourseRecords: Record<string, ThinkingCardCourseRecord>
  updatedAt: string | null
}

export type ThinkingCardChoiceStage = 'intro' | 'diagnosis' | 'retell'

export interface ThinkingCardChoiceRecord {
  choiceId: string
  correct: boolean
  attempts: number
  updatedAt: string
}

export type ThinkingStudyPhase = 'explanation' | 'example' | 'practice' | 'feedback'

export interface ThinkingPracticeAttemptRecord {
  answer: string
  correct: boolean
  attempts: number
  hintUsed: boolean
  durationSeconds: number
  mistakeType: string | null
  updatedAt: string
}

export interface ThinkingStudyRecord {
  phase: ThinkingStudyPhase
  explanationProgress: number
  exampleProgress: number
  practiceAttempts: Record<string, ThinkingPracticeAttemptRecord>
  completedLevels: string[]
  startedAt: string
  updatedAt: string
  completedAt: string | null
}

export interface ThinkingCardCourseRecord {
  completedCardIds: number[]
  cardVisits: Record<string, number>
  interactionCounts: Record<string, number>
  choices: Partial<Record<ThinkingCardChoiceStage, ThinkingCardChoiceRecord>>
  mistakeTags: string[]
  evidenceIds: string[]
  retellPassed: boolean
  startedAt: string
  updatedAt: string
  completedAt: string | null
  study?: ThinkingStudyRecord
}

export type ThinkingProgressSyncStatus = 'local' | 'syncing' | 'synced' | 'offline'
