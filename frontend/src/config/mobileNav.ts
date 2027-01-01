/**
 * 移动端导航配置 —— 唯一配置源
 *
 * 三层导航结构：
 *   第1层 底部 Tab（showInTab 的项，学生端 4 个纯学科轴：首页/英语/识字/数学）
 *   第2层 首页功能中心（MobileHome 按 group 渲染分组网格）
 *   第3层 模块首页（如识字模块首页，聚合子功能 + 进度概览）
 *
 * 去重约定：
 *   - navGroups 里标 homeVisible: false 的分组不在首页出现（其子项由模块首页渲染，避免两层重复）
 *   - 三大乐园（英语/识字/数学）虽已是底部 Tab，仍保留在首页「学习中心」并列最前，
 *     作为新手的完整分发入口；它们的子功能只在各自模块首页出现，不在首页重复
 *   - 「我的」不再是底部 Tab，入口为首页欢迎卡 + 顶栏右上角头像
 *   - group 设为 'account' 的项不在首页出现，由「我的」页面（Profile）作为常用功能列表渲染。
 *     （现 account 组已空：作业、知识讲解均并入首页的「效率工具」组）
 *
 * 新增功能时只需在 navItems 里加一条配置，无需改动任何布局组件。
 */
import {
  Edit, Warning, Collection, User, DataLine, Link, Reading, House,
  Notebook, MagicStick, Files, Star, Trophy, Headset, Film, TrendCharts,
  MapLocation,
} from '@element-plus/icons-vue'
import type { Component } from 'vue'
import type { SubjectKey } from '@/styles/tokens'
import type { PatternName } from '@/components/common/subjectPatterns'

export type UserRole = 'student' | 'parent' | 'teacher' | 'admin' | 'superadmin'

/** 功能分组（决定首页网格的分区与顺序） */
export interface NavGroup {
  key: string
  label: string
  order: number
  /** 是否在首页网格展示，默认 true；置 false 表示该分组只由对应模块首页渲染 */
  homeVisible?: boolean
}

export interface NavItem {
  /** 唯一标识 */
  key: string
  /** 路由路径 */
  path: string
  /** 显示名称 */
  label: string
  /** 图标组件 */
  icon: Component
  /** 所属分组（对应 navGroups.key），不填则不在首页网格展示 */
  group?: string
  /** 可见角色，不填表示所有角色可见 */
  roles?: UserRole[]
  /** 是否作为底部 Tab */
  showInTab?: boolean
  /** Tab 栏显示文案（不填则用 label，用于 Tab 上要更短的名字） */
  tabLabel?: string
  /** Tab 栏排序（不填则复用 order） */
  tabOrder?: number
  /** 组内排序（越小越前） */
  order?: number
  /** 命中这些路径前缀时，视为该 Tab / 入口处于激活态 */
  matchPrefixes?: string[]
  /** 二级菜单（预留：模块内多级导航） */
  children?: NavItem[]
  /** 简短说明，首页网格可选展示 */
  description?: string
  /** 学科场景主题（用于首页「学习中心」磁贴与乐园页共用的学科色/纹样） */
  subject?: SubjectKey
  /** 主题插画角标名（首页磁贴右下角纹样） */
  corner?: PatternName
}

export const navGroups: NavGroup[] = [
  { key: 'learning', label: '学习中心', order: 1 },
  // 识字/数学子功能已在各自的 Tab 落地页（LiteracyHome / MathHome）展示，首页不再重复
  { key: 'literacy', label: '识字乐园', order: 2, homeVisible: false },
  { key: 'math', label: '数学乐园', order: 3, homeVisible: false },
  { key: 'insight', label: '学情分析', order: 4 },
  { key: 'family', label: '家长功能', order: 5 },
  { key: 'tools', label: '效率工具', order: 6 },
]

