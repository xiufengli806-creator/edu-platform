import type { MathThinkingStudyCourse, ThinkingPracticeLevel } from '@/types/mathThinkingStudy'

const levels: ThinkingPracticeLevel[] = [
  { id: 'follow', label: '跟例题做', note: '照着刚才的方法完成' },
  { id: 'basic', label: '基础练习', note: '把核心方法练熟' },
  { id: 'variant', label: '变式练习', note: '条件换一种说法' },
  { id: 'challenge', label: '综合挑战', note: '自己判断使用什么方法' },
]

const course = (content: Omit<MathThinkingStudyCourse, 'format' | 'grade' | 'estimatedMinutes' | 'levels'>): MathThinkingStudyCourse => ({
  format: 'study-v1', grade: '一年级', estimatedMinutes: 18, levels: structuredClone(levels), ...content,
})

export const countShapesStudyCourse = course({
  id: 'count-shapes', title: '数图形', subtitle: '按顺序分类数，做到不重复、不遗漏',
  goals: ['会按大小或方向有序数图形', '能区分基本图形和组合图形', '会用标记法检查结果'],
  explanation: [
    { title: '先定好数的顺序', lead: '想到哪个数哪个，最容易重复或遗漏。', paragraphs: ['数一排图形时，可以从左到右一个个标记。', '图形有大有小时，先数最小的，再数由小图形合成的大图形。'], key: '按一个固定顺序数，数过的做记号。' },
    { title: '别忘了组合图形', lead: '几个小图形可能还会组成大图形。', paragraphs: ['两个相邻的小正方形，除了各自算一个，还可能合成一个大长方形。', '数完基本图形后，用手指沿外边缘走一圈，就容易发现组合图形。'], key: '先小后大：小图形数完，再找组合图形。' },
  ],
  distinctions: [
    { term: '基本图形', meaning: '不需要合并就能看到的图形', example: '单独的1个小正方形' },
    { term: '组合图形', meaning: '由几个小图形共同组成', example: '2个小正方形合成的长方形' },
    { term: '公共边', meaning: '两个图形共用的边', example: '相邻两格中间的边' },
  ],
  method: [{ title: '定顺序', detail: '确定从左到右或从小到大。' }, { title: '数小图', detail: '每数一个就做一个记号。' }, { title: '找组合', detail: '看相邻小图形能否合成更大图形。' }, { title: '换序检查', detail: '换一个方向再数一次。' }],
  example: {
    stem: '两个同样大的小正方形左右相邻，拼成一个长方形。', question: '把单独的小正方形和拼成的大长方形都数上，一共能圈出几个图形？',
    steps: [{ title: '数最小的', detail: '左边和右边各有1个小正方形，共2个。' }, { title: '找组合图形', detail: '两个小正方形合起来，还有1个大长方形。' }, { title: '分类相加', detail: '2个小图形加1个大图形，2＋1＝3。' }, { title: '检查', detail: '按从大到小再数：1个大的、2个小的，结果仍是3。' }],
    answer: '一共能圈出3个图形', check: '小正方形2个，组合长方形1个，没有重复。',
  },
  questions: [
    { id: 'shape-follow-1', level: 'follow', type: 'number', stem: '三个小正方形一字排开。', prompt: '最小的正方形有几个？', answer: '3', hint: '从左到右一个个数。', solution: ['左、中、右各有1个。', '一共有3个小正方形。'], conclusion: '答：3个。', defaultMistakeType: 'count-order' },
    { id: 'shape-follow-2', level: 'follow', type: 'choice', stem: '两个小正方形左右相邻。', prompt: '把2个小正方形和它们拼成的大长方形都算上，共能圈出几个图形？', options: [{ id: '2', label: '2个', mistakeType: 'miss-composite' }, { id: '3', label: '3个' }, { id: '4', label: '4个', mistakeType: 'duplicate' }], answer: '3', hint: '两个小的还能合成几个大的？', solution: ['小正方形有2个。', '合起来还有1个大长方形，共3个。'], conclusion: '答：共能圈出3个图形。', defaultMistakeType: 'miss-composite' },
    { id: 'shape-basic-1', level: 'basic', type: 'number', stem: '一个大正方形用一条竖线分成两个小长方形。', prompt: '把2个小长方形和外面的大正方形都算上，共有几个图形？', answer: '3', hint: '先数两个小长方形，再数外面的大正方形。', solution: ['小长方形有2个。', '外面还有1个大正方形，共3个图形。'], conclusion: '答：共有3个图形。', defaultMistakeType: 'miss-outer' },
    { id: 'shape-basic-2', level: 'basic', type: 'choice', stem: '数复杂图形时，下面哪种做法最稳妥？', prompt: '请选择。', options: [{ id: 'ordered', label: '按大小分类，数过就标记' }, { id: 'random', label: '看到哪个就数哪个', mistakeType: 'count-order' }, { id: 'guess', label: '大概猜一个', mistakeType: 'guessing' }], answer: 'ordered', hint: '怎样做才能不重复、不遗漏？', solution: ['固定顺序能帮助检查。', '数过的做记号，不容易重复。'], conclusion: '答：按大小分类并标记。', defaultMistakeType: 'count-order' },
    { id: 'shape-variant-1', level: 'variant', type: 'number', stem: '三个小正方形一字排开。', prompt: '只数3个小正方形，以及由相邻2格拼成的长方形，共有几个图形？', answer: '5', hint: '小正方形有3个，相邻两格能拼出几个长方形？', solution: ['小正方形有3个。', '两格组合有左两格、右两格，共2个长方形。', '3＋2＝5。'], conclusion: '答：共有5个图形。', defaultMistakeType: 'miss-composite' },
    { id: 'shape-variant-2', level: 'variant', type: 'number', stem: '一个大三角形被一条线分成左右两个小三角形。', prompt: '大小三角形一共有几个？', answer: '3', hint: '两个小的之外，还要数整个大三角形。', solution: ['小三角形有2个。', '外面还有1个大三角形，共3个。'], conclusion: '答：3个。', defaultMistakeType: 'miss-outer' },
    { id: 'shape-challenge-1', level: 'challenge', type: 'number', stem: '三个小正方形一字排开。', prompt: '把3个小正方形、相邻2格拼成的长方形和3格拼成的大长方形都算上，共有几个图形？', answer: '6', hint: '按占1格、2格、3格分类。', solution: ['小正方形有3个。', '相邻2格拼成的长方形有2个。', '3格拼成的大长方形有1个。', '3＋2＋1＝6。'], conclusion: '答：共有6个图形。', defaultMistakeType: 'size-category' },
    { id: 'shape-challenge-2', level: 'challenge', type: 'choice', stem: '小林第一次数得6个，第二次数得7个。', prompt: '他最应该怎样检查？', options: [{ id: 'recount', label: '按大小分类重新标记一次' }, { id: 'seven', label: '直接选更大的7', mistakeType: 'guessing' }, { id: 'six', label: '直接选第一次的6', mistakeType: 'guessing' }], answer: 'recount', hint: '两次结果不同时，需要用可检查的顺序重数。', solution: ['结果不一致说明有遗漏或重复。', '分类并标记才能找到问题。'], conclusion: '答：分类重新标记。', defaultMistakeType: 'checking' },
  ],
  mistakeLabels: { 'count-order': '没有按固定顺序数', 'miss-composite': '遗漏组合图形', 'miss-outer': '遗漏最外层大图形', duplicate: '重复计数', guessing: '没有根据地猜答案', 'size-category': '没有按大小分类', checking: '不会换序检查' },
})

