/**
 * Design tokens — 「墨纸学堂」Ink & Paper Studio
 *
 * Console（管理/教师）：克制、高密度、青绿主色
 * Learn（学生/家长）：温暖纸面、陶土强调色
 *
 * 运行时以 global.css 的 CSS 变量为准；本文件供 TS 逻辑复用。
 */

export type UiMode = 'console' | 'learn'

export const colors = {
  /** 主色：墨青绿（Console 默认 / Element 主题） */
  primary: {
    50: '#F0FDFA',
    100: '#CCFBF1',
    200: '#99F6E4',
    300: '#5EEAD4',
    400: '#2DD4BF',
    500: '#0F766E',
    600: '#0D9488',
    700: '#0F766E',
    800: '#115E59',
    900: '#134E4A',
  },
  /** Learn 强调色：暖陶土 */
  accent: {
    50: '#FDF4F0',
    100: '#F8E0D4',
    200: '#F0C0A8',
    300: '#E59A70',
    400: '#D47845',
    500: '#C45C26',
    600: '#A34A1E',
    700: '#853B19',
    800: '#6B3016',
    900: '#4A2110',
  },
  success: {
    50: '#F0FDF4',
    100: '#DCFCE7',
    200: '#BBF7D0',
    300: '#86EFAC',
    400: '#4ADE80',
    500: '#16A34A',
    600: '#15803D',
    700: '#166534',
    800: '#14532D',
    900: '#052E16',
  },
  warning: {
    50: '#FFFBEB',
    100: '#FEF3C7',
    200: '#FDE68A',
    300: '#FCD34D',
    400: '#FBBF24',
    500: '#D97706',
    600: '#B45309',
    700: '#92400E',
    800: '#78350F',
    900: '#451A03',
  },
  danger: {
    50: '#FEF2F2',
    100: '#FEE2E2',
    200: '#FECACA',
    300: '#FCA5A5',
    400: '#F87171',
    500: '#DC2626',
    600: '#B91C1C',
    700: '#991B1B',
    800: '#7F1D1D',
    900: '#450A0A',
  },
  info: {
    50: '#F0F9FF',
    100: '#E0F2FE',
    200: '#BAE6FD',
    300: '#7DD3FC',
    400: '#38BDF8',
    500: '#0284C7',
    600: '#0369A1',
    700: '#075985',
    800: '#0C4A6E',
    900: '#082F49',
  },
  ink: {
    50: '#F7F8FA',
    100: '#EEF1F4',
    200: '#DCE2E8',
    300: '#B8C2CC',
    400: '#8A96A3',
    500: '#5C6B7A',
    600: '#3D4A57',
    700: '#2A3540',
    800: '#1C2730',
    900: '#15202B',
  },
  paper: {
    50: '#FFFCFA',
    100: '#F7F3EE',
    200: '#EDE6DC',
    300: '#D9CFC2',
    400: '#C4B5A5',
  },
} as const

export const typography = {
  fontFamily: {
    display: '"Noto Serif SC", "Songti SC", "SimSun", serif',
    sans: '"Noto Sans SC", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif',
    mono: 'ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, monospace',
  },
  fontSize: {
    xs: '0.75rem',
    sm: '0.875rem',
    base: '1rem',
    lg: '1.125rem',
    xl: '1.25rem',
    '2xl': '1.5rem',
    '3xl': '1.875rem',
    '4xl': '2.25rem',
  },
  fontWeight: {
    normal: '400',
    medium: '500',
    semibold: '600',
    bold: '700',
  },
  lineHeight: {
    tight: '1.25',
    normal: '1.5',
    relaxed: '1.75',
  },
} as const

export const spacing = {
  px: '1px',
  0: '0',
  0.5: '0.125rem',
  1: '0.25rem',
  1.5: '0.375rem',
  2: '0.5rem',
  2.5: '0.625rem',
  3: '0.75rem',
  3.5: '0.875rem',
  4: '1rem',
  5: '1.25rem',
  6: '1.5rem',
  7: '1.75rem',
  8: '2rem',
  9: '2.25rem',
  10: '2.5rem',
  12: '3rem',
  14: '3.5rem',
  16: '4rem',
  20: '5rem',
  24: '6rem',
} as const

export const borderRadius = {
  none: '0',
  sm: '0.125rem',
  base: '0.25rem',
  md: '0.375rem',
  lg: '0.5rem',
  xl: '0.75rem',
  '2xl': '1rem',
  '3xl': '1.25rem',
  full: '9999px',
} as const