export const navItems: NavItem[] = [
  { key: 'translation', path: '/student/translation', label: '中译英', icon: Headset, group: 'learning', order: 5, description: '中文输入或说话，听英文表达' },
  // ===== 第1层：底部 Tab =====
  {
    key: 'home',
    path: '/portal',
    label: '首页',
    icon: House,
    showInTab: true,
    order: 1,
    // 「我的」的上一层就是首页，因此在「我的」页上首页仍高亮
    matchPrefixes: ['/dashboard', '/profile'],
  },
  {
    key: 'assignments',
    path: '/student/assignments',
    label: '作业',
    icon: Edit,
    group: 'tools',
    roles: ['student', 'superadmin'],
    order: 1,
    matchPrefixes: ['/student/assignment', '/student/result'],
    description: '待完成与已批改的作业',
  },
  {
    key: 'literacy-home',
    path: '/student/literacy',
    label: '识字乐园',
    tabLabel: '识字',
    icon: Notebook,
    group: 'learning',
    subject: 'literacy',
    corner: 'tianzige',
    roles: ['student', 'superadmin'],
    showInTab: true,
    tabOrder: 3,
    order: 2,
    description: '认字、识字本与跟读闯关',
    matchPrefixes: [
      '/student/characters', '/student/character-book',
      '/student/stories', '/student/story-generator', '/student/story/',
      '/student/pinyin', '/student/character-challenge',
    ],
  },
  {
    key: 'pinyin-challenge',
    path: '/student/character-challenge?mode=pinyin',
    label: '拼音闯关',
    icon: Trophy,
    group: 'learning',
    subject: 'literacy',
    roles: ['student', 'superadmin'],
    order: 4,
    description: '复习生字本，给汉字选拼音',
  },
  {
    key: 'parent-reports',
    path: '/parent/reports',
    label: '孩子报告',
    icon: DataLine,
    group: 'family',
    roles: ['parent'],
    showInTab: true,
    order: 1,
    matchPrefixes: ['/parent/report'],
    description: '查看孩子的学情报告',
  },
  {
    key: 'parent-bind',
    path: '/parent/bind',
    label: '绑定学生',
    icon: Link,
    group: 'family',
    roles: ['parent'],
    showInTab: true,
    order: 2,
    description: '关联孩子的学习账号',
  },
  {
    key: 'profile',
    path: '/profile',
    label: '我的',
    icon: User,
    order: 9,
  },

  // ===== 第2层：首页功能中心（仅网格展示） =====
  {
    key: 'explanations',
    path: '/student/explanations',
    label: '知识讲解',
    icon: Reading,
    group: 'tools',
    roles: ['student', 'superadmin'],
    order: 2,
    matchPrefixes: ['/explanations'],
    description: '按学科与知识点浏览讲解',
  },
  {
    key: 'mistakes',
    path: '/student/mistakes',
    label: '错题本',
    icon: Warning,
    group: 'insight',
    roles: ['student', 'superadmin'],
    order: 3,
    description: '错题回顾与复习打卡',
  },
  {
    key: 'recommendations',
    path: '/student/recommendations',
    label: '练习推荐',
    icon: Star,
    group: 'insight',
    roles: ['student', 'superadmin'],
    order: 4,
    description: '针对薄弱点的智能推荐',
  },
  {
    key: 'learning-loops',
    path: '/student/learning-loops',
    label: '学习闭环',
    icon: TrendCharts,
    group: 'insight',
    roles: ['student', 'superadmin'],
    order: 4.5,
    description: '定卡点、选练法、复测与下一步',
  },
  {
    key: 'exam-region',
    path: '/student/exam-region',
    label: '升学考区',
    icon: MapLocation,
    group: 'insight',
    roles: ['student', 'superadmin'],
    order: 4.6,
    description: '辽源主/南京辅等考区配置',
  },
  {
    key: 'learning-methods',
    path: '/student/learning-methods',
    label: '学习方法库',
    icon: Reading,
    group: 'insight',
    roles: ['student', 'admin', 'superadmin'],
    order: 5,
    description: '看人物画像，回听学习经历',
  },
  {
    key: 'notes',
    path: '/notes',
    label: '记事本',
    icon: Files,
    group: 'tools',
    order: 3,
    matchPrefixes: ['/notes'],
    description: '随手记录与管理笔记',
  },
  {
    key: 'english-home',
    path: '/student/english',
    label: '英语乐园',
    tabLabel: '英语',
    icon: Headset,
    group: 'learning',
    subject: 'english',
    corner: 'bubble',
    roles: ['student', 'superadmin'],
    showInTab: true,
    tabOrder: 2,
    order: 1,
    matchPrefixes: ['/student/english', '/student/grammar', '/student/dialogue', '/student/videos', '/student/listening'],
    description: '背单词、随手练、语法与对话',
  },
  {
    key: 'power-up',
    path: '/student/english/power-up',
    label: 'Power Up 专项练习',
    icon: Notebook,
    group: 'learning',
    subject: 'english',
    roles: ['student', 'superadmin'],
    order: 2,
    description: '按单元练习，交卷后逐题复盘',
  },
  // 以下三项是英语乐园的子功能，入口在 EnglishHome 内，不再在首页网格重复列出
  // （保留配置仅为复用图标/说明与路由标题解析）
  {
    key: 'grammar',
    path: '/student/grammar',
    label: '英语语法',
    icon: Reading,
    roles: ['student', 'superadmin'],
    order: 5.5,
    matchPrefixes: ['/student/grammar'],
    description: '系统学习语法知识与闯关',
  },
  {
    key: 'dictation',
    path: '/student/english/dictation',
    label: '英语听写',
    icon: Headset,
    roles: ['student', 'superadmin'],
    order: 5.7,
    matchPrefixes: ['/student/english/dictation'],
    description: '听音写词，强化拼写与听力',
  },
  {
    key: 'video-shadowing',
    path: '/student/videos',
    label: '视频跟读',
    icon: Film,
    roles: ['student', 'superadmin'],
    order: 5.8,
    matchPrefixes: ['/student/video'],
    description: '选一集动画，逐句跟读学口语',
  },
  {
    key: 'math-home',
    path: '/student/math',
    label: '数学乐园',
    tabLabel: '数学',
    icon: TrendCharts,
    group: 'learning',
    subject: 'math',
    corner: 'grid',
    roles: ['student', 'superadmin'],
    showInTab: true,
    tabOrder: 4,
    order: 3,
    matchPrefixes: ['/student/math'],
    description: '口算练习与数学闯关',
  },
  {
    key: 'knowledge-atlas',
    path: '/student/knowledge-atlas',
    label: '知识地图',
    icon: MapLocation,
    group: 'learning',
    roles: ['student', 'superadmin'],
    order: 4,
    matchPrefixes: ['/student/knowledge-atlas', '/knowledge-atlas-preview'],
    description: '按年级与主线找知识点，看讲解并练习',
  },
  {
    key: 'reading',
    path: '/student/reading',
    label: '阅读闯关',
    icon: Reading,
    group: 'learning',
    roles: ['student', 'superadmin'],
    order: 5,
    matchPrefixes: ['/student/reading'],
    description: '读好书闯关测试，检验掌握程度',
  },
  {
    key: 'park',
    path: '/student/park',
    label: '知识乐园',
    icon: Trophy,
    group: 'learning',
    subject: 'knowledge',
    corner: 'waypoint',
    roles: ['student', 'superadmin'],
    order: 6,
    matchPrefixes: ['/student/park'],
    description: '先学习再做题，层层闯关涨知识',
  },

  // 识字乐园分组
  {
    key: 'character-learning',
    path: '/student/characters',
    label: '识字学习',
    icon: Notebook,
    group: 'literacy',
    roles: ['student', 'superadmin'],
    order: 1,
    description: '田字格认字与标记',
  },
  {
    key: 'pinyin-classroom',
    path: '/student/pinyin',
    label: '拼音小课堂',
    icon: Headset,
    group: 'literacy',
    roles: ['student', 'superadmin'],
    order: 2,
    description: '学声韵调，练听辨拼读',
  },
  {
    key: 'character-book',
    path: '/student/character-book',
    label: '我的识字本',
    icon: Files,
    group: 'literacy',
    roles: ['student', 'superadmin'],
    order: 3,
    description: '生字掌握档案与复习',
  },
  {
    key: 'story-generator',
    path: '/student/story-generator',
    label: 'AI故事',
    icon: MagicStick,
    group: 'literacy',
    roles: ['student', 'superadmin'],
    order: 4,
    description: '用学过的字生成小故事',
  },
  {
    key: 'stories',
    path: '/student/stories',
    label: '我的故事',
    icon: Reading,
    group: 'literacy',
    roles: ['student', 'superadmin'],
    order: 5,
    matchPrefixes: ['/student/story/'],
    description: '阅读故事并做小测',
  },
  {
    key: 'character-challenge',
    path: '/student/character-challenge',
    label: '识字闯关',
    icon: Trophy,
    group: 'literacy',
    roles: ['student', 'superadmin'],
    order: 6,
    description: '跟读闯关与拼音测验',
  },

  // 数学乐园分组
  {
    key: 'calc-daily',
    path: '/student/math/calc-daily',
    label: '口算天天练',
    icon: Trophy,
    group: 'math',
    roles: ['student', 'superadmin'],
    order: 1,
    description: '每日定量口算，限时挑战',
  },
  {
    key: 'math-practice',
    path: '/student/math/practice-home',
    label: '数学随手练',
    icon: Edit,
    group: 'math',
    roles: ['student', 'superadmin'],
    order: 2,
    description: '选知识点做几道题',
  },
  {
    key: 'math-challenge',
    path: '/student/math/challenge',
    label: '数学闯关',
    icon: Trophy,
    group: 'math',
    roles: ['student', 'superadmin'],
    order: 3,
    description: '闯关挑战，层层递进',
  },
  {
    key: 'math-thinking',
    path: '/student/math/thinking',
    label: '数学思维馆',
    icon: MagicStick,
    group: 'math',
    roles: ['student', 'superadmin'],
    order: 4,
    matchPrefixes: ['/student/math/thinking'],
    description: '知识讲解、分层练习与学习反馈',
  },

  // 学情分析分组
  {
    key: 'reports',
    path: '/student/reports',
    label: '学习报告',
    icon: DataLine,
    group: 'insight',
    roles: ['student', 'superadmin'],
    order: 1,
    description: '成绩趋势与知识点掌握',
  },
  {
    key: 'knowledge-profile',
    path: '/student/knowledge-profile',
    label: '知识画像',
    icon: Collection,
    group: 'insight',
    roles: ['student', 'superadmin'],
    order: 2,
    description: '真会/假会/模糊的认知诊断',
  },
]