export const fillNumbersStudyCourse = course({
  id: 'fill-numbers', title: '巧填数', subtitle: '先看相等关系，再从已知最多的一边开始',
  goals: ['会用和不变理解等式', '能根据已知数求缺少的数', '会用代回方法检查'],
  explanation: [
    { title: '等号两边要同样多', lead: '等号像一架平衡的天平。', paragraphs: ['3＋4＝5＋□，左边是7，右边也必须是7。', '因此5还差2才到7，方框里应填2。'], key: '先算完整的一边，再把另一边补成同样多。' },
    { title: '从信息最多的地方开始', lead: '不要同时猜几个空格。', paragraphs: ['有多个空格时，先找只缺一个数的算式。', '求出这个数后，它会变成新的已知条件，再继续往下推。'], key: '先找“只差一个”的关系。' },
  ],
  distinctions: [{ term: '结果相等', meaning: '等号两边的结果一样', example: '3＋4＝5＋2' }, { term: '补数', meaning: '距离目标还差多少', example: '5再加2是7' }, { term: '代回', meaning: '把答案放回原式重新计算', example: '5＋2确实等于7' }],
  method: [{ title: '找完整边', detail: '先找没有空格或只缺一个的地方。' }, { title: '算出目标', detail: '得到等号另一边应该是多少。' }, { title: '求出缺数', detail: '用补数或减法找到空格。' }, { title: '代回检查', detail: '重新算两边，看是否相等。' }],
  example: {
    stem: '6＋3＝5＋□', question: '方框里应填几？',
    steps: [{ title: '算完整的一边', detail: '左边6＋3＝9。' }, { title: '确定目标', detail: '等号右边也要等于9。' }, { title: '找到补数', detail: '5加几等于9？5＋4＝9，所以填4。' }, { title: '代回检查', detail: '左边是9，右边5＋4也是9。' }],
    answer: '方框里填4', check: '6＋3＝9，5＋4＝9，两边相等。',
  },
  questions: [
    { id: 'fill-follow-1', level: 'follow', type: 'number', stem: '4＋3＝5＋□', prompt: '方框里填几？', answer: '2', hint: '左边是7，5再加几是7？', solution: ['4＋3＝7。', '5＋2＝7，所以填2。'], conclusion: '答：2。', defaultMistakeType: 'target-sum' },
    { id: 'fill-follow-2', level: 'follow', type: 'choice', stem: '8＋1＝□＋3', prompt: '方框里填几？', options: [{ id: '6', label: '6' }, { id: '9', label: '9', mistakeType: 'copy-result' }, { id: '5', label: '5', mistakeType: 'calculation' }], answer: '6', hint: '右边的空格还要加3。', solution: ['8＋1＝9。', '6＋3＝9，所以填6。'], conclusion: '答：6。', defaultMistakeType: 'copy-result' },
    { id: 'fill-basic-1', level: 'basic', type: 'number', stem: '10－2＝5＋□', prompt: '方框里填几？', answer: '3', hint: '先算10－2。', solution: ['10－2＝8。', '5＋3＝8。'], conclusion: '答：3。', defaultMistakeType: 'operation-sign' },
    { id: 'fill-basic-2', level: 'basic', type: 'number', stem: '□＋4＝10', prompt: '方框里填几？', answer: '6', hint: '4距离10还差几？', solution: ['10－4＝6。', '6＋4＝10。'], conclusion: '答：6。', defaultMistakeType: 'inverse-relation' },
    { id: 'fill-variant-1', level: 'variant', type: 'choice', stem: '7＋□＝6＋5', prompt: '方框里填几？', options: [{ id: '4', label: '4' }, { id: '11', label: '11', mistakeType: 'copy-result' }, { id: '3', label: '3', mistakeType: 'calculation' }], answer: '4', hint: '先算6＋5，再看7距离这个结果差几。', solution: ['6＋5＝11。', '7＋4＝11。'], conclusion: '答：4。', defaultMistakeType: 'target-sum' },
    { id: 'fill-variant-2', level: 'variant', type: 'number', stem: '12－□＝7', prompt: '方框里填几？', answer: '5', hint: '12减去几会剩下7？', solution: ['12比7多5。', '12－5＝7。'], conclusion: '答：5。', defaultMistakeType: 'subtraction-slot' },
    { id: 'fill-challenge-1', level: 'challenge', type: 'number', stem: '3＋□＝8－2', prompt: '方框里填几？', answer: '3', hint: '先算右边的8－2。', solution: ['8－2＝6。', '3＋3＝6。'], conclusion: '答：3。', defaultMistakeType: 'operation-sign' },
    { id: 'fill-challenge-2', level: 'challenge', type: 'number', stem: '2＋□＋3＝9', prompt: '方框里填几？', answer: '4', hint: '已知的2和3先合起来是5。', solution: ['2＋3＝5。', '5距离9还差4。', '2＋4＋3＝9。'], conclusion: '答：4。', defaultMistakeType: 'multi-number' },
  ],
  mistakeLabels: { 'target-sum': '没有先确定目标和', 'copy-result': '把整体结果直接填入空格', 'operation-sign': '看错加减符号', 'inverse-relation': '不会用减法求加法空格', 'subtraction-slot': '减数位置理解错误', 'multi-number': '多个数时没有先合并已知数', calculation: '计算失误' },
})

