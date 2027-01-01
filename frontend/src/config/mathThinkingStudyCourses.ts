import type { MathThinkingStudyCourse } from '@/types/mathThinkingStudy'
import { firstGradeStudyCourseBatch } from './mathThinkingStudyBatch'
import { firstGradeExpansionBatch } from './mathThinkingStudyExpansion'
import { firstGradeExpansionBatch2 } from './mathThinkingStudyExpansion2'

export const queueStudyCourse: MathThinkingStudyCourse = {
  format: 'study-v1',
  id: 'queue',
  title: '排队问题',
  subtitle: '分清“第几个”和“有几个”',
  grade: '一年级',
  estimatedMinutes: 18,
  goals: ['看懂位置和人数的区别', '掌握“前、自己、后”的结构', '会处理两头数时的重复'],
  explanation: [
    {
      title: '先读懂两个不同的问题',
      lead: '“第几个”说位置，“有几个”说数量。',
      paragraphs: [
        '小明从前面数排第 4，意思是从队首开始数，小明的位置是第四个。这里的“4”包含小明自己。',
        '小明前面有 4 人，意思是小明前方站着四个人，并没有把小明算进去。因此小明从前面数应该是第 5。',
      ],
      key: '第几个包含本人；前面有几个不包含本人。',
    },
    {
      title: '把队伍分成三部分',
      lead: '只要题目问总人数，就先找到主角。',
      paragraphs: [
        '以题目中的主角为中心，整支队伍可以稳定地分成三部分：主角前面的人、主角自己、主角后面的人。',
        '所以，知道前面和后面各有几人时，总人数就是“前面人数＋1＋后面人数”。中间的 1 就是主角自己。',
      ],
      key: '总人数＝前面人数＋1＋后面人数。',
    },
    {
      title: '从两头数，要去掉一次重复',
      lead: '从前第几和从后第几，都已经数到了本人。',
      paragraphs: [
        '如果安安从前数第 7，从后数第 4，那么“7”里有一次安安，“4”里也有一次安安。直接相加会把安安算两遍。',
        '相加后减去重复的 1 人，才是队伍总人数：7＋4－1＝10。',
      ],
      key: '总人数＝从前第几＋从后第几－1。',
    },
  ],
  distinctions: [
    { term: '从前第 4', meaning: '位置数，包含自己', example: '前面实际有 3 人' },
    { term: '前面有 4 人', meaning: '人数，不包含自己', example: '从前实际排第 5' },
    { term: '从两头数', meaning: '两次都包含自己', example: '相加以后要减 1' },
  ],
  method: [
    { title: '圈主角', detail: '先确认题目围绕谁来数。' },
    { title: '认条件', detail: '判断给的是“第几个”还是“有几人”。' },
    { title: '选结构', detail: '前＋1＋后，或前序＋后序－1。' },
    { title: '回题检查', detail: '算出的总人数必须比任意一个位置数大或相等。' },
  ],
  example: {
    stem: '同学们排队做操，安安从前面数排第 7，从后面数排第 4。',
    question: '这支队伍一共有多少人？',
    steps: [
      { title: '辨认条件', detail: '“从前第 7”和“从后第 4”都是位置数，两边都包含安安。' },
      { title: '发现重复', detail: '7 人加 4 人时，安安在两个数量里各出现了一次。' },
      { title: '列式计算', detail: '7＋4－1＝10（人）。减去的 1 是重复计算的安安。' },
      { title: '回到题目', detail: '答：这支队伍一共有 10 人。' },
    ],
    answer: '7＋4－1＝10（人）',
    check: '10 不小于 7，也不小于 4；从第 7 位往后还剩 3 人，安安从后数正好第 4。',
  },
  levels: [
    { id: 'follow', label: '跟例题做', note: '照着刚才的结构完成' },
    { id: 'basic', label: '基础练习', note: '区分位置数和人数' },
    { id: 'variant', label: '变式练习', note: '条件换一种说法' },
    { id: 'challenge', label: '综合挑战', note: '自己决定使用哪种方法' },
  ],
  questions: [
    {
      id: 'queue-follow-1', level: 'follow', type: 'choice',
      stem: '乐乐从前数第 5，从后数第 3。', prompt: '队伍一共有多少人？',
      options: [
        { id: '7', label: '7 人' },
        { id: '8', label: '8 人', mistakeType: 'double-self' },
        { id: '6', label: '6 人', mistakeType: 'calculation' },
      ],
      answer: '7', hint: '两个“第几”都数到了乐乐，直接相加后要怎样处理？',
      solution: ['5 和 3 都是位置数。', '乐乐被数了两次，要减去重复的 1 人。', '5＋3－1＝7（人）。'],
      conclusion: '答：队伍一共有 7 人。', defaultMistakeType: 'method-choice',
    },
    {
      id: 'queue-follow-2', level: 'follow', type: 'number',
      stem: '小雨从前数第 6，从后数第 5。', prompt: '队伍一共有多少人？请填写人数。',
      answer: '10', hint: '仿照例题列式：6＋5－□。',
      solution: ['两边的位置数都包含小雨。', '6＋5－1＝10（人）。'],
      conclusion: '答：队伍一共有 10 人。', defaultMistakeType: 'double-self',
    },
    {
      id: 'queue-basic-1', level: 'basic', type: 'choice',
      stem: '小北前面有 4 人。', prompt: '小北从前面数排第几？',
      options: [
        { id: '4', label: '第 4', mistakeType: 'omit-self' },
        { id: '5', label: '第 5' },
        { id: '6', label: '第 6', mistakeType: 'calculation' },
      ],
      answer: '5', hint: '前面的 4 人不包含小北自己。',
      solution: ['前面人数是 4。', '再算上小北自己：4＋1＝5。'],
      conclusion: '答：小北从前面数排第 5。', defaultMistakeType: 'position-count',
    },
    {
      id: 'queue-basic-2', level: 'basic', type: 'number',
      stem: '文文前面有 3 人，后面有 5 人。', prompt: '队伍一共有多少人？',
      answer: '9', hint: '把队伍分成“前面、文文自己、后面”三部分。',
      solution: ['前面有 3 人，后面有 5 人。', '加上文文自己：3＋1＋5＝9（人）。'],
      conclusion: '答：队伍一共有 9 人。', defaultMistakeType: 'omit-self',
    },
    {
      id: 'queue-variant-1', level: 'variant', type: 'choice',
      stem: '一队共有 12 人，小禾从前数第 4。', prompt: '小禾后面有多少人？',
      options: [
        { id: '8', label: '8 人' },
        { id: '9', label: '9 人', mistakeType: 'position-count' },
        { id: '7', label: '7 人', mistakeType: 'calculation' },
      ],
      answer: '8', hint: '从前第 4 已经包含小禾，前面和小禾一共占了 4 个位置。',
      solution: ['总人数是 12。', '小禾以及她前面的人一共占 4 个位置。', '12－4＝8（人）。'],
      conclusion: '答：小禾后面有 8 人。', defaultMistakeType: 'condition-reading',
    },
    {
      id: 'queue-variant-2', level: 'variant', type: 'number',
      stem: '小可从后数第 6，她后面实际有几人？', prompt: '请填写人数。',
      answer: '5', hint: '“从后第 6”包含小可自己。',
      solution: ['位置数 6 包含小可。', '去掉小可自己：6－1＝5（人）。'],
      conclusion: '答：小可后面实际有 5 人。', defaultMistakeType: 'position-count',
    },
    {
      id: 'queue-challenge-1', level: 'challenge', type: 'choice',
      stem: '小冬前面有 6 人，从后数排第 4。', prompt: '队伍一共有多少人？',
      options: [
        { id: '9', label: '9 人', mistakeType: 'double-self' },
        { id: '10', label: '10 人' },
        { id: '11', label: '11 人', mistakeType: 'condition-reading' },
      ],
      answer: '10', hint: '前面有 6 人不包含小冬；从后第 4 包含小冬。',
      solution: ['小冬前面有 6 人。', '从后第 4 表示小冬和她后面的人共 4 人。', '6＋4＝10（人）。'],
      conclusion: '答：队伍一共有 10 人。', defaultMistakeType: 'mixed-condition',
    },
    {
      id: 'queue-challenge-2', level: 'challenge', type: 'number',
      stem: '一队共有 15 人，明明前面有 7 人。', prompt: '明明从后面数排第几？',
      answer: '8', hint: '明明和他后面的人共有：总人数－前面人数。',
      solution: ['明明前面的 7 人不属于“从明明到队尾”这一部分。', '15－7＝8。', '这个 8 包含明明自己，正是从后面数的位置。'],
      conclusion: '答：明明从后面数排第 8。', defaultMistakeType: 'condition-reading',
    },
  ],
  mistakeLabels: {
    'double-self': '重复计算自己',
    'omit-self': '漏算自己',
    'position-count': '混淆第几个和有几人',
    'condition-reading': '条件关系没有读清',
    'mixed-condition': '混合条件不会转换',
    calculation: '计算失误',
    'method-choice': '方法选择不当',
  },
}

export const mathThinkingStudyCourses = [
  queueStudyCourse,
  ...firstGradeStudyCourseBatch,
  ...firstGradeExpansionBatch,
  ...firstGradeExpansionBatch2,
]