/** 页面标题映射（补充非导航项的页面标题；桌面顶栏/移动顶栏/浏览器标题唯一配置源） */
export const extraPageTitles: Record<string, string> = {
  '/portal': '首页',
  '/dashboard': '首页',
  '/profile': '个人信息',
  '/settings': '设置',
  '/student/literacy': '识字乐园',
  '/student/pinyin': '拼音小课堂',
  '/student/english': '英语乐园',
  '/student/math': '数学乐园',
  '/student/math/thinking': '数学思维馆',
  '/student/math/thinking/map': '课程地图',
  '/student/math/thinking/knowledge-course/queue': '排队问题方法课',
  // ---- 管理端 ----
  '/admin/users': '用户管理',
  '/admin/classes': '班级管理',
  '/admin/knowledge': '知识点管理',
  '/admin/textbooks': '教材管理',
  '/admin/knowledge-import': '知识点导入',
  '/admin/prerequisites': '前置关系管理',
  '/admin/explanations': '讲解管理',
  '/admin/math-thinking-cards': '数学思维课程生产台',
  '/admin/prompts': '提示词管理',
  '/admin/distill/tasks': '知识蒸馏',
  '/admin/characters': '字库管理',
  // ---- 教师端 ----
  '/teacher/questions': '题库管理',
  '/teacher/question-generate': '智能出题',
  '/teacher/exams': '试卷管理',
  '/teacher/assignments': '作业管理',
  '/teacher/paper-review': '拍照批改复核',
  '/teacher/reports': '班级报告',
  '/teacher/knowledge-graph': '班级知识图谱',
  '/teacher/literacy': '识字进度',
}