export const shapePuzzleStudyCourse = course({
  id: 'shape-puzzle', title: '图形拼搭', subtitle: '看边、看角、看位置，在头脑里试着拼一拼',
  goals: ['会根据边和角判断能否拼合', '能识别图形平移和旋转后的样子', '会用排除法选拼搭结果'],
  explanation: [
    { title: '接缝处要一样长', lead: '拼图形时，两条边要对齐，不能重叠。', paragraphs: ['两个同样大的直角三角形，沿着一样长的边可以拼成正方形或长方形。', '如果一条边长、一条边短，硬拼在一起就会留下缺口。'], key: '先找一样长的边，再尝试对齐。' },
    { title: '旋转只改方向，不改形状', lead: '把图形转一转，边的长短和角的数量都不变。', paragraphs: ['一个三角形尖角朝上，旋转后可以尖角朝左，它还是同一个三角形。', '判断时不只看“朝哪边”，要数边、数角，再比较各部分的位置。'], key: '方向可以变，形状和大小不能变。' },
  ],
  distinctions: [{ term: '平移', meaning: '只换位置，方向不变', example: '向右移动一格' }, { term: '旋转', meaning: '围绕一个点转动，方向改变', example: '尖角从朝上变成朝右' }, { term: '重叠', meaning: '两块图形占了同一块地方', example: '拼搭时不允许盖住一部分' }],
  method: [{ title: '认图形', detail: '数清每块图形的边和角。' }, { title: '找接缝', detail: '寻找长度相同、可以对齐的边。' }, { title: '转一转', detail: '需要时在头脑里旋转图形。' }, { title: '查边界', detail: '检查是否有缺口、重叠或多出。' }],
  example: {
    stem: '有两个同样大的直角三角形。', question: '怎样把它们拼成一个正方形？',
    steps: [{ title: '找最长的边', detail: '两个三角形都有一条同样长的斜边。' }, { title: '旋转其中一块', detail: '让两条斜边朝向对方。' }, { title: '对齐接缝', detail: '把两条斜边完全重合，两块不相互覆盖。' }, { title: '检查外边', detail: '外面出现4条一样长的边和4个直角，拼成正方形。' }],
    answer: '将两个三角形的斜边对齐拼合', check: '没有缺口和重叠，外边是正方形。',
  },
  questions: [
    { id: 'puzzle-follow-1', level: 'follow', type: 'choice', stem: '两个同样大的小正方形沿一条边拼起来。', prompt: '最可能拼成什么图形？', options: [{ id: 'rectangle', label: '长方形' }, { id: 'triangle', label: '三角形', mistakeType: 'boundary' }, { id: 'circle', label: '圆', mistakeType: 'boundary' }], answer: 'rectangle', hint: '画出两个并排的方格。', solution: ['两个正方形并排。', '外边有4个直角，形成长方形。'], conclusion: '答：长方形。', defaultMistakeType: 'boundary' },
    { id: 'puzzle-follow-2', level: 'follow', type: 'choice', stem: '把一个三角形转了一个方向。', prompt: '下面哪项不会改变？', options: [{ id: 'shape', label: '边和角的数量' }, { id: 'direction', label: '尖角的朝向', mistakeType: 'rotation' }, { id: 'position', label: '图形的方向', mistakeType: 'rotation' }], answer: 'shape', hint: '旋转不会把三角形变成四边形。', solution: ['旋转只改变方向。', '边数、角数、大小不变。'], conclusion: '答：边和角的数量。', defaultMistakeType: 'rotation' },
    { id: 'puzzle-basic-1', level: 'basic', type: 'number', stem: '一个正方形沿对角线剪开。', prompt: '会得到几个三角形？', answer: '2', hint: '一条对角线把图形分成两部分。', solution: ['对角线把正方形分开。', '两部分都是三角形。'], conclusion: '答：2个。', defaultMistakeType: 'part-count' },
    { id: 'puzzle-basic-2', level: 'basic', type: 'choice', stem: '拼图时，一条长边和一条短边硬对在一起。', prompt: '最可能出现什么问题？', options: [{ id: 'gap', label: '留下缺口' }, { id: 'perfect', label: '刚好完全对齐', mistakeType: 'edge-match' }, { id: 'round', label: '自动变成圆', mistakeType: 'boundary' }], answer: 'gap', hint: '长度不同的边能完全重合吗？', solution: ['两条边长度不同。', '对齐一端后，另一端会多出或留空。'], conclusion: '答：留下缺口。', defaultMistakeType: 'edge-match' },
    { id: 'puzzle-variant-1', level: 'variant', type: 'choice', stem: '一个上面带三角尖顶的“小房子”图形，旋转半圈。', prompt: '三角尖顶会在哪里？', options: [{ id: 'bottom', label: '下面' }, { id: 'top', label: '上面', mistakeType: 'rotation' }, { id: 'gone', label: '消失', mistakeType: 'part-loss' }], answer: 'bottom', hint: '半圈就是转180度，上下会互换。', solution: ['旋转半圈后，原来的上方到下方。', '尖顶仍存在，但朝下。'], conclusion: '答：在下面。', defaultMistakeType: 'rotation' },
    { id: 'puzzle-variant-2', level: 'variant', type: 'number', stem: '用4个同样大的小正方形，掐好拼成一个大正方形。', prompt: '每排要放几个小正方形？', answer: '2', hint: '4个要排2排，每排同样多。', solution: ['4个分成两排。', '每排2个，形成2行2列。'], conclusion: '答：每排2个。', defaultMistakeType: 'layout' },
    { id: 'puzzle-challenge-1', level: 'challenge', type: 'choice', stem: '要用两个同样的直角三角形拼成大三角形。', prompt: '拼搭时首先应关注什么？', options: [{ id: 'edges', label: '哪些边一样长、能对齐' }, { id: 'color', label: '图形的颜色', mistakeType: 'irrelevant-feature' }, { id: 'name', label: '图形的名字长短', mistakeType: 'irrelevant-feature' }], answer: 'edges', hint: '拼接处是由什么组成的？', solution: ['拼接处是两条边。', '先找等长边，再考虑旋转方向。'], conclusion: '答：先关注能对齐的等长边。', defaultMistakeType: 'edge-match' },
    { id: 'puzzle-challenge-2', level: 'challenge', type: 'choice', stem: '拼好后外边应是长方形，但结果中间有一个洞。', prompt: '这说明什么？', options: [{ id: 'wrong', label: '拼搭还没有完成，需要调整' }, { id: 'right', label: '只要外边像就算成功', mistakeType: 'ignore-gap' }, { id: 'remove', label: '把洞当作不存在', mistakeType: 'ignore-gap' }], answer: 'wrong', hint: '完整图形内部能留空吗？', solution: ['拼搭要无缺口、无重叠。', '中间的洞是缺口，需要调整图形位置。'], conclusion: '答：需要重新调整。', defaultMistakeType: 'ignore-gap' },
  ],
  mistakeLabels: { boundary: '没有检查外边形状', rotation: '旋转后方向判断错误', 'part-count': '分割后的部分数量错误', 'edge-match': '没有对齐等长边', 'part-loss': '误以为旋转会丢失部分', layout: '行列排列错误', 'irrelevant-feature': '关注了与拼搭无关的特征', 'ignore-gap': '忽略了缺口或重叠' },
})

