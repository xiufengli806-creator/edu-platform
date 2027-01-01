import request from '@/utils/request'

// 生字数据
export interface Character {
  id: string
  grade: number
  semester: string
  unit: string | null
  character: string
  pinyin: string | null
  stroke_count: number | null
  radical: string | null
  structure: string | null
  words: string[]
  meaning: string | null
  example_sentence: string | null
  order_index: number
}

// 学生识字记录
export interface StudentCharacterRecord {
  id: string
  character_id: string
  character: string
  status: 'unknown' | 'learning' | 'mastered'
  review_count: number
  correct_count: number
  last_reviewed_at: string | null
  mastered_at: string | null
  updated_at: string | null
  grade: number
  semester: string
  pinyin: string | null
  words: string[]
  example_sentence: string | null
  stroke_count: number | null
  radical: string | null
  structure: string | null
  unit: string | null
}

// 年级统计
export interface GradeStats {
  grade: number
  semester: string
  mastered_count: number
}

// 学生统计
export interface StudentStats {
  total_records: number
  mastered: number
  learning: number
  unknown: number
  by_grade: GradeStats[]
}

// 故事数据
export interface CharacterStory {
  id: string
  title: string | null
  content: string
  characters_used: string[]
  image_url: string | null
  grade: number | null
  semester: string | null
  read_count: number
  is_read: boolean
  reading_progress?: number
  current_page?: number
  total_pages?: number
  completed_at?: string | null
  created_at: string
}

// 生字完整信息（阅读器点字详情 / 小测出题用）
export interface StoryCharacterDetail {
  id: string
  character: string
  pinyin: string | null
  meaning: string | null
  example_sentence: string | null
  words: string[]
  stroke_count: number | null
  radical: string | null
  structure: string | null
  grade: number
  semester: string
}

// 小测干扰项备选
export interface DistractorChar {
  character: string
  pinyin: string | null
  words: string[]
}

// 故事详情（阅读器）
export interface StoryDetail extends CharacterStory {
  extra_characters: string[]
  image_svg: string | null
  time_spent: number
  character_details: StoryCharacterDetail[]
  distractor_pool: DistractorChar[]
  quiz_count: number
  last_quiz: { total_count: number; correct_count: number; created_at: string | null } | null
}

// 小测逐题结果
export interface QuizResultItem {
  character_id: string
  character: string
  question_type: 'char2pinyin' | 'pinyin2char' | 'word'
  is_correct: boolean
}

// 识字进度概览
export interface LiteracyOverview {
  total_characters: number
  mastered: number
  learning: number
  unknown: number
  mastery_rate: number
  story_total: number
  story_finished: number
  quiz_count: number
  quiz_accuracy: number
  recent_story: {
    id: string
    title: string | null
    reading_progress: number
    current_page: number
    total_pages: number
    completed_at: string | null
  } | null
}

// 获取年级列表
export async function getGradeList() {
  const response = await request.get('/api/v1/characters/grades')
  return response.data
}

// 生字本按年级分布（识字闯关年级选项来源）
export interface BookGrade {
  grade: number
  semester: string
  total: number
  pinyin_total: number
  mastered: number
  learning: number
  unknown: number
  last_studied_at: string | null
}

export async function getBookGrades(): Promise<{ grades: BookGrade[]; total: number }> {
  const response = await request.get('/api/v1/characters/student/book-grades')
  return response.data
}

// 获取生字列表
export async function getCharacterList(
  grade: number,
  semester: string,
  unit?: string,
  page = 1,
  pageSize = 50
) {
  const params: Record<string, any> = { grade, semester, page, page_size: pageSize }
  if (unit) params.unit = unit
  const response = await request.get('/api/v1/characters/list', { params })
  return response.data
}

// 获取生字详情
export async function getCharacterDetail(characterId: string) {
  const response = await request.get(`/api/v1/characters/${characterId}`)
  return response.data
}

// 获取学生识字记录
export async function getStudentRecords(status?: string, grade?: number, semester?: string) {
  const params: Record<string, any> = {}
  if (status) params.status = status
  if (grade) params.grade = grade
  if (semester) params.semester = semester
  const response = await request.get('/api/v1/characters/student/records', { params })
  return response.data
}

// 标记生字状态
export async function markCharacter(characterId: string, status: string, learnOnce = false) {
  const response = await request.post('/api/v1/characters/student/mark', {
    character_id: characterId,
    status,
    learn_once: learnOnce,
  })
  return response.data
}

