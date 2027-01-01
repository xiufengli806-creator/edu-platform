import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/store/auth'
import { initNavStack } from '@/composables/useNavStack'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/knowledge-atlas-preview',
      name: 'KnowledgeAtlasPreview',
      component: () => import('@/views/student/KnowledgeAtlas.vue'),
      meta: { requiresAuth: false },
    },
    {
      path: '/login',
      name: 'Login',
      component: () => import('@/views/Login.vue'),
      meta: { requiresAuth: false },
    },
    {
      path: '/register',
      name: 'Register',
      component: () => import('@/views/Register.vue'),
      meta: { requiresAuth: false },
    },
    {
      path: '/',
      component: () => import('@/components/layout/AppLayout.vue'),
      meta: { requiresAuth: true },
      children: [
        { path: 'student/translation', name: 'ChineseEnglishTranslation', component: () => import('@/views/student/Translation.vue') },
        {
          path: '',
          redirect: '/portal',
        },
        {
          path: 'portal',
          name: 'Portal',
          component: () => import('@/views/Portal.vue'),
        },
        {
          path: 'dashboard',
          name: 'Dashboard',
          // 旧仪表盘为占位页，统一进入 Portal
          redirect: '/portal',
        },
        {
          path: 'profile',
          name: 'Profile',
          component: () => import('@/views/Profile.vue'),
        },
        {
          path: 'settings',
          name: 'Settings',
          component: () => import('@/views/Settings.vue'),
        },
        // Admin routes
        {
          path: 'admin/users',
          name: 'AdminUsers',
          component: () => import('@/views/admin/UserList.vue'),
          meta: { roles: ['admin'] },
        },
        {
          path: 'admin/classes',
          name: 'AdminClasses',
          component: () => import('@/views/admin/ClassList.vue'),
          meta: { roles: ['admin'] },
        },
        {
          path: 'admin/knowledge',
          name: 'AdminKnowledge',
          component: () => import('@/views/admin/knowledge/KnowledgePointList.vue'),
          meta: { roles: ['admin'] },
        },
        {
          path: 'admin/prerequisites',
          name: 'AdminPrerequisites',
          component: () => import('@/views/admin/knowledge/PrerequisiteManage.vue'),
          meta: { roles: ['admin', 'teacher'] },
        },
        {
          path: 'admin/textbooks',
          name: 'AdminTextbooks',
          component: () => import('@/views/admin/knowledge/TextbookList.vue'),
          meta: { roles: ['admin'] },
        },
        {
          path: 'admin/explanations',
          name: 'AdminExplanations',
          component: () => import('@/views/admin/explanations/ExplanationList.vue'),
          meta: { roles: ['admin'] },
        },
        {
          path: 'admin/explanations/:id/edit',
          name: 'AdminExplanationEdit',
          component: () => import('@/views/admin/explanations/ExplanationEdit.vue'),
          meta: { roles: ['admin'] },
        },
        {
          path: 'admin/math-thinking-cards',
          name: 'AdminMathThinkingCards',
          component: () => import('@/views/admin/MathThinkingCardStudio.vue'),
          meta: { roles: ['admin', 'superadmin'] },
        },
        // 提示词管理
        {
          path: 'admin/prompts',
          name: 'PromptManage',
          component: () => import('@/views/admin/PromptManage.vue'),
          meta: { roles: ['admin'] },
        },
        // 知识蒸馏
        {
          path: 'admin/distill/tasks',
          name: 'DistillTasks',
          component: () => import('@/views/admin/distill/TaskList.vue'),
          meta: { roles: ['admin'] },
        },
        {
          path: 'admin/distill/new',
          name: 'DistillNew',
          component: () => import('@/views/admin/distill/TaskNew.vue'),
          meta: { roles: ['admin'] },
        },
        {
          path: 'admin/distill/tasks/:taskId/review',
          name: 'DistillReview',
          component: () => import('@/views/admin/distill/TaskReview.vue'),
          meta: { roles: ['admin'] },
        },
        // Teacher routes (placeholders for later phases)
        {
          path: 'teacher/questions',
          name: 'TeacherQuestions',
          component: () => import('@/views/teacher/questions/QuestionList.vue'),
          meta: { roles: ['teacher', 'admin'] },
        },
        // 教师端：班级识字进度与故事审核
        {
          path: 'teacher/literacy',
          name: 'TeacherLiteracyProgress',
          component: () => import('@/views/teacher/LiteracyProgress.vue'),
          meta: { roles: ['teacher', 'admin', 'superadmin'] },
        },
        {
          path: 'teacher/question-review',
          name: 'TeacherQuestionReview',
          component: () => import('@/views/teacher/questions/QuestionReview.vue'),
          meta: { roles: ['teacher', 'admin'] },
        },
        {
          path: 'teacher/question-generate',
          name: 'TeacherQuestionGenerate',
          component: () => import('@/views/teacher/questions/QuestionGenerate.vue'),
          meta: { roles: ['teacher', 'admin'] },
        },
        {
          path: 'teacher/exams',
          name: 'TeacherExams',
          component: () => import('@/views/teacher/exams/ExamList.vue'),
          meta: { roles: ['teacher', 'admin'] },
        },
        {
          path: 'teacher/assignments',
          name: 'TeacherAssignments',
          component: () => import('@/views/teacher/assignments/AssignmentList.vue'),
          meta: { roles: ['teacher', 'admin'] },
        },
        {
          path: 'teacher/paper-review',
          name: 'TeacherPaperReview',
          component: () => import('@/views/teacher/PaperReview.vue'),
          meta: { roles: ['teacher', 'admin'] },
        },
        {
          path: 'teacher/assignment-report/:id',
          name: 'AssignmentClassReport',
          component: () => import('@/views/teacher/AssignmentClassReport.vue'),
          meta: { roles: ['teacher', 'admin'] },
        },
        {
          path: 'teacher/reports',
          name: 'TeacherReports',
          component: () => import('@/views/teacher/reports/ClassReport.vue'),
          meta: { roles: ['teacher', 'admin'] },
        },
        {
          path: 'teacher/knowledge-graph',
          name: 'TeacherKnowledgeGraph',
          component: () => import('@/views/teacher/ClassKnowledgeGraph.vue'),
          meta: { roles: ['teacher', 'admin'] },
        },
        // Student routes (placeholders for later phases)
        {
          path: 'student/assignments',
          name: 'StudentAssignments',
          component: () => import('@/views/student/StudentAssignments.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        // 拍照批改作业
        {
          path: 'student/homework',
          name: 'StudentHomework',
          component: () => import('@/views/student/HomeworkList.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/paper-upload',
          name: 'StudentPaperUpload',
          component: () => import('@/views/student/PaperUpload.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/homework/upload/:id',
          name: 'HomeworkPhotoUpload',
          component: () => import('@/views/student/HomeworkPhotoUpload.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/homework/confirm/:id',
          name: 'HomeworkOcrConfirm',
          component: () => import('@/views/student/HomeworkOcrConfirm.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/homework/report/:id',
          name: 'HomeworkReport',
          component: () => import('@/views/student/HomeworkReport.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/assignment/:id',
          name: 'DoAssignment',
          component: () => import('@/views/student/DoAssignment.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/result/:id',
          name: 'AssignmentResult',
          component: () => import('@/views/student/AssignmentResult.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/mistakes',
          name: 'StudentMistakes',
          component: () => import('@/views/student/MistakeBook.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/reports',
          name: 'StudentReports',
          component: () => import('@/views/student/reports/MyReport.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/recommendations',
          name: 'StudentRecommendations',
          component: () => import('@/views/student/recommendations/RecommendationList.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/exam-region',
          name: 'StudentExamRegion',
          component: () => import('@/views/student/ExamRegionSettings.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/learning-loops',
          name: 'StudentLearningLoops',
          component: () => import('@/views/student/LearningLoopBoard.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/knowledge-atlas',
          name: 'StudentKnowledgeAtlas',
          component: () => import('@/views/student/KnowledgeAtlasLibrary.vue'),
          meta: { roles: ['student', 'teacher', 'admin', 'superadmin', 'parent'] },
        },
        {
          path: 'student/learning-methods',
          name: 'StudentLearningMethods',
          component: () => import('@/views/student/LearningMethods.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/learning-methods/people/:profileId',
          name: 'StudentInterviewProfile',
          component: () => import('@/views/student/InterviewProfile.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/knowledge-profile',
          name: 'StudentKnowledgeProfile',
          component: () => import('@/views/student/KnowledgeProfile.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        {
          path: 'student/explanations',
          name: 'StudentExplanations',
          component: () => import('@/views/student/explanations/ExplanationList.vue'),
          meta: { roles: ['student', 'admin'] },
        },
        // 阅读闯关
        {
          path: 'student/reading',
          name: 'ReadingHome',
          component: () => import('@/views/student/reading/ReadingHome.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/reading/picture-book',
          name: 'PictureBook',
          component: () => import('@/views/student/reading/PictureBook.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        {
          path: 'student/reading/book/:id',
          name: 'ReadingBook',
          component: () => import('@/views/student/reading/ReadingBook.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/reading/quiz/:sessionId',
          name: 'ReadingQuiz',
          component: () => import('@/views/student/reading/ReadingQuiz.vue'),
          // 沉浸式任务页：页内自带关闭（含未完成确认），全局顶栏让位，避免双返回
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        // 视频跟读
        {
          path: 'student/videos',
          name: 'VideoHome',
          component: () => import('@/views/student/video/VideoHome.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/videos/course/:id',
          name: 'VideoCourseDetail',
          component: () => import('@/views/student/video/VideoCourseDetail.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/videos/episode/:id',
          name: 'VideoShadowing',
          component: () => import('@/views/student/video/VideoShadowing.vue'),
          // 沉浸式页：页面自管顶栏（返回+选集），全局顶栏让位，避免双返回
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        // 知识乐园（学→练→闯）
        {
          path: 'student/park',
          name: 'ParkHome',
          component: () => import('@/views/student/park/ParkHome.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/park/:code',
          name: 'ParkDomain',
          component: () => import('@/views/student/park/ParkDomain.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/park/unit/:id',
          name: 'ParkUnit',
          component: () => import('@/views/student/park/ParkUnit.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/park/unit/:id/quiz',
          name: 'ParkUnitQuiz',
          component: () => import('@/views/student/park/ParkUnitQuiz.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/park/level/:id',
          name: 'ParkLevel',
          component: () => import('@/views/student/park/ParkLevel.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 识字乐园
        {
          path: 'student/characters',
          name: 'CharacterLearning',
          component: () => import('@/views/student/CharacterLearning.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/pinyin',
          name: 'PinyinClassroom',
          component: () => import('@/views/student/PinyinClassroom.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/pinyin/posters',
          name: 'PinyinPosterLibrary',
          component: () => import('@/views/student/PinyinPosterLibrary.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/character-book',
          name: 'CharacterBook',
          component: () => import('@/views/student/CharacterBook.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 识字模块首页（移动端 Tab 落地页）
        {
          path: 'student/literacy',
          name: 'LiteracyHome',
          component: () => import('@/views/student/LiteracyHome.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 识字闯关（复习考察模式）
        {
          path: 'student/character-challenge',
          name: 'CharacterChallenge',
          component: () => import('@/views/student/CharacterChallenge.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 英语乐园（Phase 3A 随手练与复盘闭环）
        {
          path: 'student/english',
          name: 'EnglishHome',
          component: () => import('@/views/student/EnglishHome.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 背单词旧版“选级别”页：已由词书书架取代，保留路径重定向历史入口
        {
          path: 'student/english/vocab',
          redirect: '/student/english/word-learn',
        },
        // 背单词 · 词书书架（两本词书：PowerUP / 场景词书），沿用旧路径以兼容历史入口
        {
          path: 'student/english/word-learn',
          name: 'WordLearn',
          component: () => import('@/views/student/vocab/VocabShelf.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 背单词 · 书内页（选册 + 词表浏览）
        {
          path: 'student/english/vocab-book',
          name: 'VocabBook',
          component: () => import('@/views/student/vocab/VocabSeries.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 背单词 · 单词详情页（学/读/选/拼/写 五步学习流）
        {
          path: 'student/english/word-study',
          name: 'WordStudy',
          component: () => import('@/views/student/vocab/WordStudy.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 随手练二级页（薄弱推荐+选点练习+最近练习，从乐园首页拆出）
        {
          path: 'student/english/practice-home',
          name: 'EnglishPractice',
          component: () => import('@/views/student/EnglishPractice.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/english/power-up',
          name: 'PowerUpPractice',
          component: () => import('@/views/student/PowerUpPractice.vue'),
          meta: { roles: ['student', 'superadmin'] },
        },
        {
          path: 'student/english/practice-select',
          name: 'PracticeSelect',
          component: () => import('@/views/student/PracticeSelect.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/english/practice-stats',
          name: 'PracticeStats',
          component: () => import('@/views/student/PracticeStats.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/english/practice/:sessionId',
          name: 'PracticeSession',
          component: () => import('@/views/student/PracticeSession.vue'),
          // 沉浸式任务页：页内自带关闭（onBeforeRouteLeave 统一未完成确认）
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        {
          path: 'student/english/practice/:sessionId/review',
          name: 'PracticeReview',
          component: () => import('@/views/student/PracticeReview.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/english/wordcards',
          name: 'WordCardPacks',
          component: () => import('@/views/student/WordCardPacks.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/english/wordcards/study',
          name: 'WordCardStudy',
          component: () => import('@/views/student/WordCardStudy.vue'),
          // 沉浸式任务页：页内自带关闭
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        // 英语听写
        {
          path: 'student/english/dictation',
          name: 'DictationHome',
          component: () => import('@/views/student/DictationHome.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/english/dictation/video',
          name: 'VideoDictation',
          component: () => import('@/views/student/VideoDictation.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        {
          path: 'student/english/dictation/practice',
          name: 'DictationPractice',
          component: () => import('@/views/student/DictationPractice.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/english/dictation/result',
          name: 'DictationResult',
          component: () => import('@/views/student/DictationResult.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 英语听力练习
        {
          path: 'student/english/listening',
          name: 'ListeningHome',
          component: () => import('@/views/student/ListeningHome.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/english/listening/practice',
          name: 'ListeningPractice',
          component: () => import('@/views/student/ListeningPractice.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/english/listening/result',
          name: 'ListeningResult',
          component: () => import('@/views/student/ListeningResult.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 课文角色扮演（Phase 3D）
        {
          path: 'student/english/roleplay',
          name: 'RoleplayTexts',
          component: () => import('@/views/student/RoleplayTexts.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/english/roleplay/play',
          name: 'RoleplayPlay',
          component: () => import('@/views/student/RoleplayPlay.vue'),
          // 沉浸式任务页：页内自带关闭
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        {
          path: 'student/english/roleplay/review/:sessionId',
          name: 'RoleplayReview',
          component: () => import('@/views/student/RoleplayReview.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 小学英语语法
        {
          path: 'student/grammar',
          name: 'GrammarHome',
          component: () => import('@/views/student/grammar/GrammarHome.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/grammar/intro',
          name: 'GrammarIntroList',
          component: () => import('@/views/student/grammar/GrammarIntro.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/grammar/intro/:code',
          name: 'GrammarIntroDetail',
          component: () => import('@/views/student/grammar/GrammarIntro.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/grammar/challenge',
          name: 'GrammarChallenge',
          component: () => import('@/views/student/grammar/GrammarChallenge.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/grammar/samples',
          name: 'GrammarSamplePreview',
          component: () => import('@/views/student/grammar/SamplePreview.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 情景对话（与语法同构：学习 + 考察）
        {
          path: 'student/dialogue',
          name: 'DialogueHome',
          component: () => import('@/views/student/dialogue/DialogueHome.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/dialogue/intro',
          name: 'DialogueIntroList',
          component: () => import('@/views/student/dialogue/DialogueIntro.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/dialogue/intro/:code',
          name: 'DialogueIntroDetail',
          component: () => import('@/views/student/dialogue/DialogueIntro.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/dialogue/challenge',
          name: 'DialogueChallenge',
          component: () => import('@/views/student/dialogue/DialogueChallenge.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 数学乐园
        {
          path: 'student/math',
          name: 'MathHome',
          component: () => import('@/views/student/MathHome.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/math/calc-daily',
          name: 'MathCalcDaily',
          component: () => import('@/views/student/MathCalcDaily.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/math/practice-home',
          name: 'MathPracticeHome',
          component: () => import('@/views/student/MathPracticeHome.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/math/practice/:sessionId',
          name: 'MathPracticeSession',
          component: () => import('@/views/student/MathPracticeSession.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/math/challenge',
          name: 'MathChallenge',
          component: () => import('@/views/student/MathChallenge.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/math/thinking',
          name: 'MathThinkingHome',
          component: () => import('@/views/student/MathThinkingHome.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        {
          path: 'student/math/thinking/map',
          name: 'MathThinkingMap',
          component: () => import('@/views/student/MathThinkingMap.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        {
          path: 'student/math/thinking/report',
          name: 'MathThinkingReport',
          component: () => import('@/views/student/MathThinkingReport.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        {
          path: 'student/math/thinking/knowledge-card',
          name: 'MathThinkingKnowledgeCard',
          redirect: '/student/math/thinking/knowledge-course/compare',
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        {
          path: 'student/math/thinking/knowledge-card/queue',
          name: 'MathThinkingQueueCard',
          redirect: '/student/math/thinking/knowledge-course/queue',
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        {
          path: 'student/math/thinking/knowledge-course/queue',
          name: 'MathThinkingStudyCourse',
          component: () => import('@/views/student/MathThinkingStudyCourse.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        {
          path: 'student/math/thinking/study-course/:courseId',
          name: 'MathThinkingPublishedStudyCourse',
          component: () => import('@/views/student/MathThinkingStudyCourse.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        {
          path: 'student/math/thinking/knowledge-course/:courseId',
          name: 'MathThinkingCardCourse',
          component: () => import('@/views/student/MathThinkingCardCourse.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        {
          path: 'student/math/thinking/lesson/:lessonId',
          name: 'MathThinkingLesson',
          component: () => import('@/views/student/MathThinkingLesson.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'], immersive: true },
        },
        // 字库管理
        {
          path: 'admin/characters',
          name: 'CharacterManagement',
          component: () => import('@/views/admin/CharacterManagement.vue'),
          meta: { roles: ['admin', 'superadmin'] },
        },
        // AI故事生成
        {
          path: 'student/story-generator',
          name: 'StoryGenerator',
          component: () => import('@/views/student/StoryGenerator.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/stories',
          name: 'StoryList',
          component: () => import('@/views/student/StoryList.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        // 故事阅读器与读后小测
        {
          path: 'student/story/:id',
          name: 'StoryReader',
          component: () => import('@/views/student/StoryReader.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'student/story/:id/quiz',
          name: 'StoryQuiz',
          component: () => import('@/views/student/StoryQuiz.vue'),
          meta: { roles: ['student', 'admin', 'superadmin'] },
        },
        {
          path: 'explanations/:id',
          name: 'ExplanationDetail',
          component: () => import('@/views/student/explanations/ExplanationDetail.vue'),
          meta: { roles: ['student', 'teacher', 'admin'] },
        },
        {
          path: 'explanations/kp/:id',
          name: 'ExplanationByKp',
          component: () => import('@/views/student/explanations/ExplanationDetail.vue'),
          meta: { roles: ['student', 'teacher', 'admin'] },
        },
        // Parent routes (placeholders for later phases)
        {
          path: 'parent/bind',
          name: 'ParentBind',
          component: () => import('@/views/parent/BindStudent.vue'),
          meta: { roles: ['parent', 'admin'] },
        },
        {
          path: 'parent/reports',
          name: 'ParentReports',
          component: () => import('@/views/parent/reports/ChildReport.vue'),
          meta: { roles: ['parent', 'admin'] },
        },
        {
          path: 'parent/report/:studentId',
          name: 'ParentChildReport',
          component: () => import('@/views/parent/ChildReport.vue'),
          meta: { roles: ['parent', 'admin'] },
        },
        // 知识点导入 - 教材知识点批量导入工具
        {
          path: 'admin/knowledge-import',
          name: 'KnowledgeImport',
          component: () => import('@/views/knowledge/KnowledgeImport.vue'),
          meta: { roles: ['admin'] },
        },
        // 记事本（通用，所有登录角色可用）
        {
          path: 'notes',
          name: 'NoteList',
          component: () => import('@/views/notes/NoteList.vue'),
        },
        {
          path: 'notes/:id',
          name: 'NoteEdit',
          component: () => import('@/views/notes/NoteEdit.vue'),
        },
        // 兜底路由：任何未登记的地址（如 /explanations 少了 id）都落到 404 页，不再白屏
        {
          path: ':pathMatch(.*)*',
          name: 'NotFound',
          component: () => import('@/views/NotFound.vue'),
        },
      ],
    },
  ],
})

// 应用内访问栈：为全局返回提供「真实来源优先」（P0-3）
initNavStack(router)

// Navigation guard
router.beforeEach((to, _from, next) => {
  const authStore = useAuthStore()
  
  if (to.meta.requiresAuth === false) {
    next()
    return
  }
  
  if (!authStore.isAuthenticated) {
    next('/login')
    return
  }
  
  // Check role-based access (superadmin bypasses all role checks)
  const requiredRoles = to.meta.roles as string[] | undefined
  if (requiredRoles && !authStore.isSuperadmin && !requiredRoles.includes(authStore.user?.role || '')) {
    next('/portal')
    return
  }
  
  next()
})

export default router
