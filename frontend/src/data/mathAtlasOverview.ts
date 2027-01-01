/**
 * 学生端知识地图全景：主线 × 年段的阶段目标摘要。
 * 年段位置表示发展顺序示意，不等于已校审先修或教材逐年归属。
 */

export type AtlasStage = "primary" | "junior" | "senior";
export type AtlasSubjectId = "MA" | "ZH";

export interface AtlasOverviewBand {
  id: string;
  label: string;
  shortLabel: string;
  stage: AtlasStage;
  stageLabel: string;
  /** 展开目录时预填的起始年级；高中为 0（走模块目录） */
  startGrade: number;
  grades: number[];
}

export interface AtlasOverviewStrand {
  id: string;
  name: string;
  description: string;
}

export interface AtlasOverviewCell {
  strandId: string;
  bandId: string;
  title: string;
  goal: string;
  example?: string;
  caution?: string;
}

export interface AtlasOverviewSubject {
  subject: AtlasSubjectId;
  name: string;
  focus: string;
  source: string;
  disclaimer: string;
  strands: AtlasOverviewStrand[];
  cells: AtlasOverviewCell[];
}

/** 全景列：一至二 / 三至四 / 五至六 / 初中 / 高中 */
export const atlasOverviewBands: AtlasOverviewBand[] = [
  {
    id: "g1-2",
    label: "一至二年级",
    shortLabel: "一至二",
    stage: "primary",
    stageLabel: "小学",
    startGrade: 1,
    grades: [1, 2],
  },
  {
    id: "g3-4",
    label: "三至四年级",
    shortLabel: "三至四",
    stage: "primary",
    stageLabel: "小学",
    startGrade: 3,
    grades: [3, 4],
  },
  {
    id: "g5-6",
    label: "五至六年级",
    shortLabel: "五至六",
    stage: "primary",
    stageLabel: "小学",
    startGrade: 5,
    grades: [5, 6],
  },
  {
    id: "junior",
    label: "初中",
    shortLabel: "初中",
    stage: "junior",
    stageLabel: "初中",
    startGrade: 7,
    grades: [7, 8, 9],
  },
  {
    id: "senior",
    label: "高中",
    shortLabel: "高中",
    stage: "senior",
    stageLabel: "高中",
    startGrade: 0,
    grades: [],
  },
];

const mathStrands: AtlasOverviewStrand[] = [
  {
    id: "number",
    name: "数与运算",
    description: "数的意义、表示、大小关系和运算方法",
  },
  {
    id: "algebra",
    name: "数量关系与代数",
    description: "数量关系、规律、方程与函数",
  },
  {
    id: "geometry",
    name: "图形与几何",
    description: "形状、位置、测量与几何推理",
  },
  {
    id: "statistics",
    name: "统计与概率",
    description: "数据分类、收集、表示、分析及随机现象",
  },
  {
    id: "application",
    name: "综合应用",
    description: "情境问题、实践活动与综合解决问题",
  },
];

const chineseStrands: AtlasOverviewStrand[] = [
  {
    id: "language",
    name: "语言基础与积累",
    description: "拼音、识字写字、字词句运用和积累",
  },
  {
    id: "reading",
    name: "阅读与理解",
    description: "理解、概括、梳理、分析与评价",
  },
  {
    id: "expression",
    name: "表达与交流",
    description: "口语交际、写话、习作与论述",
  },
  {
    id: "culture",
    name: "古诗文与文化积累",
    description: "古诗文诵读、理解及文化语境",
  },
  {
    id: "integrated",
    name: "综合学习",
    description: "跨主题实践、园地整合和学习方法",
  },
];

function cell(
  strandId: string,
  bandId: string,
  title: string,
  goal: string,
  example?: string,
  caution?: string,
): AtlasOverviewCell {
  return { strandId, bandId, title, goal, example, caution };
}