export async function resetCharacterSemester(grade: number, semester: string) {
  await request.post('/api/v1/characters/student/reset-semester', null, {
    params: { grade, semester },
  })
}

// 批量标记生字
export async function batchMarkCharacters(marks: Array<{ character_id: string; status: string }>) {
  const response = await request.post('/api/v1/characters/student/batch-mark', marks)
  return response.data
}

// 复习字接口
export interface ReviewChar {
  id: string
  record_id: string
  character_id: string
  character: string
  pinyin: string | null
  status: string
  words: string[]
  example_sentence: string | null
  stroke_count: number | null
  radical: string | null
  structure: string | null
  grade: number
  semester: string
  unit: string | null
  updated_at: string | null
}

// 获取复习字（昨日/今日）
export async function getReviewChars(mode: 'yesterday' | 'today') {
  const response = await request.get('/api/v1/characters/student/review-chars', { params: { mode } })
  return response.data as { items: ReviewChar[]; count: number }
}

// 删除识字记录
export async function deleteStudentRecord(recordId: string) {
  const response = await request.delete(`/api/v1/characters/student/records/${recordId}`)
  return response.data
}

// 获取学生识字统计
export async function getStudentStats() {
  const response = await request.get('/api/v1/characters/student/stats')
  return response.data
}

// 获取学生故事列表
export async function getStudentStories() {
  const response = await request.get('/api/v1/characters/student/stories')
  return response.data
}

// 标记故事已读
export async function markStoryRead(storyId: string) {
  const response = await request.post(`/api/v1/characters/student/stories/read/${storyId}`)
  return response.data
}

// ============ 第二步：识字本增强 ============

// 分组记录
export interface GroupedRecords {
  grade: number
  semester: string
  units: Record<string, {
    name: string
    characters: Array<{
      id: string
      character_id: string
      character: string
      pinyin: string | null
      status: string
      review_count: number
      last_reviewed_at: string | null
      created_at: string | null
    }>
  }>
}

// 获取分组记录
export async function getGroupedRecords() {
  const response = await request.get('/api/v1/characters/student/records/grouped')
  return response.data as GroupedRecords[]
}

// 复习推荐
export interface ReviewRecommendation {
  character_id: string
  character: string
  status: string
  review_count: number
  last_reviewed_at: string | null
  priority: number
  pinyin?: string
  words?: string[]
  grade?: number
  semester?: string
}

// 获取复习推荐
export async function getReviewRecommendations(limit = 20) {
  const response = await request.get('/api/v1/characters/student/review-recommendations', {
    params: { limit }
  })
  return response.data as ReviewRecommendation[]
}

// 学习进度
export interface LearningProgress {
  grade: number
  semester: string
  total: number
  mastered: number
  learning: number
  unknown: number
  progress_rate: number
}

// 获取学习进度
export async function getLearningProgress() {
  const response = await request.get('/api/v1/characters/student/progress')
  return response.data as LearningProgress[]
}

// ============ 第三步：AI故事 ============

// 故事生成配置
export interface StoryGenerateConfig {
  character_ids: string[]
  grade: number
  semester: string
  theme: string
  word_count: number
  extra_char_count: number
  illustration_style: string
}

// 生成的故事
export interface GeneratedStory {
  id: string
  title: string
  content: string
  characters_used: string[]
  extra_characters: string[]
  image_svg: string
  created_at: string
}

// 生成故事
export async function generateStory(config: StoryGenerateConfig) {
  const response = await request.post('/api/v1/characters/student/stories/generate', config)
  return response.data as GeneratedStory
}

// 删除故事
export async function deleteStory(storyId: string) {
  const response = await request.delete(`/api/v1/characters/student/stories/${storyId}`)
  return response.data
}

// ============ 故事阅读器与读后小测 ============

// 获取单篇故事详情（含阅读进度、生字详情、干扰项备选）
export async function getStoryDetail(storyId: string) {
  const response = await request.get(`/api/v1/characters/student/stories/${storyId}`)
  return response.data as StoryDetail
}

// 更新阅读进度
export async function updateStoryProgress(
  storyId: string,
  data: { current_page: number; total_pages: number; time_increment?: number }
) {
  const response = await request.patch(
    `/api/v1/characters/student/stories/${storyId}/progress`,
    data
  )
  return response.data as {
    reading_progress: number
    current_page: number
    total_pages: number
    time_spent: number
    completed_at: string | null
    just_completed: boolean
  }
}

