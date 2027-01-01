import type { MathThinkingStudyCourse, ThinkingPracticeLevel } from '@/types/mathThinkingStudy'

const levels: ThinkingPracticeLevel[] = [
  { id: 'follow', label: '跟例题做', note: '照着刚才的方法完成' },
  { id: 'basic', label: '基础练习', note: '把核心方法练熟' },
  { id: 'variant', label: '变式练习', note: '条件换一种说法' },
  { id: 'challenge', label: '综合挑战', note: '自己判断使用什么方法' },
]

const base = (course: Omit<MathThinkingStudyCourse, 'format' | 'grade' | 'estimatedMinutes' | 'levels'>): MathThinkingStudyCourse => ({
  format: 'study-v1', grade: '一年级', estimatedMinutes: 18, levels: structuredClone(levels), ...course,
})

export const patternStudyCourse = base({
  id: 'pattern', title: '找规律', subtitle: '先看重复，再看每次怎样变化',
  goals: ['能找到一组图形或数的重复单位', '能说清数量每次增加或减少多少', '会用发现的规律补出后续内容'],
  explanation: [
    { title: '重复规律：找最小的一组', lead: '一遍又一遍出现的最短小组，叫作重复单位。', paragraphs: ['观察“红、黄、红、黄……”时，不要把已经看到的全部内容当成一组。最小重复单位是“红、黄”。', '找到重复单位以后，从头按组圈一圈，看看每一组是否完全相同。'], key: '重复规律先找“最小重复单位”。' },
    { title: '变化规律：比较相邻两项', lead: '没有重复时，就看相邻两项相差多少。', paragraphs: ['“2、4、6、8”没有重复，但相邻两个数都增加 2，所以后面是 10。', '图形也会按数量、方向、大小变化。每次只比较一个特征，更容易发现规律。'], key: '变化规律要说清“每次怎样变”。' },
  ],
  distinctions: [
    { term: '重复单位', meaning: '会反复出现的最短一组', example: '△○△○中的△○' },
    { term: '相邻变化', meaning: '后一项与前一项的关系', example: '3、5、7每次加2' },
    { term: '位置规律', meaning: '按第几个判断内容', example: '奇数位是○，偶数位是□' },
  ],
  method: [
    { title: '看整体', detail: '先判断是重复，还是不断变化。' },
    { title: '圈一组', detail: '重复规律圈出最小的一组。' },
    { title: '比相邻', detail: '变化规律比较前后两项。' },
    { title: '往后验', detail: '用规律检查至少两个位置。' },
  ],
  example: {
    stem: '彩旗按“红、黄、蓝、红、黄、蓝……”排列。', question: '第 8 面彩旗是什么颜色？',
    steps: [
      { title: '圈出重复单位', detail: '“红、黄、蓝”重复出现，最小重复单位有 3 面彩旗。' },
      { title: '按组数位置', detail: '第 1～3 面是一组，第 4～6 面是第二组，第 7～9 面是第三组。' },
      { title: '找到组内位置', detail: '第 8 面是第三组里的第 2 面。' },
      { title: '写出答案', detail: '每一组第 2 面都是黄色，所以第 8 面是黄色。' },
    ], answer: '黄色', check: '写出第 7～9 面“红、黄、蓝”，第 8 面确实是黄色。',
  },
  questions: [
    { id: 'pattern-follow-1', level: 'follow', type: 'choice', stem: '○、△、○、△、○、△……', prompt: '第 9 个图形是什么？', options: [{ id: 'circle', label: '○' }, { id: 'triangle', label: '△', mistakeType: 'position-shift' }], answer: 'circle', hint: '两个图形为一组，第9个是新一组的第几个？', solution: ['重复单位是“○、△”。', '第9个是第5组的第1个。'], conclusion: '答：第9个图形是○。', defaultMistakeType: 'repeat-unit' },
    { id: 'pattern-follow-2', level: 'follow', type: 'choice', stem: '红、黄、蓝不断重复排列。', prompt: '第 11 个是什么颜色？', options: [{ id: 'red', label: '红色', mistakeType: 'position-shift' }, { id: 'yellow', label: '黄色' }, { id: 'blue', label: '蓝色', mistakeType: 'repeat-unit' }], answer: 'yellow', hint: '第10～12个正好是新的一组。', solution: ['每3个一组。', '第10个红，第11个黄，第12个蓝。'], conclusion: '答：第11个是黄色。', defaultMistakeType: 'position-shift' },
    { id: 'pattern-basic-1', level: 'basic', type: 'number', stem: '2、4、6、8、□', prompt: '方框里填几？', answer: '10', hint: '比较相邻两个数，每次增加几？', solution: ['4－2＝2，6－4＝2。', '每次加2，8＋2＝10。'], conclusion: '答：方框里填10。', defaultMistakeType: 'change-step' },
    { id: 'pattern-basic-2', level: 'basic', type: 'number', stem: '15、12、9、6、□', prompt: '方框里填几？', answer: '3', hint: '这列数越来越小，每次少几？', solution: ['12比15少3，9比12少3。', '6－3＝3。'], conclusion: '答：方框里填3。', defaultMistakeType: 'change-direction' },
    { id: 'pattern-variant-1', level: 'variant', type: 'choice', stem: '1、2、4、5、7、8、□', prompt: '接下来应填几？', options: [{ id: '9', label: '9', mistakeType: 'single-step' }, { id: '10', label: '10' }, { id: '11', label: '11', mistakeType: 'calculation' }], answer: '10', hint: '把相邻变化写成“＋1、＋2、＋1、＋2……”。', solution: ['变化规律是加1、加2交替。', '8后面轮到加2，得到10。'], conclusion: '答：接下来填10。', defaultMistakeType: 'alternating-rule' },
    { id: 'pattern-variant-2', level: 'variant', type: 'number', stem: '1、3、6、10、□', prompt: '下一个数是多少？', answer: '15', hint: '相邻两项依次加了2、3、4，接下来加几？', solution: ['增加的数依次是2、3、4。', '接下来加5：10＋5＝15。'], conclusion: '答：下一个数是15。', defaultMistakeType: 'growing-step' },
    { id: 'pattern-challenge-1', level: 'challenge', type: 'choice', stem: '△、○、○、△、○、○……', prompt: '第 14 个图形是什么？', options: [{ id: 'triangle', label: '△', mistakeType: 'position-shift' }, { id: 'circle', label: '○' }], answer: 'circle', hint: '每3个一组，第13～15个是怎样的一组？', solution: ['重复单位是“△、○、○”。', '第13～15个是一整组，第14个是组内第2个。'], conclusion: '答：第14个图形是○。', defaultMistakeType: 'repeat-unit' },
    { id: 'pattern-challenge-2', level: 'challenge', type: 'number', stem: '20、18、15、11、□', prompt: '下一个数是多少？', answer: '6', hint: '依次少了2、3、4，接下来少几？', solution: ['相邻变化是减2、减3、减4。', '接下来减5：11－5＝6。'], conclusion: '答：下一个数是6。', defaultMistakeType: 'growing-step' },
  ],
  mistakeLabels: { 'repeat-unit': '重复单位找错', 'position-shift': '组内位置数错', 'change-step': '相邻变化判断错', 'change-direction': '增减方向看反', 'single-step': '只看了一次变化', 'alternating-rule': '没有发现交替规律', 'growing-step': '没有发现变化量也在变', calculation: '计算失误' },
})