/** 动态路径的标题规则（按前缀匹配） */
export const dynamicPageTitles: Array<{ prefix: string; title: string }> = [
  { prefix: '/student/math/thinking/lesson/', title: '思维探索' },
  { prefix: '/student/assignment/', title: '做作业' },
  { prefix: '/student/result/', title: '作业结果' },
  { prefix: '/student/story/', title: '故事阅读' },
  { prefix: '/student/english/practice/', title: '英语随手练' },
  { prefix: '/student/english/word-study', title: '单词学习' },
  { prefix: '/student/english/vocab-book', title: '词书浏览' },
  { prefix: '/student/english/word-learn', title: '背单词' },
  { prefix: '/student/english/vocab', title: '背单词' },
  { prefix: '/student/grammar/intro/', title: '语法知识介绍' },
  { prefix: '/student/grammar/challenge', title: '语法闯关' },
  { prefix: '/student/grammar', title: '英语语法' },
  { prefix: '/student/dialogue/intro/', title: '场景对话学习' },
  { prefix: '/student/dialogue/challenge', title: '对话闯关' },
  { prefix: '/student/dialogue', title: '情景对话' },
  { prefix: '/student/math/practice/', title: '数学随手练' },
  { prefix: '/student/math/calc-daily', title: '口算天天练' },
  { prefix: '/student/math/challenge', title: '数学闯关' },
  { prefix: '/student/park', title: '知识乐园' },
  { prefix: '/student/park/unit/', title: '乐园学习' },
  { prefix: '/student/park/level/', title: '乐园闯关' },
  { prefix: '/student/videos/course/', title: '视频跟读' },
  { prefix: '/student/videos/episode/', title: '视频跟读' },
  { prefix: '/explanations/', title: '知识讲解' },
  { prefix: '/parent/report/', title: '孩子报告' },
  { prefix: '/notes/', title: '笔记' },
]