export const quantitySenseStudyCourse = course({
  id: 'quantity-sense', title: '量感与比较', subtitle: '先确定比什么，再用同一种方法比',
  goals: ['能直接比较数量、长短、轻重和容量', '理解比较时要统一起点或单位', '会用一一对应说清多少'],
  explanation: [
    { title: '一一对应比多少', lead: '排得长不一定数量就多。', paragraphs: ['把两组物品一个对一个配对，哪组有剩余，哪组就更多。', '如果每个都能找到搭档且没有剩下，两组就同样多。'], key: '比多少，最可靠的方法是一一对应。' },
    { title: '比长短要对齐起点', lead: '起点不同，只看终点会被骗。', paragraphs: ['两支铅笔要把一端对齐，再看另一端谁伸得更远。', '比轻重用同一架天平，比容量要用同样的小杯去量，标准不能中途改变。'], key: '公平比较：对齐起点，统一标准。' },
  ],
  distinctions: [{ term: '数量', meaning: '有几个', example: '8个球比6个球多' }, { term: '长度', meaning: '从一端到另一端的距离', example: '铅笔对齐后比长短' }, { term: '容量', meaning: '容器能装多少', example: '用同样的杯子量水' }],
  method: [{ title: '定对象', detail: '说清在比数量、长度、轻重还是容量。' }, { title: '统一标准', detail: '对齐起点或使用同一工具。' }, { title: '逐一比较', detail: '配对、测量或观察剩余。' }, { title: '说完整句', detail: '用“谁比谁……”说出结论。' }],
  example: {
    stem: '红组有6个圆片，排得很密；蓝组有5个圆片，排得很开。', question: '哪一组圆片更多？',
    steps: [{ title: '确定比较对象', detail: '题目比的是圆片数量，不是队伍长度。' }, { title: '一一对应', detail: '每个红圆片和一个蓝圆片配对。' }, { title: '观察剩余', detail: '5对配完后，红组还剩1个。' }, { title: '说出结论', detail: '红组比蓝组多1个，排得长短不影响数量。' }],
    answer: '红组更多，多1个', check: '6比5大，一一对应后红组剩1个。',
  },
  questions: [
    { id: 'sense-follow-1', level: 'follow', type: 'choice', stem: '甲组有7颗糖，乙组有5颗糖。', prompt: '哪组更多？', options: [{ id: 'a', label: '甲组' }, { id: 'b', label: '乙组', mistakeType: 'reverse-compare' }, { id: 'same', label: '同样多', mistakeType: 'number-reading' }], answer: 'a', hint: '比较7和5。', solution: ['7比5大。', '甲组比乙组多2颗。'], conclusion: '答：甲组更多。', defaultMistakeType: 'number-reading' },
    { id: 'sense-follow-2', level: 'follow', type: 'number', stem: '8个红球和6个蓝球一一配对。', prompt: '红球会剩下几个？', answer: '2', hint: '8－6是多出的数量。', solution: ['6对配完。', '8－6＝2，红球剩2个。'], conclusion: '答：2个。', defaultMistakeType: 'pairing' },
    { id: 'sense-basic-1', level: 'basic', type: 'choice', stem: '两支铅笔摆放的起点不同。', prompt: '怎样比较长短最公平？', options: [{ id: 'align', label: '把一端对齐再比' }, { id: 'look', label: '直接看谁的尾端更靠右', mistakeType: 'start-point' }, { id: 'color', label: '颜色深的更长', mistakeType: 'irrelevant-feature' }], answer: 'align', hint: '起点不同时，终点不能直接比。', solution: ['先对齐一端。', '再看另一端谁伸得更远。'], conclusion: '答：对齐一端再比。', defaultMistakeType: 'start-point' },
    { id: 'sense-basic-2', level: 'basic', type: 'choice', stem: '天平左边下沉，右边翘起。', prompt: '哪边更重？', options: [{ id: 'left', label: '左边' }, { id: 'right', label: '右边', mistakeType: 'balance-direction' }, { id: 'same', label: '一样重', mistakeType: 'balance-direction' }], answer: 'left', hint: '更重的一边会往下。', solution: ['左边位置更低。', '所以左边更重。'], conclusion: '答：左边更重。', defaultMistakeType: 'balance-direction' },
    { id: 'sense-variant-1', level: 'variant', type: 'choice', stem: '甲瓶能装3大杯水，乙瓶能装5小杯水。', prompt: '能直接判断哪个瓶容量大吗？', options: [{ id: 'no', label: '不能，杯子大小不同' }, { id: 'b', label: '乙瓶，因为5比3大', mistakeType: 'unit-mismatch' }, { id: 'a', label: '甲瓶，因为大杯更大', mistakeType: 'unit-mismatch' }], answer: 'no', hint: '比较容量时，测量工具应怎样？', solution: ['大杯和小杯的容量不同。', '要换成同样的杯子重新量。'], conclusion: '答：不能直接判断。', defaultMistakeType: 'unit-mismatch' },
    { id: 'sense-variant-2', level: 'variant', type: 'choice', stem: '绳子甲用5根同样长的小棒量完，绳子乙用7根同样的小棒量完。', prompt: '哪根绳子更长？', options: [{ id: 'a', label: '甲绳', mistakeType: 'unit-reading' }, { id: 'b', label: '乙绳' }, { id: 'same', label: '同样长', mistakeType: 'number-reading' }], answer: 'b', hint: '小棒同样长，用得多的绳子更长。', solution: ['测量单位相同。', '7比5大，乙绳更长。'], conclusion: '答：乙绳更长。', defaultMistakeType: 'unit-reading' },
    { id: 'sense-challenge-1', level: 'challenge', type: 'choice', stem: '甲队6人站得很开，乙队7人站得很密。', prompt: '哪队人更多？', options: [{ id: 'b', label: '乙队' }, { id: 'a', label: '甲队，因为队伍更长', mistakeType: 'visual-spacing' }, { id: 'same', label: '同样多', mistakeType: 'number-reading' }], answer: 'b', hint: '队伍长度和人数是两件事。', solution: ['比的是人数。', '7比6多，乙队更多。'], conclusion: '答：乙队更多。', defaultMistakeType: 'visual-spacing' },
    { id: 'sense-challenge-2', level: 'challenge', type: 'choice', stem: '两个不同形状的瓶子装满水。', prompt: '怎样比较它们的容量？', options: [{ id: 'same-cup', label: '分别倒进同样的小杯里数杯数' }, { id: 'height', label: '高的瓶子一定容量大', mistakeType: 'single-feature' }, { id: 'width', label: '宽的瓶子一定容量大', mistakeType: 'single-feature' }], answer: 'same-cup', hint: '应用同一个测量标准。', solution: ['只看高或宽都不可靠。', '用同样的小杯测量，杯数多的容量大。'], conclusion: '答：用同样的小杯测量。', defaultMistakeType: 'single-feature' },
  ],
  mistakeLabels: { 'reverse-compare': '大小关系说反', 'number-reading': '数量读取错误', pairing: '一一对应后的剩余数算错', 'start-point': '比长短时没对齐起点', 'irrelevant-feature': '用颜色等无关特征比较', 'balance-direction': '天平高低与轻重关系判断错', 'unit-mismatch': '测量单位不一致', 'unit-reading': '不会根据单位数判断', 'visual-spacing': '被排列间距误导', 'single-feature': '只看高或宽一个特征' },
})