export const sumDifferenceStudyCourse = base({
  id: 'sum-difference', title: '和差问题', subtitle: '先去掉多出的，再让两份一样多',
  goals: ['理解“总数”和“相差数”的含义', '会用去多补少找到较小数', '能由较小数求出较大数并检查'],
  explanation: [
    { title: '和与差说的是什么', lead: '“一共”是和，“多几”是差。', paragraphs: ['两盒积木一共14块，说的是两盒合起来的总数。红盒比蓝盒多4块，说的是两盒之间多出的部分。', '和差问题不是直接把14和4相加或相减就结束，而是要先让两份变得一样多。'], key: '先认清：和是总数，差是多出的部分。' },
    { title: '去掉多出的，再平均分', lead: '从总数里拿掉差，两份就一样多。', paragraphs: ['总数14，差4。先从总数里去掉多出的4，剩下10。', '这10是两个同样多的小份，平均分成两份，每份5；较大数就是5＋4＝9。'], key: '较小数＝（和－差）平均分成2份；较大数＝较小数＋差。' },
  ],
  distinctions: [
    { term: '和', meaning: '两个数量合起来', example: '一共14个' },
    { term: '差', meaning: '较大数多出的部分', example: '红球比蓝球多4个' },
    { term: '同样多的部分', meaning: '去掉差后分成的两份', example: '（14－4）分成两份' },
  ],
  method: [
    { title: '找和', detail: '圈出“一共”是多少。' }, { title: '找差', detail: '圈出谁比谁多几。' },
    { title: '去差平分', detail: '总数减差，再平均分成两份。' }, { title: '求大检查', detail: '小数加差，并检查和与差。' },
  ],
  example: {
    stem: '红盒和蓝盒一共有14块积木，红盒比蓝盒多4块。', question: '两盒各有多少块积木？',
    steps: [{ title: '找总数和相差数', detail: '总数是14块，相差数是4块，红盒是较大的一份。' }, { title: '去掉多出的部分', detail: '14－4＝10（块），这时两盒可以看作同样多。' }, { title: '分成相同两份', detail: '10可以分成5和5，所以蓝盒有5块。' }, { title: '还原较大的一份', detail: '红盒有5＋4＝9（块）。' }],
    answer: '蓝盒5块，红盒9块', check: '5＋9＝14，9－5＝4，两个条件都符合。',
  },
  questions: [
    { id: 'sum-follow-1', level: 'follow', type: 'number', stem: '两篮苹果共12个，大篮比小篮多2个。', prompt: '小篮有多少个？', answer: '5', hint: '先算12－2，剩下的分成相同两份。', solution: ['12－2＝10。', '10分成5和5，小篮有5个。'], conclusion: '答：小篮有5个。', defaultMistakeType: 'forget-halving' },
    { id: 'sum-follow-2', level: 'follow', type: 'number', stem: '两人共有16张卡片，小林比小雨多4张。', prompt: '小林有多少张？', answer: '10', hint: '先求较少的小雨，再加4。', solution: ['16－4＝12，12分成6和6。', '小林有6＋4＝10张。'], conclusion: '答：小林有10张。', defaultMistakeType: 'larger-smaller' },
    { id: 'sum-basic-1', level: 'basic', type: 'choice', stem: '甲、乙共有18颗糖，甲比乙多6颗。', prompt: '乙有多少颗？', options: [{ id: '6', label: '6颗' }, { id: '12', label: '12颗', mistakeType: 'subtract-only' }, { id: '9', label: '9颗', mistakeType: 'ignore-difference' }], answer: '6', hint: '18－6后为什么还要分成两份？', solution: ['18－6＝12。', '12分成6和6，乙有6颗。'], conclusion: '答：乙有6颗。', defaultMistakeType: 'forget-halving' },
    { id: 'sum-basic-2', level: 'basic', type: 'number', stem: '两个数的和是20，大数比小数多8。', prompt: '大数是多少？', answer: '14', hint: '先求小数：（20－8）分成两份。', solution: ['20－8＝12，小数是6。', '大数是6＋8＝14。'], conclusion: '答：大数是14。', defaultMistakeType: 'larger-smaller' },
    { id: 'sum-variant-1', level: 'variant', type: 'number', stem: '男生和女生共18人，男生比女生多4人。', prompt: '女生有多少人？', answer: '7', hint: '去掉多出的4名男生，剩下两组同样多。', solution: ['18－4＝14。', '14分成7和7，女生有7人。'], conclusion: '答：女生有7人。', defaultMistakeType: 'forget-halving' },
    { id: 'sum-variant-2', level: 'variant', type: 'choice', stem: '姐姐和弟弟共22岁，姐姐比弟弟大6岁。', prompt: '姐姐多少岁？', options: [{ id: '8', label: '8岁', mistakeType: 'larger-smaller' }, { id: '14', label: '14岁' }, { id: '16', label: '16岁', mistakeType: 'subtract-only' }], answer: '14', hint: '弟弟是较小数，姐姐还要加上年龄差。', solution: ['22－6＝16，弟弟8岁。', '姐姐8＋6＝14岁。'], conclusion: '答：姐姐14岁。', defaultMistakeType: 'larger-smaller' },
    { id: 'sum-challenge-1', level: 'challenge', type: 'number', stem: '两根绳子共24米，长绳比短绳长10米。', prompt: '短绳长多少米？', answer: '7', hint: '先从24米里去掉长出的10米。', solution: ['24－10＝14。', '14分成7和7，短绳长7米。'], conclusion: '答：短绳长7米。', defaultMistakeType: 'forget-halving' },
    { id: 'sum-challenge-2', level: 'challenge', type: 'number', stem: '两个数的和是30，差是12。', prompt: '大数是多少？', answer: '21', hint: '小数是（30－12）分成两份。', solution: ['30－12＝18，小数是9。', '大数是9＋12＝21。'], conclusion: '答：大数是21。', defaultMistakeType: 'method-choice' },
  ],
  mistakeLabels: { 'forget-halving': '减去差后忘记分成两份', 'larger-smaller': '较大数和较小数弄反', 'subtract-only': '只做了总数减差', 'ignore-difference': '忽略相差条件', 'method-choice': '方法选择不当', calculation: '计算失误' },
})

