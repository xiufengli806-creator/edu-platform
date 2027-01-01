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

export const compareDifferenceStudyCourse = course({
  id: 'compare-difference', title: '多多少、少多少', subtitle: '先一一对应，再看哪一部分没有搭档',
  goals: ['会用一一对应理解相差数', '能正确区分“多几”和“少几”', '会根据比较关系求原数'],
  explanation: [
    { title: '多出的部分就是相差数', lead: '两组物品先一对一排齐。', paragraphs: ['红球有8个，蓝球有5个。前5个可以一一配对，红球剩下3个。', '剩下的3个就是红球比蓝球多的数量，也是蓝球比红球少的数量。'], key: '相差数＝较大数－较小数。' },
    { title: '说反过来，差不变', lead: '甲比乙多3，就是乙比甲少3。', paragraphs: ['“谁多”和“谁少”的主角会交换，但两者的相差数不会改变。', '已知小数求大数用加法；已知大数求小数用减法。'], key: '小数＋差＝大数；大数－差＝小数。' },
  ],
  distinctions: [{ term: '多几', meaning: '较大数多出的部分', example: '8比5多3' }, { term: '少几', meaning: '较小数距离较大数的差', example: '5比8少3' }, { term: '相差数', meaning: '大数减小数的结果', example: '8－5＝3' }],
  method: [{ title: '找谁多', detail: '先比较两个数量的大小。' }, { title: '一一对应', detail: '想象把两组物品一对一排齐。' }, { title: '大减小', detail: '求出没有搭档的数量。' }, { title: '反向说一遍', detail: '把“多几”换成“少几”检查。' }],
  example: {
    stem: '小林有9张卡片，小雨有6张卡片。', question: '小林比小雨多几张？小雨比小林少几张？',
    steps: [{ title: '判断大小', detail: '9比6大，小林的卡片更多。' }, { title: '一一对应', detail: '前6张两人可以一对一配对。' }, { title: '求相差数', detail: '9－6＝3（张）。' }, { title: '正反说结论', detail: '小林多3张，反过来小雨少3张。' }],
    answer: '小林多3张，小雨少3张', check: '6＋3＝9，数量关系相符。',
  },
  questions: [
    { id: 'difference-follow-1', level: 'follow', type: 'number', stem: '红花有8朵，黄花有5朵。', prompt: '红花比黄花多几朵？', answer: '3', hint: '用较大数减较小数。', solution: ['8比5大。', '8－5＝3。'], conclusion: '答：多3朵。', defaultMistakeType: 'subtract-order' },
    { id: 'difference-follow-2', level: 'follow', type: 'choice', stem: '甲有7个，乙有4个。', prompt: '下面哪句话正确？', options: [{ id: 'right', label: '乙比甲少3个' }, { id: 'wrong', label: '乙比甲多3个', mistakeType: 'subject-reverse' }, { id: 'sum', label: '乙比甲少1个', mistakeType: 'add-instead' }], answer: 'right', hint: '7－4＝3，再看谁多谁少。', solution: ['甲7个更多。', '乙比甲少3个。'], conclusion: '答：乙比甲少3个。', defaultMistakeType: 'subject-reverse' },
    { id: 'difference-basic-1', level: 'basic', type: 'number', stem: '一班有10人，二班有7人。', prompt: '两班人数相差几人？', answer: '3', hint: '相差数不是两数的和。', solution: ['10－7＝3。'], conclusion: '答：相差3人。', defaultMistakeType: 'add-instead' },
    { id: 'difference-basic-2', level: 'basic', type: 'number', stem: '小明有6支笔，小红比小明多4支。', prompt: '小红有几支笔？', answer: '10', hint: '已知小数和多出的数，用加法。', solution: ['6＋4＝10。'], conclusion: '答：小红有10支。', defaultMistakeType: 'operation-choice' },
    { id: 'difference-variant-1', level: 'variant', type: 'number', stem: '红绳长12米，蓝绳比红绳短5米。', prompt: '蓝绳长几米？', answer: '7', hint: '已知大数，求小数用减法。', solution: ['12－5＝7。'], conclusion: '答：蓝绳长7米。', defaultMistakeType: 'operation-choice' },
    { id: 'difference-variant-2', level: 'variant', type: 'choice', stem: '乐乐比安安多2颗糖。', prompt: '下面哪句是同一个意思？', options: [{ id: 'right', label: '安安比乐乐少2颗' }, { id: 'wrong', label: '安安比乐乐多2颗', mistakeType: 'subject-reverse' }, { id: 'same', label: '两人同样多', mistakeType: 'ignore-difference' }], answer: 'right', hint: '多的人和少的人交换，差不变。', solution: ['乐乐多2颗。', '反过来安安少2颗。'], conclusion: '答：安安比乐乐少2颗。', defaultMistakeType: 'subject-reverse' },
    { id: 'difference-challenge-1', level: 'challenge', type: 'number', stem: '小青有13本书，比小兰多6本。', prompt: '小兰有几本书？', answer: '7', hint: '小青是较大数，减去多出的6本。', solution: ['13－6＝7。', '检查：7＋6＝13。'], conclusion: '答：小兰有7本。', defaultMistakeType: 'known-large' },
    { id: 'difference-challenge-2', level: 'challenge', type: 'number', stem: '甲比乙少5个，乙有11个。', prompt: '甲有几个？', answer: '6', hint: '“甲少”说明甲是小数。', solution: ['11－5＝6。'], conclusion: '答：甲有6个。', defaultMistakeType: 'subject-reverse' },
  ],
  mistakeLabels: { 'subtract-order': '减法大小顺序错误', 'subject-reverse': '比较的主角关系说反', 'add-instead': '把相差错算成总和', 'operation-choice': '已知大小数时加减法选错', 'ignore-difference': '忽略相差条件', 'known-large': '没有识别已知数是较大数' },
})