const mathCells: AtlasOverviewCell[] = [
  // number
  cell(
    "number",
    "g1-2",
    "整数与加减",
    "理解 100 以内数的组成与大小，掌握加减含义与基本算法。",
    "把 13 看成 10 和 3，理解 13 − 3。",
    "计算熟练不能替代理解运算含义。",
  ),
  cell(
    "number",
    "g3-4",
    "乘除与小数初步",
    "理解等量分组、平均分，认识小数的初步含义与简单运算。",
    "18 支笔平均分成 3 组，每组 6 支。",
    "区分平均分成几份与每份几个。",
  ),
  cell(
    "number",
    "g5-6",
    "分数、小数与比",
    "扩展数的表示与运算，理解比和百分数的数量含义。",
    "一件商品八折，相当于原价的 80%。",
    "比较分率时要先确定单位“1”。",
  ),
  cell(
    "number",
    "junior",
    "有理数与实数",
    "引入负数、平方根等，扩展数的范围并巩固运算律。",
    "方程 x² = 2 引出新的数的表示。",
    "数的范围扩展后，需要重新关注运算条件。",
  ),
  cell(
    "number",
    "senior",
    "指数与对数",
    "理解新的运算及其与函数研究的联系，关注定义域。",
    "2³ = 8 与 log₂8 = 3 描述同一数量关系。",
    "对数的底数和真数都有取值条件。",
  ),
  // algebra
  cell(
    "algebra",
    "g1-2",
    "用算式表达关系",
    "从具体情境中找出已知量和所求量，用加减法表达关系。",
    "有 8 支笔，送出 3 支，还剩多少？用 8 − 3 表示。",
    "先说清每个数代表什么，再选择运算。",
  ),
  cell(
    "algebra",
    "g3-4",
    "从一步到多步",
    "把较复杂的问题拆成连续的数量关系，并用乘除表达。",
    "每盒 6 支笔，买 3 盒，送出 5 支：6 × 3 − 5。",
    "每一步的结果都应有明确的实际意义。",
  ),
  cell(
    "algebra",
    "g5-6",
    "用字母与方程表达",
    "用字母表示未知量，根据相等关系列简单方程。",
    "3 盒同样的笔共 18 支：3x = 18。",
    "等号表达两边相等，不只是提示写答案。",
  ),
  cell(
    "algebra",
    "junior",
    "方程与不等式",
    "研究未知数的取值，理解等式与不等式的变形依据。",
    "2x + 3 = 11；2x + 3 ≤ 11。",
    "不等式两边乘或除以负数时，不等号方向改变。",
  ),
  cell(
    "algebra",
    "senior",
    "函数性质与模型",
    "从定义域、单调性等角度研究函数，建立并检验模型。",
    "比较指数模型与一次模型在不同输入下的变化。",
    "模型需要说明适用范围，并接受实际数据的检验。",
  ),
  // geometry
  cell(
    "geometry",
    "g1-2",
    "认识形体与方位",
    "辨认常见平面与立体图形，用上下左右前后描述位置。",
    "说出教室里黑板在哪一面，门在哪一面。",
    "方位描述要先约定观察者的参照。",
  ),
  cell(
    "geometry",
    "g3-4",
    "周长、面积与角度",
    "理解周长与面积的含义，认识直角、锐角、钝角。",
    "用 1 平方厘米的小正方形铺满长方形，数出面积。",
    "周长是边线长度，面积是面的大小，二者不要混淆。",
  ),
  cell(
    "geometry",
    "g5-6",
    "体积、圆与初步推理",
    "认识圆的特征，理解体积含义，能进行简单图形推理。",
    "圆的周长与直径的比值接近 3.14。",
    "观察结论仍需用定义或已知性质说明理由。",
  ),
  cell(
    "geometry",
    "junior",
    "平面几何论证",
    "用定义、公理与定理进行线段、角、三角形的推理证明。",
    "证明两三角形全等后，对应边、对应角相等。",
    "图形直观可以启发思路，不能代替必要步骤。",
  ),
  cell(
    "geometry",
    "senior",
    "解析几何与空间",
    "用坐标与向量研究直线、圆锥曲线与空间几何关系。",
    "用两点式写出直线方程，并判断两直线垂直。",
    "代数结果要回到几何意义中解释。",
  ),
  // statistics
  cell(
    "statistics",
    "g1-2",
    "分类与简单统计",
    "按标准分类整理，用象形或简单条形图表示数量。",
    "把文具按颜色分类，数出每类有几个。",
    "分类标准不同，结果也会不同。",
  ),
  cell(
    "statistics",
    "g3-4",
    "数据收集与复式统计",
    "学会收集和记录数据，阅读复式统计表与条形图。",
    "调查班级同学最喜欢的运动项目并制成表。",
    "图表标题和单位要写清楚，避免误读。",
  ),
  cell(
    "statistics",
    "g5-6",
    "平均数与可能性",
    "理解平均数的意义，初步认识随机现象与可能性。",
    "比较两组数据的平均数，说明哪组更“集中”。",
    "平均数会被极端值影响，需结合情境判断。",
  ),
  cell(
    "statistics",
    "junior",
    "统计量与概率初步",
    "用中位数、众数等描述数据，理解简单随机事件概率。",
    "抛一枚均匀硬币，正面朝上的概率是 1/2。",
    "频率接近概率，但有限次试验不一定恰好等于。",
  ),
  cell(
    "statistics",
    "senior",
    "随机变量与推断",
    "用随机变量描述随机现象，理解分布与统计推断思想。",
    "用样本均值估计总体均值，并说明误差来源。",
    "推断结论要说明样本与总体的关系。",
  ),
  // application
  cell(
    "application",
    "g1-2",
    "情境中选运算",
    "在生活情境中判断用加还是减，说清算式含义。",
    "买文具花了 6 元，付给 10 元，找回多少？",
    "先理解题意，再写算式，避免见数就算。",
  ),
  cell(
    "application",
    "g3-4",
    "多步实际问题",
    "把实际问题拆成两步或三步，检验每一步是否合理。",
    "买 3 本同样的书共 24 元，又买 1 本笔记本 5 元，一共花多少？",
    "中间结果要能说清对应的实际量。",
  ),
  cell(
    "application",
    "g5-6",
    "综合数量关系",
    "综合运用分数、比、百分数解决较复杂的实际问题。",
    "一件商品先涨价 20%，再降价 20%，现价是否等于原价？",
    "两次变化的单位“1”可能不同。",
  ),
  cell(
    "application",
    "junior",
    "建模与方程应用",
    "把实际问题抽象成方程或不等式，并检验解的合理性。",
    "行程问题中根据“路程 = 速度 × 时间”列方程。",
    "求出的解要放回原情境检查是否合理。",
  ),
  cell(
    "application",
    "senior",
    "函数与优化建模",
    "选择合适函数模型描述变化，比较方案并解释结论。",
    "用一次函数或二次函数比较两种计费方案。",
    "模型适用范围与假设条件需要一并说明。",
  ),
];