export const equalizeStudyCourse = base({
  id: 'move-to-equalize', title: '移多补少', subtitle: '从多的一边移走一个，少的一边同时增加一个',
  goals: ['理解移动后总数不变', '知道移动1个会让相差数减少2', '会求从多的一边移几个才能同样多'],
  explanation: [
    { title: '移动不是拿走', lead: '从甲移到乙，总数没有变化。', paragraphs: ['甲有10个，乙有4个。从甲拿1个给乙以后，甲变成9个，乙变成5个。', '一个减少1，一个增加1，所以两边的差一次缩小2，而不是只缩小1。'], key: '移1个，差减少2。' },
    { title: '把相差数分成两份', lead: '多出的一半要移到少的一边。', paragraphs: ['甲比乙多6个，要让两边相同，就把这6个看成两份。', '其中一份3个留在乙原来的数量上，另一份3个从甲移给乙，所以要移3个。'], key: '移动数＝相差数的一半。' },
  ],
  distinctions: [
    { term: '拿走', meaning: '总数会减少', example: '甲少1，乙不变' },
    { term: '移动', meaning: '一边少1，另一边多1', example: '总数保持不变' },
    { term: '相差数', meaning: '多的一边比少的一边多多少', example: '10比4多6' },
  ],
  method: [{ title: '找多找少', detail: '确定从哪一边移向哪一边。' }, { title: '求相差', detail: '用较大数减较小数。' }, { title: '差分两份', detail: '移动数是相差数的一半。' }, { title: '两边检查', detail: '一边减、另一边加，看是否相等。' }],
  example: {
    stem: '红盘有10个草莓，蓝盘有4个草莓。', question: '从红盘移几个到蓝盘，两盘就同样多？',
    steps: [{ title: '确定移动方向', detail: '红盘多、蓝盘少，所以从红盘移到蓝盘。' }, { title: '求出相差数', detail: '10－4＝6（个）。' }, { title: '把差分成两份', detail: '6可以分成3和3，所以应移动3个。' }, { title: '检查结果', detail: '红盘10－3＝7，蓝盘4＋3＝7，两盘同样多。' }],
    answer: '从红盘移3个到蓝盘', check: '10－3＝7，4＋3＝7。',
  },
  questions: [
    { id: 'move-follow-1', level: 'follow', type: 'number', stem: '甲盒有8支笔，乙盒有4支笔。', prompt: '从甲盒移几支到乙盒，两盒同样多？', answer: '2', hint: '两盒相差4支，移动数是差的一半。', solution: ['8－4＝4。', '4分成2和2，所以移2支。'], conclusion: '答：移2支。', defaultMistakeType: 'move-full-difference' },
    { id: 'move-follow-2', level: 'follow', type: 'choice', stem: '小明有12张卡，小红有6张卡。', prompt: '小明给小红几张后两人同样多？', options: [{ id: '3', label: '3张' }, { id: '6', label: '6张', mistakeType: 'move-full-difference' }, { id: '2', label: '2张', mistakeType: 'calculation' }], answer: '3', hint: '相差6张，移1张差会少2张。', solution: ['12－6＝6。', '6的一半是3。'], conclusion: '答：给小红3张。', defaultMistakeType: 'difference-change' },
    { id: 'move-basic-1', level: 'basic', type: 'number', stem: '左边有14个球，右边有8个球。', prompt: '从左边移几个到右边后一样多？', answer: '3', hint: '先求14和8相差多少。', solution: ['14－8＝6。', '6分成3和3，移3个。'], conclusion: '答：移3个。', defaultMistakeType: 'move-full-difference' },
    { id: 'move-basic-2', level: 'basic', type: 'number', stem: '第一组有15人，第二组有9人。', prompt: '第一组调几人到第二组，两组人数相同？', answer: '3', hint: '调动后总人数不变。', solution: ['15－9＝6。', '6的一半是3。', '15－3＝12，9＋3＝12。'], conclusion: '答：调3人。', defaultMistakeType: 'direction' },
    { id: 'move-variant-1', level: 'variant', type: 'choice', stem: '甲给乙2个后，两人就同样多。', prompt: '原来甲比乙多几个？', options: [{ id: '2', label: '2个', mistakeType: 'difference-change' }, { id: '4', label: '4个' }, { id: '6', label: '6个', mistakeType: 'calculation' }], answer: '4', hint: '甲少2、乙多2，原来的差一共缩小多少？', solution: ['甲减少2，乙增加2。', '原来的差是2＋2＝4。'], conclusion: '答：原来甲比乙多4个。', defaultMistakeType: 'difference-change' },
    { id: 'move-variant-2', level: 'variant', type: 'number', stem: '红篮给蓝篮4个苹果后，两篮一样多。', prompt: '原来红篮比蓝篮多几个？', answer: '8', hint: '移动数的2倍就是原来的相差数。', solution: ['红篮少4，蓝篮多4。', '原来相差4＋4＝8个。'], conclusion: '答：原来多8个。', defaultMistakeType: 'reverse-relation' },
    { id: 'move-challenge-1', level: 'challenge', type: 'number', stem: '甲有18本书，乙有10本书。', prompt: '甲给乙几本后，两人都有14本？', answer: '4', hint: '可以从“18变成14”直接判断。', solution: ['甲要从18本变成14本，需要给出4本。', '乙10＋4＝14。'], conclusion: '答：甲给乙4本。', defaultMistakeType: 'target-reading' },
    { id: 'move-challenge-2', level: 'challenge', type: 'number', stem: '东东比西西多10颗棋子。', prompt: '东东给西西几颗后，两人同样多？', answer: '5', hint: '不需要知道两人原来各有多少，只要把差分成两份。', solution: ['两人相差10颗。', '10分成5和5，所以移动5颗。'], conclusion: '答：给5颗。', defaultMistakeType: 'need-total' },
  ],
  mistakeLabels: { 'move-full-difference': '把全部相差数都移动了', 'difference-change': '不理解移1个差会减少2', direction: '移动方向弄反', 'reverse-relation': '不会由移动数反求相差数', 'target-reading': '没有利用目标数量', 'need-total': '误以为必须知道总数', calculation: '计算失误' },
})