export const simpleLogicStudyCourse = course({
  id: 'simple-logic', title: '简单逻辑推理', subtitle: '把条件变成记号，先用肯定条件',
  goals: ['会从题目中找到肯定和排除条件', '能用列表或记号整理信息', '会用排除法得出唯一结论'],
  explanation: [
    { title: '先放好确定的一项', lead: '“小明一定选蓝色”是直接可以放好的信息。', paragraphs: ['肯定条件比“不是红色”更容易使用，应该先标出。', '确定一项后，这个选项就不再属于其他人，剩下的范围会越来越小。'], key: '肯定条件先定位。' },
    { title: '“不是”用来排除', lead: '划掉不可能，剩下的就是答案。', paragraphs: ['如果小红不是第一，也不是第三，那么她只能是第二。', '每得到一个结论，都要回头检查所有条件，不能只符合其中一句。'], key: '划掉不可能，剩下唯一可能。' },
  ],
  distinctions: [{ term: '肯定条件', meaning: '直接告诉我们答案的一部分', example: '小明选蓝色' }, { term: '排除条件', meaning: '告诉我们某个选项不可能', example: '小红不是第一' }, { term: '唯一结论', meaning: '同时符合所有条件的一个答案', example: '排除后只剩第二' }],
  method: [{ title: '列选项', detail: '把人物、颜色或位置排列清楚。' }, { title: '放肯定项', detail: '先标出“是”和“一定”。' }, { title: '划掉不可能', detail: '再使用“不是”条件排除。' }, { title: '逐句检查', detail: '让结论与每一句条件都相符。' }],
  example: {
    stem: '小明、小红、小青分别拿着红、黄、蓝三种颜色的气球，每人一种。小明拿蓝气球，小红没拿红气球。', question: '小红和小青各拿什么颜色？',
    steps: [{ title: '先用肯定条件', detail: '小明已确定拿蓝色，蓝色不再分给其他人。' }, { title: '列出剩余选项', detail: '小红和小青只能在红、黄中选。' }, { title: '使用排除条件', detail: '小红不是红色，所以小红是黄色。' }, { title: '确定最后一项', detail: '只剩红色，所以小青拿红气球。' }],
    answer: '小红拿黄色，小青拿红色', check: '三人颜色不重复，并且符合两个已知条件。',
  },
  questions: [
    { id: 'logic-follow-1', level: 'follow', type: 'choice', stem: '红、黄两支笔分给甲、乙，每人一支。甲拿的不是红笔。', prompt: '甲拿什么颜色？', options: [{ id: 'yellow', label: '黄色' }, { id: 'red', label: '红色', mistakeType: 'ignore-not' }], answer: 'yellow', hint: '排除红色后只剩哪个？', solution: ['甲不是红色。', '两个选项中只剩黄色。'], conclusion: '答：黄色。', defaultMistakeType: 'ignore-not' },
    { id: 'logic-follow-2', level: 'follow', type: 'choice', stem: '小云、小雨一个排第一，一个排第二。小云排第一。', prompt: '小雨排第几？', options: [{ id: '2', label: '第二' }, { id: '1', label: '第一', mistakeType: 'duplicate-option' }], answer: '2', hint: '第一已经被小云占用。', solution: ['两人名次不重复。', '小雨只能排第二。'], conclusion: '答：第二。', defaultMistakeType: 'duplicate-option' },
    { id: 'logic-basic-1', level: 'basic', type: 'choice', stem: '盒子在桌上或柜子里。盒子不在桌上。', prompt: '盒子在哪里？', options: [{ id: 'cabinet', label: '柜子里' }, { id: 'table', label: '桌上', mistakeType: 'ignore-not' }], answer: 'cabinet', hint: '两个位置排除一个。', solution: ['不在桌上。', '所以只能在柜子里。'], conclusion: '答：柜子里。', defaultMistakeType: 'elimination' },
    { id: 'logic-basic-2', level: 'basic', type: 'choice', stem: '甲、乙、丙分别住1、2、3号房。甲住1号，乙不住3号。', prompt: '乙住几号房？', options: [{ id: '2', label: '2号' }, { id: '1', label: '1号', mistakeType: 'used-option' }, { id: '3', label: '3号', mistakeType: 'ignore-not' }], answer: '2', hint: '1号已给甲，3号被排除。', solution: ['乙不能选1号和3号。', '只剩2号。'], conclusion: '答：2号。', defaultMistakeType: 'elimination' },
    { id: 'logic-variant-1', level: 'variant', type: 'choice', stem: '三只小动物比身高。小熊比小兔高，小兔比小猫高。', prompt: '谁最高？', options: [{ id: 'bear', label: '小熊' }, { id: 'rabbit', label: '小兔', mistakeType: 'chain-break' }, { id: 'cat', label: '小猫', mistakeType: 'chain-reverse' }], answer: 'bear', hint: '把两句连成“小熊＞小兔＞小猫”。', solution: ['小熊＞小兔。', '小兔＞小猫。', '所以小熊最高。'], conclusion: '答：小熊。', defaultMistakeType: 'chain-break' },
    { id: 'logic-variant-2', level: 'variant', type: 'choice', stem: '红盒不在左边，蓝盒在红盒右边。三个位置是左、中、右。', prompt: '红盒在哪里？', options: [{ id: 'middle', label: '中间' }, { id: 'left', label: '左边', mistakeType: 'ignore-not' }, { id: 'right', label: '右边', mistakeType: 'no-space' }], answer: 'middle', hint: '红盒右边还必须留位置给蓝盒。', solution: ['红盒不在左边。', '如果在右边，蓝盒就无法放在它右边。', '所以红盒在中间。'], conclusion: '答：中间。', defaultMistakeType: 'no-space' },
    { id: 'logic-challenge-1', level: 'challenge', type: 'choice', stem: '甲、乙、丙跑步名次不同。甲不是第一，乙不是第一也不是第三。', prompt: '谁是第一？', options: [{ id: 'c', label: '丙' }, { id: 'a', label: '甲', mistakeType: 'ignore-not' }, { id: 'b', label: '乙', mistakeType: 'ignore-not' }], answer: 'c', hint: '乙只能第二，甲不是第一。', solution: ['乙是第二。', '甲不是第一，所以第一只能是丙。'], conclusion: '答：丙是第一。', defaultMistakeType: 'multi-condition' },
    { id: 'logic-challenge-2', level: 'challenge', type: 'choice', stem: '三个杯子分别装水、牛奶、果汁。甲杯不是水，乙杯是果汁，丙杯不是牛奶。', prompt: '甲杯装什么？', options: [{ id: 'milk', label: '牛奶' }, { id: 'water', label: '水', mistakeType: 'ignore-not' }, { id: 'juice', label: '果汁', mistakeType: 'used-option' }], answer: 'milk', hint: '先确定乙杯，再看丙杯。', solution: ['乙杯是果汁。', '丙杯不是牛奶，又不能是已用的果汁，所以是水。', '甲杯只剩牛奶。'], conclusion: '答：甲杯装牛奶。', defaultMistakeType: 'multi-condition' },
  ],
  mistakeLabels: { 'ignore-not': '忽略了“不是”条件', 'duplicate-option': '把同一选项分给多个对象', elimination: '排除后没有选剩下的唯一项', 'used-option': '使用了已被占用的选项', 'chain-break': '没有连起来比较', 'chain-reverse': '大小顺序推反', 'no-space': '没有为相对位置留空间', 'multi-condition': '没有同时使用所有条件' },
})