// 提交读后小测结果（答对->已掌握，答错->学习中）
export async function submitStoryQuiz(storyId: string, items: QuizResultItem[]) {
  const response = await request.post(
    `/api/v1/characters/student/stories/${storyId}/quiz-result`,
    { items }
  )
  return response.data as {
    total_count: number
    correct_count: number
    mastered_count: number
    need_review_count: number
  }
}

// 学生识字进度概览
export async function getLiteracyOverview() {
  const response = await request.get('/api/v1/characters/student/literacy-overview')
  return response.data as LiteracyOverview
}

// ============ 字库管理（管理员） ============

export interface AdminCharacter {
  id: string
  grade: number
  semester: string
  unit: string | null
  character: string
  pinyin: string | null
  stroke_count: number | null
  radical: string | null
  structure: string | null
  words: string[]
  order_index: number
}

export interface AdminCharacterListResponse {
  items: AdminCharacter[]
  total: number
  page: number
  page_size: number
}

// 管理员：获取生字列表
export async function adminListCharacters(params: {
  grade?: number
  semester?: string
  unit?: string
  search?: string
  page?: number
  page_size?: number
}) {
  const response = await request.get('/api/v1/characters/admin/list', { params })
  return response.data as AdminCharacterListResponse
}

// 管理员：创建生字
export async function adminCreateCharacter(data: {
  grade: number
  semester: string
  unit?: string
  character: string
  pinyin?: string
  stroke_count?: number
  radical?: string
  structure?: string
  words?: string[]
  order_index?: number
}) {
  const response = await request.post('/api/v1/characters/admin/create', data)
  return response.data
}

// 管理员：更新生字
export async function adminUpdateCharacter(id: string, data: Partial<{
  grade: number
  semester: string
  unit: string
  character: string
  pinyin: string
  stroke_count: number
  radical: string
  structure: string
  words: string[]
  order_index: number
}>) {
  const response = await request.put(`/api/v1/characters/admin/${id}`, data)
  return response.data
}

// 管理员：删除生字
export async function adminDeleteCharacter(id: string) {
  const response = await request.delete(`/api/v1/characters/admin/${id}`)
  return response.data
}

// 管理员：批量创建生字
export async function adminBatchCreateCharacters(characters: Array<{
  grade: number
  semester: string
  unit?: string
  character: string
  pinyin?: string
  stroke_count?: number
  radical?: string
  structure?: string
  words?: string[]
  order_index?: number
}>) {
  const response = await request.post('/api/v1/characters/admin/batch-create', { characters })
  return response.data
}

// ============ 教材管理（管理员） ============

export interface TextbookCharacter {
  id: string
  character: string
  pinyin: string | null
  stroke_count: number | null
  radical: string | null
  structure: string | null
  words: string[]
  order_index: number
}

export interface TextbookCharactersResponse {
  textbook: {
    id: string
    name: string
    grade: number
    semester: string
    publisher: string
  }
  units: Record<string, TextbookCharacter[]>
  total_count: number
}

export interface GradeStatsItem {
  grade: number
  semester: string
  character_count: number
}

// 管理员：获取教材列表
export async function adminListTextbooks(params?: { grade?: number; semester?: string }) {
  const response = await request.get('/api/v1/characters/admin/textbooks', { params })
  return response.data as Textbook[]
}

// 管理员：创建教材
export async function adminCreateTextbook(data: {
  name: string
  grade: number
  semester: string
  publisher?: string
  subject?: string
  total_required?: number
}) {
  const response = await request.post('/api/v1/characters/admin/textbooks', data)
  return response.data
}

// 管理员：更新教材
export async function adminUpdateTextbook(id: string, data: Partial<{
  name: string
  grade: number
  semester: string
  publisher: string
  subject: string
  status: string
}>) {
  const response = await request.put(`/api/v1/characters/admin/textbooks/${id}`, data)
  return response.data
}

// 管理员：删除教材
export async function adminDeleteTextbook(id: string) {
  const response = await request.delete(`/api/v1/characters/admin/textbooks/${id}`)
  return response.data
}

// 管理员：为教材批量导入生字
export async function adminImportTextbookCharacters(textbookId: string, characters: Array<{
  grade: number
  semester: string
  unit?: string
  character: string
  pinyin?: string
  stroke_count?: number
  radical?: string
  structure?: string
  words?: string[]
  order_index?: number
}>) {
  const response = await request.post('/api/v1/characters/admin/textbooks/import', {
    textbook_id: textbookId,
    characters
  })
  return response.data
}

// 管理员：获取教材下的生字
export async function adminGetTextbookCharacters(textbookId: string) {
  const response = await request.get(`/api/v1/characters/admin/textbooks/${textbookId}/characters`)
  return response.data as TextbookCharactersResponse
}