export const ageStudyCourse = base({
  id: 'age', title: '年龄问题', subtitle: '每个人每年都长1岁，年龄差不会变',
  goals: ['理解年龄差始终不变', '会求几年后或几年前的年龄', '能利用不变的年龄差解决变式题'],
  explanation: [
    { title: '年龄一起长，差不改变', lead: '过1年，每个人都增加1岁。', paragraphs: ['妈妈32岁，孩子7岁，相差25岁。3年后妈妈35岁，孩子10岁，仍然相差25岁。', '因为两个人同时增加相同的岁数，年龄差不会变化。'], key: '年龄差是年龄问题里的“不变量”。' },
    { title: '几年后加几，几年前减几', lead: '时间对每个人都一样。', paragraphs: ['问3年后，两个人的年龄都要加3；问2年前，两个人的年龄都要减2。', '不能只改变其中一个人的年龄，也不能把年龄差跟着年份一起增加。'], key: '同一个时间变化，要同时作用在每个人身上。' },
  ],
  distinctions: [
    { term: '年龄差', meaning: '两人年龄相差多少', example: '32－7＝25岁' },
    { term: '几年后', meaning: '每个人都加相同的年份', example: '3年后都加3' },
    { term: '几年前', meaning: '每个人都减相同的年份', example: '2年前都减2' },
  ],
  method: [{ title: '找现在', detail: '写出现在各自的年龄。' }, { title: '算年龄差', detail: '用大年龄减小年龄。' }, { title: '同加同减', detail: '几年后同加，几年前同减。' }, { title: '用差检查', detail: '新年龄的差应与原来相同。' }],
  example: {
    stem: '妈妈今年32岁，乐乐今年7岁。', question: '3年后妈妈和乐乐各多少岁？那时相差多少岁？',
    steps: [{ title: '求现在的年龄差', detail: '32－7＝25（岁）。' }, { title: '妈妈增加3岁', detail: '3年后妈妈32＋3＝35（岁）。' }, { title: '乐乐也增加3岁', detail: '3年后乐乐7＋3＝10（岁）。' }, { title: '检查年龄差', detail: '35－10＝25（岁），年龄差没有改变。' }],
    answer: '妈妈35岁，乐乐10岁，相差25岁', check: '两人的年龄都增加3岁，年龄差仍是25岁。',
  },
  questions: [
    { id: 'age-follow-1', level: 'follow', type: 'number', stem: '哥哥今年10岁，妹妹今年6岁。', prompt: '2年后哥哥多少岁？', answer: '12', hint: '几年后就在现在年龄上加几。', solution: ['哥哥现在10岁。', '2年后10＋2＝12岁。'], conclusion: '答：哥哥12岁。', defaultMistakeType: 'time-direction' },
    { id: 'age-follow-2', level: 'follow', type: 'number', stem: '爸爸今年35岁，小明今年8岁。', prompt: '5年后两人相差多少岁？', answer: '27', hint: '年龄差不会随着年份改变。', solution: ['现在相差35－8＝27岁。', '5年后仍相差27岁。'], conclusion: '答：相差27岁。', defaultMistakeType: 'changing-gap' },
    { id: 'age-basic-1', level: 'basic', type: 'number', stem: '姐姐今年9岁。', prompt: '3年前姐姐多少岁？', answer: '6', hint: '“年前”要从现在年龄里减。', solution: ['9－3＝6岁。'], conclusion: '答：姐姐3年前6岁。', defaultMistakeType: 'time-direction' },
    { id: 'age-basic-2', level: 'basic', type: 'choice', stem: '妈妈今年30岁，女儿今年6岁。', prompt: '4年后妈妈比女儿大几岁？', options: [{ id: '20', label: '20岁', mistakeType: 'one-person-change' }, { id: '24', label: '24岁' }, { id: '28', label: '28岁', mistakeType: 'changing-gap' }], answer: '24', hint: '先求现在的年龄差。', solution: ['30－6＝24岁。', '两人都长4岁，年龄差不变。'], conclusion: '答：妈妈大24岁。', defaultMistakeType: 'changing-gap' },
    { id: 'age-variant-1', level: 'variant', type: 'number', stem: '弟弟今年5岁，哥哥比弟弟大4岁。', prompt: '3年后哥哥多少岁？', answer: '12', hint: '先求哥哥现在的年龄。', solution: ['哥哥现在5＋4＝9岁。', '3年后9＋3＝12岁。'], conclusion: '答：哥哥12岁。', defaultMistakeType: 'missing-current-age' },
    { id: 'age-variant-2', level: 'variant', type: 'number', stem: '小红今年7岁，妈妈比她大26岁。', prompt: '妈妈40岁时，小红多少岁？', answer: '14', hint: '不论什么时候，两人都相差26岁。', solution: ['年龄差一直是26岁。', '妈妈40岁时，小红40－26＝14岁。'], conclusion: '答：小红14岁。', defaultMistakeType: 'changing-gap' },
    { id: 'age-challenge-1', level: 'challenge', type: 'number', stem: '2年前爸爸36岁。', prompt: '爸爸今年多少岁？', answer: '38', hint: '从2年前走到今年，年龄要增加2。', solution: ['36＋2＝38岁。'], conclusion: '答：爸爸今年38岁。', defaultMistakeType: 'time-direction' },
    { id: 'age-challenge-2', level: 'challenge', type: 'number', stem: '姐姐今年11岁，妹妹今年7岁。', prompt: '姐姐15岁时，妹妹多少岁？', answer: '11', hint: '姐姐还要过几年到15岁？妹妹也长同样多年。', solution: ['姐姐还要15－11＝4年。', '妹妹也长4岁：7＋4＝11岁。'], conclusion: '答：妹妹11岁。', defaultMistakeType: 'one-person-change' },
  ],
  mistakeLabels: { 'time-direction': '几年前和几年后的方向弄反', 'changing-gap': '误以为年龄差会改变', 'one-person-change': '只改变了一个人的年龄', 'missing-current-age': '没有先求现在的年龄', calculation: '计算失误' },
})

