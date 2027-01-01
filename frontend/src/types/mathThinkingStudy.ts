export type ThinkingPracticeLevelId = 'follow' | 'basic' | 'variant' | 'challenge'

export interface ThinkingStudyOption {
  id: string
  label: string
  mistakeType?: string
}

export interface ThinkingStudyQuestion {
  id: string
  level: ThinkingPracticeLevelId
  stem: string
  prompt: string
  type: 'choice' | 'number'
  options?: ThinkingStudyOption[]
  answer: string
  hint: string
  solution: string[]
  conclusion: string
  defaultMistakeType?: string
}

export interface ThinkingPracticeLevel {
  id: ThinkingPracticeLevelId
  label: string
  note: string
}

export interface MathThinkingStudyCourse {
  format: 'study-v1'
  id: string
  title: string
  subtitle: string
  grade: string
  estimatedMinutes: number
  goals: string[]
  explanation: Array<{
    title: string
    lead: string
    paragraphs: string[]
    key: string
  }>
  distinctions: Array<{ term: string; meaning: string; example: string }>
  method: Array<{ title: string; detail: string }>
  example: {
    stem: string
    question: string
    steps: Array<{ title: string; detail: string }>
    answer: string
    check: string
  }
  levels: ThinkingPracticeLevel[]
  questions: ThinkingStudyQuestion[]
  mistakeLabels: Record<string, string>
}