// 管理员：获取年级字库统计
export async function adminGetGradeStats() {
  const response = await request.get('/api/v1/characters/admin/textbooks/grade-stats')
  return response.data as GradeStatsItem[]
}

// ============ 标准字表管理（管理员） ============

export interface StandardCharItem {
  id?: string
  character: string
  unit?: string
  order_index?: number
  is_required_write?: boolean
}

export interface StandardCharListResponse {
  textbook: {
    id: string
    name: string
    grade: number
    semester: string
    publisher: string
  }
  units: Record<string, StandardCharItem[]>
  total_count: number
}

export interface CoverageResponse {
  textbook: {
    id: string
    name: string
    grade: number
    semester: string
  }
  standard_count: number
  imported_count: number
  matched_count: number
  missing_count: number
  coverage_rate: number
  missing_characters: Array<{
    character: string
    unit: string | null
    order_index: number
  }>
}

// 教材数据（含覆盖率）
export interface Textbook {
  id: string
  name: string
  grade: number
  semester: string
  semester_display: string
  publisher: string
  imported_count: number
  standard_count: number
  matched_count: number
  coverage_rate: number
  status: string
  created_at: string
}

// 管理员：获取教材标准字表
export async function adminGetStandardChars(textbookId: string) {
  const response = await request.get(`/api/v1/characters/admin/textbooks/${textbookId}/standard`)
  return response.data as StandardCharListResponse
}

// 管理员：设置教材标准字表（覆盖式）
export async function adminSetStandardChars(textbookId: string, characters: StandardCharItem[]) {
  const response = await request.post(`/api/v1/characters/admin/textbooks/${textbookId}/standard`, { characters })
  return response.data
}

// 管理员：追加生字到标准字表
export async function adminAppendStandardChars(textbookId: string, characters: StandardCharItem[]) {
  const response = await request.post(`/api/v1/characters/admin/textbooks/${textbookId}/standard/append`, { characters })
  return response.data
}

// 管理员：删除标准字表中的字
export async function adminDeleteStandardChar(textbookId: string, charId: string) {
  const response = await request.delete(`/api/v1/characters/admin/textbooks/${textbookId}/standard/${charId}`)
  return response.data
}

// 管理员：获取教材覆盖率
export async function adminGetCoverage(textbookId: string) {
  const response = await request.get(`/api/v1/characters/admin/textbooks/${textbookId}/coverage`)
  return response.data as CoverageResponse
}

// ============ 教师端：班级识字进度与故事审核 ============

export interface TeacherClassOption {
  id: string
  name: string
  grade: number | null
  student_count: number
}

export interface ClassProgressStudent {
  user_id: string
  username: string
  real_name: string
  grade: number | null
  mastered: number
  learning: number
  unknown: number
  total_characters: number
  mastery_rate: number
  story_total: number
  story_finished: number
  quiz_count: number
  quiz_accuracy: number | null
  last_active_at: string | null
}

export interface ClassProgressResponse {
  summary: {
    student_count: number
    active_count: number
    avg_mastery_rate: number
    total_characters: number
    story_total: number
    story_finished: number
  } | null
  students: ClassProgressStudent[]
}

export interface TeacherStoryItem {
  id: string
  title: string | null
  content: string
  characters_used: string[]
  image_svg: string | null
  student_name: string
  reading_progress: number
  is_read: boolean
  is_hidden: boolean
  created_at: string | null
}

// 教师：可查看的班级列表
export async function getTeacherLiteracyClasses() {
  const response = await request.get('/api/v1/characters/teacher/my-classes')
  return response.data as TeacherClassOption[]
}

// 教师：班级识字进度
export async function getClassLiteracyProgress(classId: string, grade?: number) {
  const params: Record<string, any> = { class_id: classId }
  if (grade) params.grade = grade
  const response = await request.get('/api/v1/characters/teacher/class-progress', { params })
  return response.data as ClassProgressResponse
}

// 教师：班级学生故事列表
export async function getClassStories(classId: string) {
  const response = await request.get('/api/v1/characters/teacher/stories', {
    params: { class_id: classId },
  })
  return response.data as TeacherStoryItem[]
}

// 教师：下架 / 恢复故事
export async function setStoryHidden(storyId: string, isHidden: boolean) {
  const response = await request.patch(
    `/api/v1/characters/teacher/stories/${storyId}/hidden`,
    { is_hidden: isHidden }
  )
  return response.data as { id: string; is_hidden: boolean }
}