export const pictureEquationStudyCourse = course({
  id: 'picture-equations', title: '一图四式', subtitle: '找到整体和两个部分，读懂加减关系',
  goals: ['会从图中找到整体和两个部分', '能根据同一幅图写出两道加法和两道减法', '能说清每道算式的意思'],
  explanation: [
    { title: '一个整体，两个部分', lead: '同一幅图可以从“合起来”和“拿走一部分”两个方向看。', paragraphs: ['树上有3只鸟，树下有2只鸟，整体是5只。', '3和2是两个部分，5是整体。两个部分合起来就是整体。'], key: '部分＋部分＝整体。' },
    { title: '加法换顺序，减法从整体开始', lead: '两个部分换个位置，整体不变。', paragraphs: ['加法可以写3＋2＝5，也可以写2＋3＝5。', '减法要从整体5开始：5－3＝2，5－2＝3。不能用小数减大数来表示这幅图。'], key: '两加两减，都围绕同一个整体和两个部分。' },
  ],
  distinctions: [{ term: '整体', meaning: '两部分合在一起的总数', example: '3和2合成5' }, { term: '部分', meaning: '整体中分出的一组', example: '树上3只鸟' }, { term: '算式组', meaning: '用同三个数写成的两加两减', example: '3＋2＝5，2＋3＝5，5－3＝2，5－2＝3' }],
  method: [{ title: '找总数', detail: '数清整幅图一共有多少。' }, { title: '分两部分', detail: '根据颜色、位置或状态分组。' }, { title: '写两道加法', detail: '两个部分交换位置。' }, { title: '写两道减法', detail: '从整体分别减去一个部分。' }],
  example: {
    stem: '盘子里有4个红苹果和3个青苹果，一共7个。', question: '根据这幅图写出四道算式。',
    steps: [{ title: '确定整体', detail: '盘子里一共7个苹果，7是整体。' }, { title: '确定两个部分', detail: '红苹果4个，青苹果3个。' }, { title: '写两道加法', detail: '4＋3＝7，3＋4＝7。' }, { title: '写两道减法', detail: '7－4＝3，7－3＝4。' }],
    answer: '4＋3＝7，3＋4＝7，7－4＝3，7－3＝4', check: '四道算式都只用了3、4、7，且等式成立。',
  },
  questions: [
    { id: 'equation-follow-1', level: 'follow', type: 'number', stem: '左边有2朵花，右边有5朵花。', prompt: '一共有几朵花？', answer: '7', hint: '把两个部分合起来。', solution: ['2＋5＝7。', '整体是7朵。'], conclusion: '答：7朵。', defaultMistakeType: 'whole-part' },
    { id: 'equation-follow-2', level: 'follow', type: 'choice', stem: '一共6个球，其中2个红球，其余是蓝球。', prompt: '求蓝球数量应列哪道算式？', options: [{ id: 'sub', label: '6－2＝4' }, { id: 'add', label: '6＋2＝8', mistakeType: 'operation-choice' }, { id: 'reverse', label: '2－6', mistakeType: 'subtraction-order' }], answer: 'sub', hint: '已知整体和一个部分，求另一个部分。', solution: ['6是整体，2是红球这一部分。', '6－2＝4。'], conclusion: '答：6－2＝4。', defaultMistakeType: 'operation-choice' },
    { id: 'equation-basic-1', level: 'basic', type: 'number', stem: '一图中两个部分是3和5。', prompt: '整体是多少？', answer: '8', hint: '部分加部分得到整体。', solution: ['3＋5＝8。'], conclusion: '答：整体是8。', defaultMistakeType: 'whole-part' },
    { id: 'equation-basic-2', level: 'basic', type: 'choice', stem: '整体是9，两个部分是4和5。', prompt: '下面哪道算式不属于这组一图四式？', options: [{ id: 'wrong', label: '9＋4＝13' }, { id: 'add', label: '4＋5＝9', mistakeType: 'none' }, { id: 'sub', label: '9－5＝4', mistakeType: 'none' }], answer: 'wrong', hint: '加法的得数应该是整体9。', solution: ['4和5是部分，9是整体。', '9＋4又把整体和部分相加，关系错了。'], conclusion: '答：9＋4＝13不属于这组。', defaultMistakeType: 'whole-part' },
    { id: 'equation-variant-1', level: 'variant', type: 'number', stem: '一组算式中有6＋2＝8。', prompt: '用同三个数写减法，8－6等于几？', answer: '2', hint: '整体8减去部分6，剩下另一部分。', solution: ['8－6＝2。'], conclusion: '答：2。', defaultMistakeType: 'fact-family' },
    { id: 'equation-variant-2', level: 'variant', type: 'number', stem: '一共10条鱼，左边4条，右边有若干条。', prompt: '右边有几条？', answer: '6', hint: '用整体减左边这一部分。', solution: ['10－4＝6。', '右边有6条。'], conclusion: '答：6条。', defaultMistakeType: 'operation-choice' },
    { id: 'equation-challenge-1', level: 'challenge', type: 'choice', stem: '已知8－3＝5。', prompt: '下面哪道加法和它是同一组数量关系？', options: [{ id: 'right', label: '3＋5＝8' }, { id: 'wrong1', label: '8＋3＝11', mistakeType: 'whole-part' }, { id: 'wrong2', label: '3＋8＝11', mistakeType: 'whole-part' }], answer: 'right', hint: '8是整体，3和5是两个部分。', solution: ['两个部分3和5合成整体8。', '所以3＋5＝8。'], conclusion: '答：3＋5＝8。', defaultMistakeType: 'fact-family' },
    { id: 'equation-challenge-2', level: 'challenge', type: 'number', stem: '一幅图可以写出7＋3＝10、3＋7＝10、10－7＝3。', prompt: '第四道算式中，10－3等于几？', answer: '7', hint: '整体减去一个部分，得到另一个部分。', solution: ['10是整体。', '10－3＝7。'], conclusion: '答：7。', defaultMistakeType: 'fact-family' },
  ],
  mistakeLabels: { 'whole-part': '整体和部分关系弄反', 'operation-choice': '该用加法还是减法判断错误', 'subtraction-order': '减法没有从整体开始', 'fact-family': '不会用同三个数写算式组', calculation: '计算失误' },
})

export const firstGradeExpansionBatch = [
  countShapesStudyCourse,
  fillNumbersStudyCourse,
  shapePuzzleStudyCourse,
  quantitySenseStudyCourse,
  pictureEquationStudyCourse,
]