export const enumerationStudyCourse = base({
  id: 'simple-enumeration', title: '简单枚举', subtitle: '按顺序列出来，做到不重复、不遗漏',
  goals: ['理解枚举就是把可能情况逐一列出', '会固定一个条件按顺序搭配', '能检查结果是否重复或遗漏'],
  explanation: [
    { title: '为什么要按顺序列', lead: '想到一个写一个，很容易漏掉。', paragraphs: ['红、黄两件上衣和黑、白两条裤子可以有多种搭配。如果随意想，可能重复写“红配黑”，也可能漏掉“黄配白”。', '固定一件上衣，再把所有裤子依次配完，然后换下一件上衣，这样最稳。'], key: '枚举要有固定顺序。' },
    { title: '不重复，也不遗漏', lead: '每一种情况只记一次，所有分支都走完。', paragraphs: ['可以用列表、树形图或有顺序地写算式来记录。', '列完以后要检查：每个开头是否都搭配了所有可能？同一种结果是否写了两次？'], key: '固定—搭配—换下一个—最后检查。' },
  ],
  distinctions: [
    { term: '重复', meaning: '同一种情况记录了两次', example: '12和12重复' },
    { term: '遗漏', meaning: '有可能情况没有列出', example: '漏掉黄上衣配白裤' },
    { term: '有序枚举', meaning: '固定一个条件逐项搭配', example: '先固定红上衣' },
  ],
  method: [{ title: '定一个', detail: '先固定一个条件不变。' }, { title: '配全部', detail: '与另一类的所有选择逐个搭配。' }, { title: '换下一个', detail: '更换固定项，再完整搭配。' }, { title: '查重漏', detail: '按顺序复查每个分支。' }],
  example: {
    stem: '用数字1、2、3组成两位数，每个数中的数字不能重复。', question: '一共能组成多少个不同的两位数？',
    steps: [{ title: '固定十位是1', detail: '个位可以放2或3，得到12、13。' }, { title: '固定十位是2', detail: '个位可以放1或3，得到21、23。' }, { title: '固定十位是3', detail: '个位可以放1或2，得到31、32。' }, { title: '检查并计数', detail: '共有12、13、21、23、31、32，一共6个，没有重复或遗漏。' }],
    answer: '一共能组成6个不同的两位数', check: '3种十位选择，每次都有2种个位选择，共3组，每组2个。',
  },
  questions: [
    { id: 'enum-follow-1', level: 'follow', type: 'number', stem: '用1、2组成两位数，数字可以重复。', prompt: '一共能组成几个不同的两位数？', answer: '4', hint: '固定十位1，再固定十位2；个位都可选1或2。', solution: ['十位是1：11、12。', '十位是2：21、22。', '一共4个。'], conclusion: '答：一共4个。', defaultMistakeType: 'miss-case' },
    { id: 'enum-follow-2', level: 'follow', type: 'number', stem: '2件上衣、2条裤子，每次选1件上衣和1条裤子。', prompt: '一共有几种搭配？', answer: '4', hint: '固定第一件上衣，分别配两条裤子。', solution: ['第一件上衣有2种配法。', '第二件上衣也有2种配法。', '共有4种。'], conclusion: '答：一共4种搭配。', defaultMistakeType: 'miss-case' },
    { id: 'enum-basic-1', level: 'basic', type: 'number', stem: '从家到公园有3条路，从公园到学校有2条路。', prompt: '经过公园去学校共有几种走法？', answer: '6', hint: '固定第一段的一条路，再搭配第二段的2条路。', solution: ['每一条“家到公园”的路，都能配2条“公园到学校”的路。', '3组，每组2种，共6种。'], conclusion: '答：共有6种走法。', defaultMistakeType: 'add-instead' },
    { id: 'enum-basic-2', level: 'basic', type: 'choice', stem: '用0、1、2组成两位数，数字不能重复，十位不能是0。', prompt: '下面哪一组列得完整？', options: [{ id: 'a', label: '10、12、20、21' }, { id: 'b', label: '01、02、10、12、20、21', mistakeType: 'invalid-case' }, { id: 'c', label: '10、12、20', mistakeType: 'miss-case' }], answer: 'a', hint: '两位数的十位不能是0。', solution: ['十位只能选1或2。', '十位1得到10、12；十位2得到20、21。'], conclusion: '答：10、12、20、21列得完整。', defaultMistakeType: 'invalid-case' },
    { id: 'enum-variant-1', level: 'variant', type: 'number', stem: '小明有3顶帽子、2件外套，每次各选一件。', prompt: '一共有几种不同穿法？', answer: '6', hint: '固定一顶帽子，可以配几件外套？', solution: ['每顶帽子都可配2件外套。', '3组，每组2种，共6种。'], conclusion: '答：一共6种。', defaultMistakeType: 'add-instead' },
    { id: 'enum-variant-2', level: 'variant', type: 'number', stem: '从3个小朋友中选1人当队长，再从剩下的人中选1人当副队长。', prompt: '共有几种选法？', answer: '6', hint: '固定队长后，副队长还有2种选择。', solution: ['队长有3种选择。', '每位队长都可搭配剩下2人中的1人。', '共6种。'], conclusion: '答：共有6种选法。', defaultMistakeType: 'order-ignored' },
    { id: 'enum-challenge-1', level: 'challenge', type: 'number', stem: '用2、4、6组成两位数，数字不能重复。', prompt: '能组成几个比40大的数？', answer: '4', hint: '十位必须是4或6，再按顺序列。', solution: ['十位4：42、46。', '十位6：62、64。', '共有4个。'], conclusion: '答：能组成4个。', defaultMistakeType: 'condition-filter' },
    { id: 'enum-challenge-2', level: 'challenge', type: 'number', stem: '投掷一枚硬币两次，每次可能是正面或反面。', prompt: '一共有几种不同结果？', answer: '4', hint: '固定第一次是正面，再列第二次；然后固定第一次是反面。', solution: ['正正、正反、反正、反反。', '一共4种不同结果。'], conclusion: '答：一共4种。', defaultMistakeType: 'duplicate-case' },
  ],
  mistakeLabels: { 'miss-case': '枚举有遗漏', 'duplicate-case': '同一种情况重复记录', 'invalid-case': '列入了不符合条件的情况', 'add-instead': '把分步搭配错误相加', 'order-ignored': '忽略角色或顺序不同', 'condition-filter': '没有用条件筛选', calculation: '计数失误' },
})

export const firstGradeStudyCourseBatch = [
  patternStudyCourse,
  sumDifferenceStudyCourse,
  equalizeStudyCourse,
  ageStudyCourse,
  enumerationStudyCourse,
]