/** 语文本轮轻量占位，结构对齐正式主线，文案保持样板级摘要 */
const chineseCells: AtlasOverviewCell[] = [
  cell(
    "language",
    "g1-2",
    "拼音识字起步",
    "借助拼音识字，联系语境积累常用词语。",
    "同一个字放入不同词语时，结合句子理解。",
  ),
  cell(
    "language",
    "g3-4",
    "词句理解方法",
    "运用上下文与生活经验理解词句。",
    "从前后句中的动作推想一个词的意思。",
  ),
  cell(
    "language",
    "g5-6",
    "表达方法与语感",
    "积累有特点的语言，体会描写和修辞效果。",
    "说明一处比喻写出了对象的什么特点。",
  ),
  cell(
    "language",
    "junior",
    "文言词句初步",
    "结合注释理解浅易文言文，积累常见词句。",
    "联系上下文判断一个常见文言词的意思。",
  ),
  cell(
    "language",
    "senior",
    "语言风格与语境",
    "联系文本及必要背景，理解语言风格与文化意味。",
    "结合意象与措辞分析诗歌中的情感表达。",
  ),
  cell(
    "reading",
    "g1-2",
    "读懂句子与事情",
    "借助上下文理解句意，说清人物做了什么。",
    "读完一个小故事，说清谁、在哪里、做了什么。",
  ),
  cell(
    "reading",
    "g3-4",
    "理解词句与段意",
    "联系上下文理解词句，借助关键语句把握一段话。",
    "找到一段中能帮助理解主要意思的句子。",
  ),
  cell(
    "reading",
    "g5-6",
    "概括内容与结构",
    "梳理事情发展和文章层次，用简洁语言概括。",
    "按起因、经过、结果梳理叙事文章。",
  ),
  cell(
    "reading",
    "junior",
    "梳理文体与线索",
    "结合文体特点梳理线索，理解人物与情感。",
    "找出反复出现的物件，分析它怎样连接事件。",
  ),
  cell(
    "reading",
    "senior",
    "比较阅读与评价",
    "比较不同文本的观点、材料和表达，形成有依据的评价。",
    "比较两篇同题材文章如何选择材料与组织表达。",
  ),
  cell(
    "expression",
    "g1-2",
    "说完整、找原句",
    "用完整的话表达理解，并找到相关句子。",
    "我觉得他很开心，因为文中写他笑了。",
  ),
  cell(
    "expression",
    "g3-4",
    "复述与说明理由",
    "有顺序地复述内容，说明判断理由。",
    "用自己的话复述故事，保留关键情节。",
  ),
  cell(
    "expression",
    "g5-6",
    "概括与引用依据",
    "区分主要与次要信息，围绕判断选择证据。",
    "用两处人物描写支持对人物特点的判断。",
  ),
  cell(
    "expression",
    "junior",
    "观点与材料",
    "表达明确观点，选择恰当材料进行说明。",
    "针对人物行为提出判断，并联系前后情节。",
  ),
  cell(
    "expression",
    "senior",
    "综合论述与反思",
    "组织多项证据，回应不同观点，修正自己的解释。",
    "比较不同解释，指出各自依据与局限。",
  ),
  cell(
    "culture",
    "g1-2",
    "歌谣与日积月累",
    "诵读浅近歌谣与日积月累，感受语言节奏。",
  ),
  cell(
    "culture",
    "g3-4",
    "古诗初读",
    "借助注释读懂古诗大意，积累名句。",
  ),
  cell(
    "culture",
    "g5-6",
    "古诗文理解",
    "联系语境理解古诗文，体会情感与画面。",
  ),
  cell(
    "culture",
    "junior",
    "文言与古诗词",
    "阅读浅易文言文与古诗词，把握基本内容。",
  ),
  cell(
    "culture",
    "senior",
    "文化语境阅读",
    "结合必要文化背景理解经典文本的表达。",
  ),
  cell(
    "integrated",
    "g1-2",
    "语文园地起步",
    "在园地与实践活动中综合运用识字与表达。",
  ),
  cell(
    "integrated",
    "g3-4",
    "主题实践",
    "围绕单元主题开展观察、交流与小练笔。",
  ),
  cell(
    "integrated",
    "g5-6",
    "跨课文整合",
    "把多篇课文的方法迁移到新的阅读与表达任务。",
  ),
  cell(
    "integrated",
    "junior",
    "专题探究",
    "围绕专题收集材料、整理观点并交流分享。",
  ),
  cell(
    "integrated",
    "senior",
    "研究性学习",
    "提出问题、检索资料、形成有依据的口头或书面成果。",
  ),
];