export const matchstickStudyCourse = course({
  id: 'matchstick-intro', title: '火柴棒初步', subtitle: '先数原来的，再看增加、拿走还是移动',
  goals: ['会按边数计算简单图形所需火柴棒', '理解相邻图形可以共用一条边', '能区分增加、拿走和移动一根'],
  explanation: [
    { title: '先数边，再看有没有共用', lead: '一个三角形有3条边，需3根火柴棒。', paragraphs: ['一个正方形有4条边，需4根。', '两个正方形并排时，中间的一条边由两个正方形共用，所以不是8根，而是7根。'], key: '相邻图形共用边，公共边只数一次。' },
    { title: '移动一根不改变总数', lead: '“移一根”包含拿走和放下两个动作。', paragraphs: ['增加一根后总数多1，拿走一根后总数少1。', '移动一根时，先从原来的地方拿走，再放到新位置，火柴棒总数不变。'], key: '移动后总根数不变，只改变位置。' },
  ],
  distinctions: [{ term: '增加', meaning: '新放入一根，总数增加', example: '4根变5根' }, { term: '拿走', meaning: '取走一根不再使用', example: '4根变3根' }, { term: '移动', meaning: '从原位置拿走后放到新位置', example: '总根数不变' }],
  method: [{ title: '数原来', detail: '先数清原图一共有几根。' }, { title: '找公共边', detail: '判断相邻图形是否共用火柴棒。' }, { title: '认动作', detail: '圈出题目要求的增加、拿走或移动。' }, { title: '查总数', detail: '按动作检查火柴棒总数是否正确。' }],
  example: {
    stem: '用火柴棒摆两个左右相邻、共用一条边的正方形。', question: '一共需要几根火柴棒？',
    steps: [{ title: '数第一个正方形', detail: '第一个正方形需4根。' }, { title: '观察公共边', detail: '第二个正方形与第一个共用中间的一条边。' }, { title: '计算新增部分', detail: '第二个只需再增加3根。' }, { title: '求总数', detail: '4＋3＝7（根）。' }],
    answer: '一共需要7根', check: '外边6根，中间公共边1根，共7根。',
  },
  questions: [
    { id: 'match-follow-1', level: 'follow', type: 'number', stem: '用火柴棒摆1个三角形，每条边用1根。', prompt: '需要几根？', answer: '3', hint: '三角形有几条边？', solution: ['三角形有3条边。', '每边1根，共3根。'], conclusion: '答：3根。', defaultMistakeType: 'edge-count' },
    { id: 'match-follow-2', level: 'follow', type: 'number', stem: '用火柴棒摆1个正方形，每条边用1根。', prompt: '需要几根？', answer: '4', hint: '正方形有4条边。', solution: ['4条边各需1根。'], conclusion: '答：4根。', defaultMistakeType: 'edge-count' },
    { id: 'match-basic-1', level: 'basic', type: 'number', stem: '两个正方形分开摆，不共用边。', prompt: '一共需要几根火柴棒？', answer: '8', hint: '每个4根，分开摆没有公共边。', solution: ['4＋4＝8。'], conclusion: '答：8根。', defaultMistakeType: 'shared-edge' },
    { id: 'match-basic-2', level: 'basic', type: 'choice', stem: '从5根火柴棒中拿走1根。', prompt: '还剩几根？', options: [{ id: '4', label: '4根' }, { id: '5', label: '5根', mistakeType: 'action-confusion' }, { id: '6', label: '6根', mistakeType: 'operation-choice' }], answer: '4', hint: '“拿走”会让总数减少。', solution: ['5－1＝4。'], conclusion: '答：4根。', defaultMistakeType: 'action-confusion' },
    { id: 'match-variant-1', level: 'variant', type: 'number', stem: '两个正方形左右相邻并共用一条边。', prompt: '一共需几根火柴棒？', answer: '7', hint: '第一个4根，第二个只新增3根。', solution: ['4＋3＝7。'], conclusion: '答：7根。', defaultMistakeType: 'shared-edge' },
    { id: 'match-variant-2', level: 'variant', type: 'choice', stem: '把1根火柴棒从左边移到右边。', prompt: '火柴棒总根数会怎样？', options: [{ id: 'same', label: '不变' }, { id: 'less', label: '少1根', mistakeType: 'action-confusion' }, { id: 'more', label: '多1根', mistakeType: 'action-confusion' }], answer: 'same', hint: '移动的还是原来那一根。', solution: ['先拿走，再放到新位置。', '没有新增也没有丢掉。'], conclusion: '答：总根数不变。', defaultMistakeType: 'action-confusion' },
    { id: 'match-challenge-1', level: 'challenge', type: 'number', stem: '三个正方形一字排开，相邻两个各共用一条边。', prompt: '一共需几根火柴棒？', answer: '10', hint: '第一个4根，后面每增加一个只加3根。', solution: ['4＋3＋3＝10。'], conclusion: '答：10根。', defaultMistakeType: 'shared-edge' },
    { id: 'match-challenge-2', level: 'challenge', type: 'number', stem: '原来有6根火柴棒，增加1根，再拿走2根。', prompt: '最后有几根？', answer: '5', hint: '按动作顺序计算。', solution: ['6＋1＝7。', '7－2＝5。'], conclusion: '答：5根。', defaultMistakeType: 'action-order' },
  ],
  mistakeLabels: { 'edge-count': '图形边数数错', 'shared-edge': '公共边重复计数', 'action-confusion': '混淆增加、拿走和移动', 'operation-choice': '增减动作与加减法对应错误', 'action-order': '没有按动作顺序计算' },
})

