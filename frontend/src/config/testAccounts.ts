/**
 * 登录页「测试模式」用的测试账号清单。
 *
 * 账号来源：backend/init_db.py 的种子数据，本地库与生产库（60.205.216.41）均已存在。
 * 展示方式：默认隐藏，需长按登录页左上角品牌标识，或访问 /login?debug=1 开启；
 *          开启状态写入 localStorage，刷新后保持，可随时关闭。
 *
 * ⚠️ 这些凭据会随前端产物一起打包（反编译 APK / 查看 bundle 可见），
 *    仅可放测试账号，任何真实学生数据都不要加进来。
 */
export type TestAccountRole = 'student' | 'teacher' | 'parent' | 'admin'

export interface TestAccount {
  username: string
  password: string
  role: TestAccountRole
  /** 面板上的中文名 */
  label: string
  /** 用途说明，方便挑账号 */
  desc?: string
}

export const TEST_MODE_STORAGE_KEY = 'edu_test_mode'

export const TEST_ACCOUNTS: TestAccount[] = [
  { username: 'student1', password: 'student123', role: 'student', label: '学生 1', desc: '主力测试账号' },
  { username: 'student2', password: 'student123', role: 'student', label: '学生 2' },
  { username: 'student3', password: 'student123', role: 'student', label: '学生 3' },
  { username: 'teacher1', password: 'teacher123', role: 'teacher', label: '教师 1', desc: '布置作业 / 批阅' },
  { username: 'parent1', password: 'parent123', role: 'parent', label: '家长 1', desc: '查看学情报告' },
  { username: 'admin', password: 'admin123', role: 'admin', label: '管理员', desc: '后台数据管理' },
]

export const TEST_ROLE_LABELS: Record<TestAccountRole, string> = {
  student: '学生',
  teacher: '教师',
  parent: '家长',
  admin: '管理员',
}

export function findTestAccount(username: string): TestAccount | undefined {
  return TEST_ACCOUNTS.find((acc) => acc.username === username)
}

export function isTestModeEnabled(): boolean {
  return localStorage.getItem(TEST_MODE_STORAGE_KEY) === '1'
}

export function setTestModeEnabled(enabled: boolean) {
  if (enabled) {
    localStorage.setItem(TEST_MODE_STORAGE_KEY, '1')
  } else {
    localStorage.removeItem(TEST_MODE_STORAGE_KEY)
  }
}