export const atlasOverviewBySubject: Record<
  AtlasSubjectId,
  AtlasOverviewSubject
> = {
  MA: {
    subject: "MA",
    name: "数学",
    focus: "数与运算 → 数量关系 → 方程与函数",
    source:
      "小学基线对齐系统知识目录主线；阶段目标为编辑聚合摘要。初高中部分为发展示意，待教材校审。",
    disclaimer:
      "年段位置表示发展顺序示意，不等于已校审先修关系，也不等同于特定教材的逐年教学顺序。",
    strands: mathStrands,
    cells: mathCells,
  },
  ZH: {
    subject: "ZH",
    name: "语文",
    focus: "读懂内容 → 概括梳理 → 分析评价",
    source:
      "语文全景为本轮轻量占位，结构对齐正式主线；细粒度目录仍以系统知识点为准。",
    disclaimer:
      "年段位置表示能力递进示意，不等于已校审先修或教材单元顺序。",
    strands: chineseStrands,
    cells: chineseCells,
  },
};

export function bandsForStage(
  stageFilter: AtlasStage | "all",
): AtlasOverviewBand[] {
  if (stageFilter === "all") return atlasOverviewBands;
  return atlasOverviewBands.filter((b) => b.stage === stageFilter);
}

export function findOverviewCell(
  subject: AtlasSubjectId,
  strandId: string,
  bandId: string,
): AtlasOverviewCell | undefined {
  return atlasOverviewBySubject[subject].cells.find(
    (c) => c.strandId === strandId && c.bandId === bandId,
  );
}

export function findBand(bandId: string): AtlasOverviewBand | undefined {
  return atlasOverviewBands.find((b) => b.id === bandId);
}