export const timeMoneyStudyCourse = course({
  id: 'time-money', title: '时间与人民币', subtitle: '先统一单位，再计算经过或找零',
  goals: ['会认整时、半时并计算简单经过时间', '知道1元等于10角', '会在统一单位后计算总价和找零'],
  explanation: [
    { title: '先看分针，再看时针', lead: '分针指12是整时，指6是半时。', paragraphs: ['分针指12、时针指3，是3时。', '分针指6时过了30分钟。时针在3和4之间，是3时30分，也叫3时半。'], key: '整时看12，半时看6。' },
    { title: '元和角先换成同一单位', lead: '1元＝10角。', paragraphs: ['2元5角可以看成25角，因为2元是20角。', '比较、相加或找零时，先全部换成角，算完再换回几元几角。'], key: '单位不同不直接算，先统一再计算。' },
  ],
  distinctions: [{ term: '时刻', meaning: '某一个具体时间点', example: '3时开始' }, { term: '经过时间', meaning: '从开始到结束过了多久', example: '3时到5时过2小时' }, { term: '元与角', meaning: '人民币单位', example: '1元＝10角' }],
  method: [{ title: '认单位', detail: '先看题目用的是时、分、元还是角。' }, { title: '统一单位', detail: '需要时把人民币都换成角。' }, { title: '画过程', detail: '时间题可以在数轴上画出开始和结束。' }, { title: '带单位检查', detail: '答案要写清时间或钱的单位。' }],
  example: {
    stem: '一本练习本2元6角，小明付了5元。', question: '应该找回多少钱？',
    steps: [{ title: '统一换成角', detail: '5元＝50角，2元6角＝26角。' }, { title: '理解找零', detail: '找零是付出的钱减去商品价格。' }, { title: '列式计算', detail: '50－26＝24（角）。' }, { title: '换回元和角', detail: '24角＝2元4角。' }],
    answer: '找回2元4角', check: '2元6角＋2元4角＝5元。',
  },
  questions: [
    { id: 'time-follow-1', level: 'follow', type: 'number', stem: '分针指12，时针指4。', prompt: '这是几时？', answer: '4', hint: '分针指12表示整时。', solution: ['这是4时。'], conclusion: '答：4时。', defaultMistakeType: 'clock-hand' },
    { id: 'time-follow-2', level: 'follow', type: 'number', stem: '上课从8时开始，9时结束。', prompt: '经过了几小时？', answer: '1', hint: '从8数到9。', solution: ['9－8＝1。'], conclusion: '答：1小时。', defaultMistakeType: 'elapsed-time' },
    { id: 'time-basic-1', level: 'basic', type: 'number', stem: '1元等于多少角？', prompt: '请填角数。', answer: '10', hint: '这是人民币的基本换算。', solution: ['1元＝10角。'], conclusion: '答：10角。', defaultMistakeType: 'unit-conversion' },
    { id: 'time-basic-2', level: 'basic', type: 'number', stem: '3元是多少角？', prompt: '请填角数。', answer: '30', hint: '每1元是10角。', solution: ['3个10角是30角。'], conclusion: '答：30角。', defaultMistakeType: 'unit-conversion' },
    { id: 'time-variant-1', level: 'variant', type: 'number', stem: '现在是2时，3小时后是几时？', prompt: '请填整时数。', answer: '5', hint: '“几小时后”用加法。', solution: ['2＋3＝5。'], conclusion: '答：5时。', defaultMistakeType: 'time-direction' },
    { id: 'time-variant-2', level: 'variant', type: 'number', stem: '一支笔2元，一块橡皮5角。', prompt: '一共是多少角？', answer: '25', hint: '先把2元换成20角。', solution: ['2元＝20角。', '20＋5＝25角。'], conclusion: '答：25角。', defaultMistakeType: 'mixed-unit' },
    { id: 'time-challenge-1', level: 'challenge', type: 'number', stem: '画画从3时半开始，4时结束。', prompt: '画了多少分钟？', answer: '30', hint: '3时半就是3时30分。', solution: ['3时30分到4时经过30分钟。'], conclusion: '答：30分钟。', defaultMistakeType: 'half-hour' },
    { id: 'time-challenge-2', level: 'challenge', type: 'number', stem: '一个玩具3兂7角，付出5元。', prompt: '找回多少角？', answer: '13', hint: '5元是50角，3兂7角是37角。', solution: ['50－37＝13角。'], conclusion: '答：找回13角，也就是1元3角。', defaultMistakeType: 'change-calculation' },
  ],
  mistakeLabels: { 'clock-hand': '时针和分针认反', 'elapsed-time': '把时刻当成经过时间', 'unit-conversion': '元和角换算错误', 'time-direction': '几小时前后的加减方向错误', 'mixed-unit': '没有统一人民币单位', 'half-hour': '不理解半时是30分钟', 'change-calculation': '找零时减法关系错误' },
})

