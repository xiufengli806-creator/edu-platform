export type ThinkingCourseKind = 'compare' | 'queue' | 'transfer' | 'pattern' | 'equivalence' | 'shape'

export interface ThinkingCardOption { id: string; label: string; correct: boolean }
export interface ThinkingCardCourse {
  id: string
  kind: ThinkingCourseKind
  title: string
  subtitle: string
  duration: number
  colors: { primary: string; accent: string; highlight: string }
  intro: { prompt: string; left: string; right: string; options: ThinkingCardOption[]; success: string; correction: string }
  action?: { title: string; note: string; steps: string[]; result: string }
  method: Array<{ title: string; note: string }>
  representations: Array<{ label: string; content: string; note: string }>
  example: { prompt: string; visual?: string; steps: string[]; result: string }
  lab?: { title: string; cases: Array<{ label: string; result: string; note: string }> }
  diagnosis: { prompt: string; options: ThinkingCardOption[]; success: string; correction: string }
  retell: { prompt: string; options: ThinkingCardOption[]; homeTask: string }
  evidence: Array<{ title: string; note: string }>
}