export const shadows = {
  sm: '0 1px 2px 0 rgb(21 32 43 / 0.05)',
  base: '0 1px 3px 0 rgb(21 32 43 / 0.08), 0 1px 2px -1px rgb(21 32 43 / 0.06)',
  md: '0 4px 8px -2px rgb(21 32 43 / 0.08), 0 2px 4px -2px rgb(21 32 43 / 0.04)',
  lg: '0 12px 24px -4px rgb(21 32 43 / 0.1)',
  none: 'none',
} as const

export const transitions = {
  duration: {
    fast: '150ms',
    normal: '200ms',
    slow: '300ms',
  },
  timing: {
    ease: 'cubic-bezier(0.4, 0, 0.2, 1)',
    easeIn: 'cubic-bezier(0.4, 0, 1, 1)',
    easeOut: 'cubic-bezier(0, 0, 0.2, 1)',
    easeInOut: 'cubic-bezier(0.4, 0, 0.2, 1)',
  },
} as const

export const zIndex = {
  dropdown: 1000,
  sticky: 1020,
  fixed: 1030,
  modalBackdrop: 1040,
  modal: 1050,
  popover: 1060,
  tooltip: 1070,
  notification: 2000,
} as const

export const layout = {
  containerMaxWidth: '1280px',
  sidebarWidth: '240px',
  headerHeight: '56px',
  footerHeight: '56px',
  pagePadding: spacing[6],
  cardPadding: spacing[5],
} as const

/** student / parent → learn；其余 → console */
export function resolveUiMode(role?: string | null): UiMode {
  if (role === 'student' || role === 'parent') return 'learn'
  return 'console'
}

/**
 * 学科场景主题（乐园首页）。
 * 与 global.css 的 [data-subject] 令牌一一对应，色值以本表为单一来源；
 * 调整主题色时同时更新 CSS 变量块，保持一致。
 */
export type SubjectKey = 'english' | 'literacy' | 'math' | 'knowledge'

export interface SubjectTheme {
  /** 主场景（一句话定位） */
  scene: string
  /** 主题主色 */
  base: string
  /** 低对比背景色雾 */
  mist: string
  /** 纹样/分割细线 */
  line: string
  /** 图案描边色 */
  illustration: string
  /** 落在 base 面上的前景 */
  onSurface: string
}

export const subjects: Record<SubjectKey, SubjectTheme> = {
  english: {
    scene: '口语出发站',
    base: '#2b6cb0',
    mist: 'rgba(43, 108, 176, 0.16)',
    line: 'rgba(43, 108, 176, 0.22)',
    illustration: '#2b6cb0',
    onSurface: '#ffffff',
  },
  literacy: {
    scene: '纸上字工坊',
    base: '#d0493a',
    mist: 'rgba(208, 73, 58, 0.14)',
    line: 'rgba(208, 73, 58, 0.22)',
    illustration: '#c0402f',
    onSurface: '#ffffff',
  },
  math: {
    scene: '思维实验室',
    base: '#4f46e5',
    mist: 'rgba(79, 70, 229, 0.15)',
    line: 'rgba(79, 70, 229, 0.2)',
    illustration: '#4f46e5',
    onSurface: '#ffffff',
  },
  knowledge: {
    scene: '探索地图',
    base: '#0f9d76',
    mist: 'rgba(15, 157, 118, 0.15)',
    line: 'rgba(15, 157, 118, 0.22)',
    illustration: '#0f9d76',
    onSurface: '#ffffff',
  },
} as const

/** 学习状态（全模块统一）：未开始 / 学习中 / 已掌握 */
export type LearningState = 'todo' | 'learning' | 'done'

export function getStatusColor(status: 'success' | 'warning' | 'danger' | 'info' | 'default'): string {
  switch (status) {
    case 'success':
      return colors.success[500]
    case 'warning':
      return colors.warning[500]
    case 'danger':
      return colors.danger[500]
    case 'info':
      return colors.info[500]
    default:
      return colors.ink[500]
  }
}

export function getDifficultyColor(difficulty: number): string {
  switch (difficulty) {
    case 1:
      return colors.success[500]
    case 2:
      return colors.success[400]
    case 3:
      return colors.warning[500]
    case 4:
      return colors.warning[600]
    case 5:
      return colors.danger[500]
    default:
      return colors.ink[500]
  }
}

export function getScoreColor(score: number): string {
  if (score >= 90) return colors.success[500]
  if (score >= 80) return colors.success[400]
  if (score >= 70) return colors.warning[400]
  if (score >= 60) return colors.warning[500]
  return colors.danger[500]
}