export const wordProblemReadingStudyCourse = course({
  id: 'word-problem-reading', title: '生活应用题审题', subtitle: '圈已知、标问题、用一句话说清数量关系',
  goals: ['会区分已知条件和所求问题', '能根据数量变化选择加法或减法', '会排除无关信息并检查答案'],
  explanation: [
    { title: '先不急着算，先找三件事', lead: '谁的事？知道什么？要求什么？', paragraphs: ['把数字全部加起来并不是审题。要先看每个数字在题目里表示什么。', '可以用横线画出已知条件，用波浪线画出问题，再口头复述一遍。'], key: '先审题，后列式。' },
    { title: '看数量是合起来还是变少', lead: '关键不是背“一共用加法”，而是理解发生了什么。', paragraphs: ['两部分合起来、又来了一些，数量变多，通常用加法。', '拿走、吃掉、用掉或求两数相差，数量变少或要去掉一部分，通常用减法。'], key: '用一句话说关系：原来的怎样变成现在的。' },
  ],
  distinctions: [{ term: '已知条件', meaning: '题目已经告诉的数量信息', example: '原有8个' }, { term: '所求问题', meaning: '需要我们找到的结果', example: '现在还有几个' }, { term: '无关信息', meaning: '对当前问题没有用的条件', example: '铅笔是蓝色的' }],
  method: [{ title: '圈对象', detail: '找到题目在说谁或什么物品。' }, { title: '标条件和问题', detail: '分清已知数和要求的量。' }, { title: '说数量关系', detail: '判断是合并、变多、变少还是比较。' }, { title: '列式后回题', detail: '带着单位说答案，检查是否符合生活情境。' }],
  example: {
    stem: '篮子里原有8个苹果，小明拿走2个，篮子是红色的。', question: '篮子里现在还有几个苹果？',
    steps: [{ title: '找对象和问题', detail: '题目问篮子里现在的苹果数。' }, { title: '筛选有用条件', detail: '原有8个，拿走2个有用；篮子颜色与苹果数无关。' }, { title: '说数量变化', detail: '从原来的8个里拿走2个，数量变少。' }, { title: '列式作答', detail: '8－2＝6（个）。' }],
    answer: '现在还有6个苹果', check: '6＋2＝8，能回到原来的数量。',
  },
  questions: [
    { id: 'reading-follow-1', level: 'follow', type: 'choice', stem: '盘子里原有5块饼干，又放进3块。', prompt: '求现在的数量应用什么方法？', options: [{ id: 'add', label: '加法' }, { id: 'subtract', label: '减法', mistakeType: 'operation-choice' }], answer: 'add', hint: '又放进一些，数量变多。', solution: ['5＋3＝8。'], conclusion: '答：用加法。', defaultMistakeType: 'operation-choice' },
    { id: 'reading-follow-2', level: 'follow', type: 'number', stem: '车上有10人，下车了3人。', prompt: '车上还有几人？', answer: '7', hint: '下车后人数变少。', solution: ['10－3＝7。'], conclusion: '答：还有7人。', defaultMistakeType: 'change-direction' },
    { id: 'reading-basic-1', level: 'basic', type: 'number', stem: '左边有4只小鸭，右边有6只小鸭。', prompt: '一共有几只小鸭？', answer: '10', hint: '两部分合起来。', solution: ['4＋6＝10。'], conclusion: '答：一共10只。', defaultMistakeType: 'whole-part' },
    { id: 'reading-basic-2', level: 'basic', type: 'choice', stem: '小明有8支蓝色铅笔，送给同学2支。小明今年7岁。', prompt: '求剩下铅笔数时，哪个信息没有用？', options: [{ id: 'age', label: '小明今年7岁' }, { id: 'eight', label: '原有8支', mistakeType: 'relevance' }, { id: 'two', label: '送出2支', mistakeType: 'relevance' }], answer: 'age', hint: '年龄会影响铅笔数吗？', solution: ['需要用8和2计算。', '年龄与铅笔数无关。'], conclusion: '答：年龄信息没有用。', defaultMistakeType: 'relevance' },
    { id: 'reading-variant-1', level: 'variant', type: 'number', stem: '树上有7只鸟，飞来3只，又飞走1只。', prompt: '树上现在有几只鸟？', answer: '9', hint: '按发生的顺序先加后减。', solution: ['7＋3＝10。', '10－1＝9。'], conclusion: '答：现在有9只。', defaultMistakeType: 'event-order' },
    { id: 'reading-variant-2', level: 'variant', type: 'choice', stem: '小红有12张纸，做手工用了5张。', prompt: '下面哪个问题可以用12－5解决？', options: [{ id: 'left', label: '还剩几张纸' }, { id: 'total', label: '原来和用掉的一共多少', mistakeType: 'question-reading' }, { id: 'more', label: '再买几张后有20张', mistakeType: 'question-reading' }], answer: 'left', hint: '12－5表示从原有里去掉用掉的部分。', solution: ['12－5求的是剩下的部分。'], conclusion: '答：还剩几张纸。', defaultMistakeType: 'question-reading' },
    { id: 'reading-challenge-1', level: 'challenge', type: 'number', stem: '一箱有15个苹果，上午卖出4个，下午卖出3个。', prompt: '还剩几个？', answer: '8', hint: '可以分两次减，也可以先算共卖出几个。', solution: ['4＋3＝7，共卖出7个。', '15－7＝8。'], conclusion: '答：还剩8个。', defaultMistakeType: 'multi-step' },
    { id: 'reading-challenge-2', level: 'challenge', type: 'number', stem: '操场上有6个男生和5个女生，其中3人戴着帽子。', prompt: '操场上一共有几个学生？', answer: '11', hint: '戴帽子的人已经包含在男生和女生中，不要再加一次。', solution: ['6＋5＝11。', '戴帽子是另一种分类，不另外增加人数。'], conclusion: '答：一共11人。', defaultMistakeType: 'overlap-info' },
  ],
  mistakeLabels: { 'operation-choice': '加减法选择错误', 'change-direction': '数量变多或变少判断错', 'whole-part': '整体和部分关系不清', relevance: '不会排除无关信息', 'event-order': '没有按事情发生顺序计算', 'question-reading': '没有看清题目要求什么', 'multi-step': '多步数量关系未分解', 'overlap-info': '把重叠分类又计算一次' },
})

export const firstGradeExpansionBatch2 = [
  compareDifferenceStudyCourse,
  simpleLogicStudyCourse,
  matchstickStudyCourse,
  timeMoneyStudyCourse,
  wordProblemReadingStudyCourse,
]