function visibleTo(item: NavItem, role?: string): boolean {
  if (!item.roles) return true
  if (!item.roles.length) return false
  return item.roles.includes(role as UserRole)
}

/** 底部 Tab 列表（按角色过滤 + tabOrder 排序） */
export function getTabs(role?: string): NavItem[] {
  return navItems
    .filter((item) => item.showInTab && visibleTo(item, role))
    .sort((a, b) => (a.tabOrder ?? a.order ?? 99) - (b.tabOrder ?? b.order ?? 99))
}

/** 首页功能网格（按分组聚合，空分组与 homeVisible: false 的分组自动省略） */
export function getHomeGroups(role?: string): Array<{ group: NavGroup; items: NavItem[] }> {
  return navGroups
    .slice()
    .sort((a, b) => a.order - b.order)
    .filter((group) => group.homeVisible !== false)
    .map((group) => ({
      group,
      items: navItems
        .filter((item) => item.group === group.key && visibleTo(item, role))
        .sort((a, b) => (a.order ?? 99) - (b.order ?? 99)),
    }))
    .filter((entry) => entry.items.length > 0)
}

/** 指定分组下的功能项（模块首页用） */
export function getGroupItems(groupKey: string, role?: string): NavItem[] {
  return navItems
    .filter((item) => item.group === groupKey && visibleTo(item, role))
    .sort((a, b) => (a.order ?? 99) - (b.order ?? 99))
}

/** 判断某导航项是否命中当前路由 */
export function isNavActive(item: NavItem, currentPath: string): boolean {
  if (currentPath === item.path) return true
  if (currentPath.startsWith(item.path + '/')) return true
  return (item.matchPrefixes || []).some((prefix) => currentPath.startsWith(prefix))
}

/** 根据路由路径解析页面标题 */
export function resolvePageTitle(currentPath: string): string {
  if (extraPageTitles[currentPath]) return extraPageTitles[currentPath]

  const matched = navItems.find((item) => item.path === currentPath)
  if (matched) return matched.label

  const dynamic = dynamicPageTitles.find((rule) => currentPath.startsWith(rule.prefix))
  if (dynamic) return dynamic.title

  return '墨纸学堂'
}

/**
 * 返回上一级路由映射
 * 精确匹配优先于前缀匹配，匹配不到时回退到首个 Tab 根路径
 */
const parentRouteMap: Record<string, string> = {
  // 识字乐园子页
  '/student/characters': '/student/literacy',
  '/student/pinyin': '/student/literacy',
  '/student/character-book': '/student/literacy',
  '/student/story-generator': '/student/literacy',
  '/student/stories': '/student/literacy',
  '/student/character-challenge': '/student/literacy',
  // 英语乐园子页（语法/对话/听写/听力/跟读均下沉为英语乐园的子功能）
  '/student/english': '/portal',
  '/student/english/practice-home': '/student/english',
  '/student/english/power-up': '/student/english',
  '/student/english/practice-select': '/student/english/practice-home',
  '/student/english/practice-stats': '/student/english/practice-home',
  '/student/english/vocab': '/student/english',
  '/student/english/word-learn': '/student/english',
  '/student/english/vocab-book': '/student/english/word-learn',
  '/student/english/word-study': '/student/english/vocab-book',
  '/student/english/roleplay': '/student/english',
  '/student/english/dictation': '/student/english',
  '/student/english/listening': '/student/english',
  '/student/grammar': '/student/english',
  // 语法模块子页
  '/student/grammar/intro': '/student/grammar',
  '/student/grammar/challenge': '/student/grammar',
  '/student/grammar/samples': '/student/grammar',
  // 情景对话模块子页
  '/student/dialogue': '/student/english',
  '/student/dialogue/intro': '/student/dialogue',
  '/student/dialogue/challenge': '/student/dialogue',
  // 数学乐园子页
  '/student/math': '/portal',
  '/student/math/calc-daily': '/student/math',
  '/student/math/practice-home': '/student/math',
  '/student/math/challenge': '/student/math',
  // 其他模块
  '/student/assignments': '/profile',
  '/student/explanations': '/profile',
  '/student/videos': '/student/english',
  '/profile': '/portal',
  '/student/mistakes': '/portal',
  '/student/recommendations': '/portal',
  '/student/learning-methods': '/portal',
  '/student/reading': '/portal',
  '/student/paper-upload': '/student/homework',
  '/student/park': '/portal',
  '/student/reports': '/portal',
  '/student/knowledge-profile': '/portal',
  '/student/homework': '/student/assignments',
  '/settings': '/profile',
}

/** 前缀匹配规则（动态路由用）：按路径长度降序，确保最长前缀优先 */
const parentRouteRules: Array<{ prefix: string; parent: string }> = [
  { prefix: '/student/learning-methods/people/', parent: '/student/learning-methods' },
  { prefix: '/student/reading/book/', parent: '/student/reading' },
  { prefix: '/student/homework/upload/', parent: '/student/homework' },
  { prefix: '/student/homework/confirm/', parent: '/student/homework' },
  { prefix: '/student/homework/report/', parent: '/student/homework' },
  { prefix: '/student/assignment/', parent: '/student/assignments' },
  { prefix: '/student/result/', parent: '/student/assignments' },
  { prefix: '/student/story/', parent: '/student/stories' },
  { prefix: '/student/english/practice/', parent: '/student/english' },
  { prefix: '/student/grammar/intro/', parent: '/student/grammar' },
  { prefix: '/student/dialogue/intro/', parent: '/student/dialogue/intro' },
  { prefix: '/student/math/practice/', parent: '/student/math' },
  { prefix: '/student/math/calc-daily/', parent: '/student/math/calc-daily' },
  // 知识乐园：地图→学科列表，关卡/单元→所属地图（页内 registerPageBack 会带更精确的父级）
  { prefix: '/student/park/unit/', parent: '/student/park' },
  { prefix: '/student/park/level/', parent: '/student/park' },
  { prefix: '/student/park/', parent: '/student/park' },
  // 视频跟读：剧集→课程详情→课程列表
  { prefix: '/student/videos/episode/', parent: '/student/videos' },
  { prefix: '/student/videos/course/', parent: '/student/videos' },
  { prefix: '/explanations/', parent: '/student/explanations' },
  { prefix: '/student/reading/', parent: '/student/reading' },
  { prefix: '/teacher/assignment-report/', parent: '/teacher/assignments' },
  { prefix: '/admin/explanations/', parent: '/admin/explanations' },
  { prefix: '/parent/report/', parent: '/parent/reports' },
  // 记事本：编辑页 → 笔记列表（列表页本身回首页）
  { prefix: '/notes/', parent: '/notes' },
].sort((a, b) => b.prefix.length - a.prefix.length)

/** 获取当前页面的父级路由路径 */
export function getParentRoute(currentPath: string, fallback = '/portal'): string {
  // 1. 精确匹配
  if (parentRouteMap[currentPath]) return parentRouteMap[currentPath]
  // 2. 前缀匹配（最长优先）
  for (const rule of parentRouteRules) {
    if (currentPath.startsWith(rule.prefix)) return rule.parent
  }
  // 3. 兜底
  return fallback
}
