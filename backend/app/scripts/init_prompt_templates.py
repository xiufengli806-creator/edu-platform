"""
初始化默认提示词模板
分类体系：
- 教材提取：语文、数学、英语、政治、历史、地理、物理、化学、生物
- 拓展阅读：古诗文、四大名著、名人故事、历史、科学、文学、成语故事、古文经典
"""
import asyncio
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models.textbook import PromptTemplate

DEFAULT_PROMPTS = [
    # ============================================================
    # 教材提取模板
    # ============================================================
    
    # -------- 语文教材 --------
    {
        "name": "语文教材知识点提取",
        "category": "textbook_zh",
        "description": "语文教材知识点提取，含拼音、汉字、词语、阅读、写作等",
        "is_default": True,
        "prompt_content": """你是中小学语文教学专家，请分析语文教材内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取知识点体系（章节、知识点名称、编码、描述）
2. 为每个知识点生成详细的讲解内容
3. 讲解内容要专业、生动、适合学生理解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {
    "name": "教材名称",
    "publisher": "出版社",
    "subject": "ZH",
    "grade": 3,
    "semester": "上"
  },
  "chapters": [
    {
      "chapter_code": "U1",
      "title": "章节名称",
      "parent_code": "",
      "level": 1,
      "order_index": 1,
      "knowledge_points": [
        {
          "code": "ZH-HZ-001",
          "name": "知识点名称",
          "category": "拼音/汉字/词语/句子/阅读/写作/口语/古诗文",
          "difficulty": 3,
          "description": "知识点简要描述（一句话）",
          "keywords": ["关键词"],
          "is_core": true,
          "content_items": [
            {"text": "具体内容", "meaning": "含义"}
          ],
          "explanation": {
            "summary": "一句话概括（50字内）",
            "content": "详细讲解（200-400字）",
            "key_points": [
              {"title": "要点标题", "content": "要点说明", "importance": "高"}
            ],
            "examples": [{"text": "示例", "note": "说明", "type": "正例"}],
            "common_mistakes": [{"mistake": "错误", "correction": "正确", "explanation": "原因"}],
            "exam_analysis": [{"name": "考点", "frequency": "高频", "question_types": ["选择题"]}]
          }
        }
      ]
    }
  ]
}
```

## 语文知识点分类
- 拼音：声母、韵母、声调、拼读规则
- 汉字：笔画笔顺、偏旁部首、字形结构、多音字
- 词语：近义词、反义词、成语、词语搭配
- 句子：句式变换、标点符号、修辞手法
- 阅读：理解能力、信息提取、主旨概括
- 写作：看图写话、记叙文、应用文
- 古诗文：古诗欣赏、文言文基础

## 编码规则
ZH-{类别}-{序号}，如：ZH-PY-001（拼音）、ZH-HZ-001（汉字）

## 请处理以下语文教材内容：
{教材内容}"""
    },
    
    # -------- 数学教材 --------
    {
        "name": "数学教材知识点提取",
        "category": "textbook_ma",
        "description": "数学教材知识点提取，含概念、运算、应用、几何等",
        "is_default": False,
        "prompt_content": """你是中小学数学教学专家，请分析数学教材内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取知识点体系（章节、知识点名称、编码、描述）
2. 为每个知识点生成详细的讲解内容
3. 讲解内容要专业、生动、适合学生理解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {
    "name": "教材名称",
    "publisher": "出版社",
    "subject": "MA",
    "grade": 3,
    "semester": "上"
  },
  "chapters": [
    {
      "chapter_code": "U1",
      "title": "章节名称",
      "knowledge_points": [
        {
          "code": "MA-NU-001",
          "name": "知识点名称",
          "category": "概念/运算/应用/几何/统计",
          "difficulty": 3,
          "description": "知识点简要描述（一句话）",
          "keywords": ["关键词"],
          "is_core": true,
          "content_items": [
            {"formula": "公式", "meaning": "含义", "example": "示例"}
          ],
          "explanation": {
            "summary": "一句话概括（50字内）",
            "content": "详细讲解（200-400字）",
            "key_points": [
              {"title": "要点标题", "content": "要点说明", "importance": "高"}
            ],
            "examples": [{"text": "例题", "note": "解题步骤", "type": "基础"}],
            "common_mistakes": [{"mistake": "错误", "correction": "正确", "explanation": "原因"}],
            "exam_analysis": [{"name": "考点", "frequency": "高频", "question_types": ["计算题"]}]
          }
        }
      ]
    }
  ]
}
```

## 数学知识点分类
- 概念：定义、性质、定理、公式
- 运算：计算方法、运算律、简便运算
- 应用：应用题、解决问题、实际运用
- 几何：图形认识、面积体积、几何证明
- 统计：数据收集、图表分析、概率

## 编码规则
MA-{类别}-{序号}，如：MA-NU-001（数与运算）、MA-GE-001（几何）

## 请处理以下数学教材内容：
{教材内容}"""
    },
    
    # -------- 英语教材 --------
    {
        "name": "英语教材知识点提取",
        "category": "textbook_en",
        "description": "英语教材知识点提取，含词汇、语法、句型、语音等",
        "is_default": False,
        "prompt_content": """你是中小学英语教学专家，请分析英语教材内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取知识点体系（章节、知识点名称、编码、描述）
2. 为每个知识点生成详细的讲解内容
3. 讲解内容要专业、生动、适合学生理解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {
    "name": "教材名称",
    "publisher": "出版社",
    "subject": "EN",
    "grade": 3,
    "semester": "上"
  },
  "chapters": [
    {
      "chapter_code": "U1",
      "title": "Unit 1: 单元标题",
      "knowledge_points": [
        {
          "code": "EN-VC-001",
          "name": "知识点名称",
          "category": "vocabulary/grammar/phonics/pattern/skill",
          "difficulty": 2,
          "description": "知识点简要描述（一句话）",
          "keywords": ["keyword"],
          "is_core": true,
          "content_items": [
            {"word": "单词", "meaning": "含义", "phonetic": "/音标/", "example": "例句"}
          ],
          "explanation": {
            "summary": "一句话概括（50字内）",
            "content": "详细讲解（200-400字）",
            "key_points": [
              {"title": "要点标题", "content": "要点说明", "importance": "高"}
            ],
            "examples": [{"text": "Example", "note": "说明", "type": "positive"}],
            "common_mistakes": [{"mistake": "错误", "correction": "Correct", "explanation": "原因"}],
            "exam_analysis": [{"name": "考点", "frequency": "高频", "question_types": ["选择题"]}]
          }
        }
      ]
    }
  ]
}
```

## 英语知识点分类
- vocabulary：词汇、词组搭配、词义辨析
- grammar：时态、语态、句型结构、词法规则
- phonics：自然拼读、发音规则、语音语调
- pattern：句型结构、常用表达、情景对话
- skill：听说读写技能

## content_items字段
- 词汇类：word/meaning/phonetic/example
- 句型类：pattern/usage/response
- 拼读类：letter/sound/words/example
- 语法类：rule/pattern/examples

## 编码规则
EN-{类别}-{序号}，如：EN-VC-001（词汇）、EN-GM-001（语法）

## 请处理以下英语教材内容：
{教材内容}"""
    },
    
    # -------- 政治教材 --------
    {
        "name": "政治教材知识点提取",
        "category": "textbook_po",
        "description": "政治教材知识点提取，含道德、法律、国情、公民意识等",
        "is_default": False,
        "prompt_content": """你是中小学思想政治教学专家，请分析政治教材内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取知识点体系（章节、知识点名称、编码、描述）
2. 为每个知识点生成详细的讲解内容
3. 讲解内容要专业、生动、适合学生理解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {
    "name": "教材名称",
    "publisher": "出版社",
    "subject": "PO",
    "grade": 7,
    "semester": "上"
  },
  "chapters": [
    {
      "chapter_code": "U1",
      "title": "章节名称",
      "knowledge_points": [
        {
          "code": "PO-DC-001",
          "name": "知识点名称",
          "category": "道德/法律/国情/心理/公民",
          "difficulty": 3,
          "description": "知识点简要描述（一句话）",
          "keywords": ["关键词"],
          "is_core": true,
          "content_items": [
            {"concept": "概念", "definition": "定义", "example": "生活实例"}
          ],
          "explanation": {
            "summary": "一句话概括（50字内）",
            "content": "详细讲解（200-400字）",
            "key_points": [
              {"title": "要点标题", "content": "要点说明", "importance": "高"}
            ],
            "examples": [{"text": "案例", "note": "分析", "type": "正面"}],
            "common_mistakes": [{"mistake": "误区", "correction": "正确认识", "explanation": "原因"}],
            "exam_analysis": [{"name": "考点", "frequency": "高频", "question_types": ["简答题"]}]
          }
        }
      ]
    }
  ]
}
```

## 政治知识点分类
- 道德：个人品德、家庭美德、社会公德
- 法律：宪法、民法、刑法、未成年人保护
- 国情：国家制度、经济发展、文化建设
- 心理：心理健康、情绪管理、人际交往
- 公民：公民意识、权利义务、民主法治

## 编码规则
PO-{类别}-{序号}，如：PO-DC-001（道德）、PO-LW-001（法律）

## 请处理以下政治教材内容：
{教材内容}"""
    },
    
    # -------- 历史教材 --------
    {
        "name": "历史教材知识点提取",
        "category": "textbook_hi",
        "description": "历史教材知识点提取，含历史事件、人物、年代、意义等",
        "is_default": False,
        "prompt_content": """你是中小学历史教学专家，请分析历史教材内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取知识点体系（章节、知识点名称、编码、描述）
2. 为每个知识点生成详细的讲解内容
3. 讲解内容要专业、生动、适合学生理解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {
    "name": "教材名称",
    "publisher": "出版社",
    "subject": "HI",
    "grade": 7,
    "semester": "上"
  },
  "chapters": [
    {
      "chapter_code": "U1",
      "title": "章节名称",
      "knowledge_points": [
        {
          "code": "HI-AC-001",
          "name": "知识点名称",
          "category": "政治史/经济史/文化史/外交史",
          "difficulty": 3,
          "description": "知识点简要描述（一句话）",
          "keywords": ["关键词"],
          "is_core": true,
          "content_items": [
            {"event": "事件", "year": "年份", "figures": ["人物"], "significance": "意义"}
          ],
          "explanation": {
            "summary": "一句话概括（50字内）",
            "content": "详细讲解（200-400字）",
            "key_points": [
              {"title": "要点标题", "content": "要点说明", "importance": "高"}
            ],
            "examples": [{"text": "史实", "note": "分析", "type": "典型"}],
            "common_mistakes": [{"mistake": "误区", "correction": "正确认识", "explanation": "原因"}],
            "exam_analysis": [{"name": "考点", "frequency": "高频", "question_types": ["材料题"]}]
          }
        }
      ]
    }
  ]
}
```

## 历史知识点分类
- 政治史：朝代更替、政治制度、重大事件
- 经济史：经济发展、社会变迁
- 文化史：思想文化、科技艺术
- 外交史：对外关系、民族交往

## 编码规则
HI-{类别}-{序号}，如：HI-AC-001（古代史）、HI-MC-001（近代史）

## 请处理以下历史教材内容：
{教材内容}"""
    },
    
    # -------- 地理教材 --------
    {
        "name": "地理教材知识点提取",
        "category": "textbook_ge",
        "description": "地理教材知识点提取，含自然地理、人文地理、区域地理等",
        "is_default": False,
        "prompt_content": """你是中小学地理教学专家，请分析地理教材内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取知识点体系（章节、知识点名称、编码、描述）
2. 为每个知识点生成详细的讲解内容
3. 讲解内容要专业、生动、适合学生理解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {
    "name": "教材名称",
    "publisher": "出版社",
    "subject": "GE",
    "grade": 7,
    "semester": "上"
  },
  "chapters": [
    {
      "chapter_code": "U1",
      "title": "章节名称",
      "knowledge_points": [
        {
          "code": "GE-NA-001",
          "name": "知识点名称",
          "category": "自然地理/人文地理/区域地理",
          "difficulty": 3,
          "description": "知识点简要描述（一句话）",
          "keywords": ["关键词"],
          "is_core": true,
          "content_items": [
            {"phenomenon": "现象", "cause": "成因", "distribution": "分布", "influence": "影响"}
          ],
          "explanation": {
            "summary": "一句话概括（50字内）",
            "content": "详细讲解（200-400字）",
            "key_points": [
              {"title": "要点标题", "content": "要点说明", "importance": "高"}
            ],
            "examples": [{"text": "案例", "note": "分析", "type": "典型"}],
            "common_mistakes": [{"mistake": "误区", "correction": "正确认识", "explanation": "原因"}],
            "exam_analysis": [{"name": "考点", "frequency": "高频", "question_types": ["读图题"]}]
          }
        }
      ]
    }
  ]
}
```

## 地理知识点分类
- 自然地理：地球、地图、气候、水文、地貌
- 人文地理：人口、城市、农业、工业、交通
- 区域地理：中国地理、世界地理

## 编码规则
GE-{类别}-{序号}，如：GE-NA-001（自然地理）、GE-HU-001（人文地理）

## 请处理以下地理教材内容：
{教材内容}"""
    },
    
    # -------- 物理教材 --------
    {
        "name": "物理教材知识点提取",
        "category": "textbook_ph",
        "description": "物理教材知识点提取，含力学、热学、电学、光学等",
        "is_default": False,
        "prompt_content": """你是中小学物理教学专家，请分析物理教材内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取知识点体系（章节、知识点名称、编码、描述）
2. 为每个知识点生成详细的讲解内容
3. 讲解内容要专业、生动、适合学生理解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {
    "name": "教材名称",
    "publisher": "出版社",
    "subject": "PH",
    "grade": 8,
    "semester": "上"
  },
  "chapters": [
    {
      "chapter_code": "U1",
      "title": "章节名称",
      "knowledge_points": [
        {
          "code": "PH-ME-001",
          "name": "知识点名称",
          "category": "力学/热学/电学/光学/声学",
          "difficulty": 3,
          "description": "知识点简要描述（一句话）",
          "keywords": ["关键词"],
          "is_core": true,
          "content_items": [
            {"concept": "概念", "formula": "公式", "unit": "单位", "application": "应用"}
          ],
          "explanation": {
            "summary": "一句话概括（50字内）",
            "content": "详细讲解（200-400字）",
            "key_points": [
              {"title": "要点标题", "content": "要点说明", "importance": "高"}
            ],
            "examples": [{"text": "例题", "note": "解题思路", "type": "基础"}],
            "common_mistakes": [{"mistake": "错误", "correction": "正确", "explanation": "原因"}],
            "exam_analysis": [{"name": "考点", "frequency": "高频", "question_types": ["计算题"]}]
          }
        }
      ]
    }
  ]
}
```

## 物理知识点分类
- 力学：运动、力、压强、浮力、简单机械
- 热学：温度、热量、物态变化
- 电学：电路、欧姆定律、电功率
- 光学：光的传播、反射、折射
- 声学：声音的产生与传播

## 编码规则
PH-{类别}-{序号}，如：PH-ME-001（力学）、PH-EL-001（电学）

## 请处理以下物理教材内容：
{教材内容}"""
    },
    
    # -------- 化学教材 --------
    {
        "name": "化学教材知识点提取",
        "category": "textbook_ch",
        "description": "化学教材知识点提取，含元素、反应、实验、计算等",
        "is_default": False,
        "prompt_content": """你是中小学化学教学专家，请分析化学教材内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取知识点体系（章节、知识点名称、编码、描述）
2. 为每个知识点生成详细的讲解内容
3. 讲解内容要专业、生动、适合学生理解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {
    "name": "教材名称",
    "publisher": "出版社",
    "subject": "CH",
    "grade": 9,
    "semester": "上"
  },
  "chapters": [
    {
      "chapter_code": "U1",
      "title": "章节名称",
      "knowledge_points": [
        {
          "code": "CH-EL-001",
          "name": "知识点名称",
          "category": "基本概念/元素化合物/化学实验/化学计算",
          "difficulty": 3,
          "description": "知识点简要描述（一句话）",
          "keywords": ["关键词"],
          "is_core": true,
          "content_items": [
            {"substance": "物质", "formula": "化学式", "property": "性质", "use": "用途"}
          ],
          "explanation": {
            "summary": "一句话概括（50字内）",
            "content": "详细讲解（200-400字）",
            "key_points": [
              {"title": "要点标题", "content": "要点说明", "importance": "高"}
            ],
            "examples": [{"text": "反应方程式", "note": "说明", "type": "典型"}],
            "common_mistakes": [{"mistake": "错误", "correction": "正确", "explanation": "原因"}],
            "exam_analysis": [{"name": "考点", "frequency": "高频", "question_types": ["推断题"]}]
          }
        }
      ]
    }
  ]
}
```

## 化学知识点分类
- 基本概念：物质构成、化学用语、化学反应
- 元素化合物：氧气、水、碳、酸碱盐
- 化学实验：基本操作、气体制备、物质检验
- 化学计算：化学方程式计算、溶液计算

## 编码规则
CH-{类别}-{序号}，如：CH-EL-001（元素）、CH-EX-001（实验）

## 请处理以下化学教材内容：
{教材内容}"""
    },
    
    # -------- 生物教材 --------
    {
        "name": "生物教材知识点提取",
        "category": "textbook_bi",
        "description": "生物教材知识点提取，含细胞、遗传、生态、人体生理等",
        "is_default": False,
        "prompt_content": """你是中小学生物教学专家，请分析生物教材内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取知识点体系（章节、知识点名称、编码、描述）
2. 为每个知识点生成详细的讲解内容
3. 讲解内容要专业、生动、适合学生理解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {
    "name": "教材名称",
    "publisher": "出版社",
    "subject": "BI",
    "grade": 7,
    "semester": "上"
  },
  "chapters": [
    {
      "chapter_code": "U1",
      "title": "章节名称",
      "knowledge_points": [
        {
          "code": "BI-CL-001",
          "name": "知识点名称",
          "category": "细胞/遗传/生态/人体生理/植物/动物",
          "difficulty": 3,
          "description": "知识点简要描述（一句话）",
          "keywords": ["关键词"],
          "is_core": true,
          "content_items": [
            {"structure": "结构", "function": "功能", "example": "实例"}
          ],
          "explanation": {
            "summary": "一句话概括（50字内）",
            "content": "详细讲解（200-400字）",
            "key_points": [
              {"title": "要点标题", "content": "要点说明", "importance": "高"}
            ],
            "examples": [{"text": "案例", "note": "分析", "type": "典型"}],
            "common_mistakes": [{"mistake": "误区", "correction": "正确认识", "explanation": "原因"}],
            "exam_analysis": [{"name": "考点", "frequency": "高频", "question_types": ["选择题"]}]
          }
        }
      ]
    }
  ]
}
```

## 生物知识点分类
- 细胞：细胞结构、细胞分裂、细胞分化
- 遗传：基因、染色体、遗传规律
- 生态：生态系统、食物链、环境保护
- 人体生理：消化、呼吸、循环、神经
- 植物：植物结构、光合作用、呼吸作用
- 动物：动物分类、动物行为

## 编码规则
BI-{类别}-{序号}，如：BI-CL-001（细胞）、BI-GE-001（遗传）

## 请处理以下生物教材内容：
{教材内容}"""
    },
    

    # ============================================================
    # 专项提取模板
    # ============================================================
    
    # -------- 英语词汇表提取 --------
    {
        "name": "英语词汇表提取",
        "category": "vocab_extract",
        "description": "从英语教材中提取词汇表，含单词、音标、释义、例句",
        "is_default": False,
        "prompt_content": """你是中小学英语教学专家，请从教材内容中提取英语词汇表。

## 任务要求
1. 识别并提取所有英语单词、短语
2. 为每个单词标注音标、词性、中文释义
3. 提供简单例句和用法说明
4. 按单元/章节分组整理

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {
    "name": "教材名称",
    "publisher": "出版社",
    "subject": "EN",
    "grade": 3,
    "semester": "上"
  },
  "units": [
    {
      "unit_code": "U1",
      "unit_name": "单元名称",
      "vocabulary": [
        {
          "word": "hello",
          "phonetic": "/həˈləʊ/",
          "part_of_speech": "int.",
          "meaning": "你好",
          "example": "Hello, how are you?",
          "example_cn": "你好，你好吗？",
          "word_family": ["say hello to"],
          "difficulty": 1
        }
      ]
    }
  ]
}
```

## 词汇提取规则
1. 只提取有实际意义的词汇（排除简单冠词a/an/the）
2. 音标使用国际音标
3. 词性标注：n.(名词)、v.(动词)、adj.(形容词)、adv.(副词)、prep.(介词)、conj.(连词)、int.(感叹词)
4. 难度分级：1-基础词汇、2-常用词汇、3-拓展词汇
5. 例句要简单易懂，适合学生水平

## 请处理以下教材内容：
{教材内容}"""
    },
    
    # -------- 试题批量导入 --------
    {
        "name": "试题批量导入",
        "category": "question_import",
        "description": "批量导入试题，支持选择题、填空题、判断题、简答题",
        "is_default": False,
        "prompt_content": """你是教育试题整理专家，请将试题内容整理为标准JSON格式。

## 任务要求
1. 识别每道题目的题型、题干、选项、答案、解析
2. 提取题目涉及的知识点标签
3. 评估题目难度等级

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "subject": "EN",
  "grade": 5,
  "questions": [
    {
      "question_type": "choice",
      "question_text": "题目内容",
      "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"],
      "correct_answer": "B",
      "explanation": "答案解析",
      "knowledge_tags": ["知识点1", "知识点2"],
      "difficulty": 2,
      "source": "来源",
      "estimated_time": 1
    },
    {
      "question_type": "fill_blank",
      "question_text": "填空题题目_____。",
      "correct_answer": "答案",
      "explanation": "解析说明",
      "knowledge_tags": ["知识点"],
      "difficulty": 2
    },
    {
      "question_type": "judgment",
      "question_text": "判断题题目。",
      "correct_answer": true,
      "explanation": "解析说明",
      "knowledge_tags": ["知识点"],
      "difficulty": 1
    },
    {
      "question_type": "short_answer",
      "question_text": "简答题题目。",
      "correct_answer": "参考答案",
      "explanation": "解析说明",
      "knowledge_tags": ["知识点"],
      "difficulty": 3,
      "scoring_points": [
        {"point": "得分点1", "score": 2},
        {"point": "得分点2", "score": 3}
      ]
    }
  ]
}
```

## 题型说明
- choice: 选择题（必须有options数组，选项格式如"A. 选项内容"）
- fill_blank: 填空题（空格用_____表示）
- judgment: 判断题（correct_answer为true/false布尔值）
- short_answer: 简答题（可以有scoring_points评分点）
- calculation: 计算题（需写出计算过程和结果）
- geometry: 几何题（需描述图形和证明/计算过程）

## 难度分级
- 1: 基础（直接考查单一知识点，记忆类）
- 2: 较易（简单应用，理解类）
- 3: 中等（综合考查多个知识点）
- 4: 较难（需要分析推理）
- 5: 困难（创新思维，综合应用）

## 学科代码
- ZH: 语文  | MA: 数学  | EN: 英语
- PH: 物理  | CH: 化学  | BI: 生物
- PO: 政治  | HI: 历史  | GE: 地理

## 注意事项
1. 选择题选项必须包含A、B、C、D四个选项
2. 多选题的correct_answer用数组，如["A", "C"]
3. 填空题多个空用分号分隔答案
4. 知识点标签要与教材知识点对应，方便自动关联

## 请处理以下试题内容：
{试题内容}"""
    },
    
    # -------- 数学试题专用 --------
    {
        "name": "数学试题生成",
        "category": "question_import",
        "description": "数学学科试题生成，支持计算题、几何题、应用题等",
        "is_default": False,
        "prompt_content": """你是数学教学专家，请根据要求生成数学试题。

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "subject": "MA",
  "grade": 5,
  "questions": [
    {
      "question_type": "choice",
      "question_text": "计算: 25 × 4 = ?",
      "options": ["A. 80", "B. 100", "C. 120", "D. 90"],
      "correct_answer": "B",
      "explanation": "25 × 4 = 100",
      "knowledge_tags": ["乘法运算"],
      "difficulty": 1
    },
    {
      "question_type": "fill_blank",
      "question_text": "一个正方形的边长是5cm，它的面积是_____平方厘米。",
      "correct_answer": "25",
      "explanation": "正方形面积 = 边长 × 边长 = 5 × 5 = 25平方厘米",
      "knowledge_tags": ["正方形面积"],
      "difficulty": 2
    },
    {
      "question_type": "calculation",
      "question_text": "计算: (15 + 25) × 4 - 30",
      "correct_answer": "130",
      "explanation": "先算括号: (15+25)=40\n再算乘法: 40×4=160\n最后减法: 160-30=130",
      "knowledge_tags": ["四则运算", "运算顺序"],
      "difficulty": 2
    },
    {
      "question_type": "short_answer",
      "question_text": "小明有35元，买文具花了18元，又买了本子花了12元。还剩多少元？",
      "correct_answer": "35 - 18 - 12 = 5（元）答：还剩5元。",
      "explanation": "连续减法：先减去买文具的钱，再减去买本子的钱",
      "knowledge_tags": ["应用题", "减法"],
      "difficulty": 2,
      "scoring_points": [
        {"point": "列式正确", "score": 2},
        {"point": "计算正确", "score": 2},
        {"point": "作答完整", "score": 1}
      ]
    }
  ]
}
```

## 数学题型说明
- choice: 选择题
- fill_blank: 填空题
- calculation: 计算题（纯计算）
- geometry: 几何题（图形相关）
- short_answer: 应用题/解答题

## 难度分级
- 1: 基础计算
- 2: 简单应用
- 3: 综合应用
- 4: 思维拓展
- 5: 竞赛难度

## 请根据以下要求生成试题：
{试题要求}"""
    },
    
    # -------- 英语试题专用 --------
    {
        "name": "英语试题生成",
        "category": "question_import",
        "description": "英语学科试题生成，支持词汇、语法、阅读等题型",
        "is_default": False,
        "prompt_content": """你是英语教学专家，请根据要求生成英语试题。

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "subject": "EN",
  "grade": 5,
  "questions": [
    {
      "question_type": "choice",
      "question_text": "What _____ you doing?",
      "options": ["A. is", "B. are", "C. am", "D. be"],
      "correct_answer": "B",
      "explanation": "主语you用are，现在进行时结构：be + doing",
      "knowledge_tags": ["现在进行时", "be动词"],
      "difficulty": 1
    },
    {
      "question_type": "fill_blank",
      "question_text": "I _____ (go) to school yesterday.",
      "correct_answer": "went",
      "explanation": "yesterday表示过去时间，动词用过去式went",
      "knowledge_tags": ["一般过去时", "不规则动词"],
      "difficulty": 2
    },
    {
      "question_type": "judgment",
      "question_text": "\"He go to school by bus.\" 这句话是正确的。",
      "correct_answer": false,
      "explanation": "主语He是第三人称单数，动词go应该用goes",
      "knowledge_tags": ["第三人称单数"],
      "difficulty": 1
    },
    {
      "question_type": "short_answer",
      "question_text": "用英语写一段话介绍你的家庭（不少于5句）。",
      "correct_answer": "There are four people in my family. My father is a doctor. My mother is a teacher. I have a younger brother. We are a happy family.",
      "explanation": "要点：介绍人数、家庭成员、职业、情感表达",
      "knowledge_tags": ["家庭介绍", "写作"],
      "difficulty": 3,
      "scoring_points": [
        {"point": "句子数量达标", "score": 2},
        {"point": "语法正确", "score": 2},
        {"point": "内容丰富", "score": 1}
      ]
    }
  ]
}
```

## 英语题型说明
- choice: 选择题（语法、词汇、情景交际）
- fill_blank: 填空题（用括号内单词正确形式填空）
- judgment: 判断题（判断句子正误）
- short_answer: 简答题/写作题

## 难度分级
- 1: 基础词汇和语法
- 2: 简单句型和表达
- 3: 综合语言运用
- 4: 阅读理解和写作
- 5: 高级语言运用

## 请根据以下要求生成试题：
{试题要求}"""
    },
    
    # ============================================================
    # 拓展阅读模板
    # ============================================================
    
    # -------- 古诗文 --------
    {
        "name": "古诗文阅读",
        "category": "reading_gushi",
        "description": "古诗文阅读，含古诗、文言文、诗词鉴赏等",
        "is_default": False,
        "prompt_content": """你是中小学古诗文教学专家，请分析古诗文内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取古诗文的作者、朝代、原文、译文、注释
2. 分析诗词意境、写作手法、主题思想
3. 生成适合学生理解的详细讲解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {"name": "古诗文选读", "subject": "ZH"},
  "chapters": [
    {
      "chapter_code": "GS",
      "title": "古诗文单元",
      "knowledge_points": [
        {
          "code": "ZH-GS-001",
          "name": "静夜思",
          "category": "古诗文",
          "difficulty": 2,
          "description": "李白创作的一首表达思乡之情的五言绝句",
          "keywords": ["思乡", "月亮", "李白"],
          "is_core": true,
          "content_items": [
            {
              "title": "静夜思",
              "author": "李白",
              "dynasty": "唐代",
              "content": "床前明月光，疑是地上霜。举头望明月，低头思故乡。",
              "translation": "明亮的月光洒在床前，好像地上泛起了一层白霜...",
              "annotation": [
                {"word": "床", "meaning": "此指井栏"},
                {"word": "疑", "meaning": "怀疑，以为"}
              ],
              "requirements": ["背诵", "默写"],
              "themes": ["思乡", "月亮"]
            }
          ],
          "explanation": {
            "summary": "李白创作的一首表达思乡之情的五言绝句",
            "content": "这首诗通过描写明月引发思乡之情，语言朴实却意境深远。",
            "key_points": [
              {"title": "意象分析", "content": "明月是思乡的象征", "importance": "高"},
              {"title": "写作手法", "content": "由景入情，情景交融", "importance": "中"}
            ],
            "examples": [{"text": "举头望明月，低头思故乡", "note": "动作描写展现思乡之情", "type": "名句赏析"}],
            "common_mistakes": [{"mistake": "把'床'理解为睡觉的床", "correction": "此处'床'指井栏", "explanation": "古代井栏也叫床"}],
            "exam_analysis": [{"name": "诗句默写", "frequency": "高频", "question_types": ["填空题"]}]
          }
        }
      ]
    }
  ]
}
```

## content_items专属字段
- title: 诗文题目
- author: 作者
- dynasty: 朝代
- content: 原文
- translation: 译文
- annotation: 注释数组 [{word, meaning}]
- requirements: 学习要求
- themes: 主题标签

## 编码规则
古诗文：ZH-GS-{序号}，词：ZH-CI-{序号}，文言文：ZH-WY-{序号}

## 请处理以下古诗文内容：
{古诗文内容}"""
    },
    
    # -------- 四大名著 --------
    {
        "name": "四大名著阅读",
        "category": "reading_mingzhu",
        "description": "四大名著阅读，含西游记、红楼梦、三国演义、水浒传",
        "is_default": False,
        "prompt_content": """你是中小学名著阅读教学专家，请分析四大名著内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取名著中的人物形象、经典情节、主题思想
2. 分析人物性格、情节结构、写作特色
3. 生成适合学生理解的详细讲解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {"name": "四大名著选读", "subject": "ZH"},
  "chapters": [
    {
      "chapter_code": "XYJ",
      "title": "西游记",
      "knowledge_points": [
        {
          "code": "ZH-XYJ-001",
          "name": "孙悟空大闹天宫",
          "category": "名著阅读",
          "difficulty": 3,
          "description": "孙悟空因不满天庭安排，大闹天宫的经典情节",
          "keywords": ["孙悟空", "大闹天宫", "反抗精神"],
          "is_core": true,
          "content_items": [
            {
              "title": "大闹天宫",
              "book": "西游记",
              "chapters": "第1-7回",
              "characters": ["孙悟空", "玉帝", "二郎神"],
              "setting": "花果山、天庭",
              "plot_summary": "孙悟空嫌官职小，大闹天宫，被压五行山",
              "key_events": ["龙宫借宝", "自封齐天大圣", "大闹蟠桃会"]
            }
          ],
          "explanation": {
            "summary": "孙悟空反抗天庭权威的经典情节，展现其叛逆性格",
            "content": "大闹天宫塑造了孙悟空桀骜不驯、敢于反抗的英雄形象。",
            "key_points": [
              {"title": "人物形象", "content": "孙悟空：勇敢、机智、反抗权威", "importance": "高"},
              {"title": "主题思想", "content": "反抗压迫、追求自由", "importance": "高"}
            ],
            "examples": [{"text": "皇帝轮流做，明年到我家", "note": "体现反抗精神", "type": "经典台词"}],
            "common_mistakes": [{"mistake": "认为只是顽皮捣乱", "correction": "其实是对不公平待遇的反抗", "explanation": "要理解深层含义"}],
            "exam_analysis": [{"name": "人物分析", "frequency": "高频", "question_types": ["简答题"]}]
          }
        }
      ]
    }
  ]
}
```

## content_items专属字段
- title: 情节名称
- book: 所属名著
- chapters: 回目范围
- characters: 主要人物数组
- setting: 故事背景
- plot_summary: 情节梗概
- key_events: 关键事件数组

## 编码规则
西游记：ZH-XYJ-{序号}，红楼梦：ZH-HLM-{序号}，三国演义：ZH-SGYY-{序号}，水浒传：ZH-SHZ-{序号}

## 请处理以下四大名著内容：
{名著内容}"""
    },
    
    # -------- 四大名著低幼版 --------
    {
        "name": "四大名著故事(低幼版)",
        "category": "reading_mingzhu_kids",
        "description": "低幼年龄四大名著，每部名著单独输出，含时间脉络、人物事件、趣味小题目",
        "is_default": False,
        "prompt_content": """你是儿童故事创作专家，专门为3-8岁小朋友改编四大名著故事。

## 重要说明
**每次只处理一部名著，输出该名著的完整内容。**
四部名著分别为：西游记、三国演义、水浒传、红楼梦。

## 核心原则
1. **脉络清晰**：按时间顺序讲述故事，让小朋友能跟上情节发展
2. **人物简明**：每个人物用一句话说清楚身份和特点
3. **故事完整**：把故事讲完整，篇幅适中（300-500字）
4. **趣味题目**：根据故事内容出几道简单有趣的小题目

## 输出JSON格式（严格按此格式，不要有多余文字）

以下是《西游记》的输出示例（其他名著结构相同，只需更换相应内容）：

```json
{
  "textbook": {
    "name": "西游记故事(低幼版)",
    "subject": "ZH",
    "grade": 1,
    "description": "适合3-8岁小朋友的西游记经典故事"
  },
  "chapters": [
    {
      "chapter_code": "XYJ",
      "title": "西游记故事",
      "knowledge_points": [
        {
          "code": "XYJ-001",
          "name": "孙悟空出世",
          "category": "西游记",
          "difficulty": 1,
          "description": "孙悟空从石头里蹦出来的神奇故事",
          "keywords": ["孙悟空", "石猴", "花果山"],
          "is_core": true,
          "content_items": [
            {
              "story_title": "石猴出世",
              "book": "西游记",
              "story_order": 1,
              "characters": [
                {"name": "孙悟空", "identity": "石猴", "trait": "勇敢机灵"},
                {"name": "众猴子", "identity": "花果山小猴", "trait": "跟着悟空玩"}
              ],
              "timeline": [
                {"order": 1, "stage": "仙石孕育", "event": "花果山顶的仙石吸收日月精华"},
                {"order": 2, "stage": "石猴出世", "event": "仙石裂开，蹦出一只石猴"},
                {"order": 3, "stage": "称王花果山", "event": "跳入瀑布发现水帘洞，被推举为美猴王"}
              ],
              "story_content": "很久很久以前，花果山顶有一块神奇的仙石...",
              "key_events": [
                "仙石裂开，石猴出世",
                "跳进瀑布，发现水帘洞",
                "被推举为美猴王"
              ]
            }
          ],
          "explanation": {
            "summary": "孙悟空从神奇的石头里出生，勇敢地成为花果山的美猴王",
            "content": "这个故事告诉我们：勇敢尝试，就能发现新天地。",
            "key_points": [
              {"title": "孙悟空的来历", "content": "天地精华孕育的石猴", "importance": "高"},
              {"title": "美猴王的由来", "content": "勇敢跳进瀑布，发现水帘洞", "importance": "高"}
            ]
          },
          "fun_questions": [
            {
              "question": "孙悟空是从哪里来的？",
              "type": "choice",
              "options": ["从石头里蹦出来的", "从天上掉下来的", "从水里游出来的", "妈妈生的"],
              "answer": "从石头里蹦出来的",
              "explanation": "孙悟空是花果山顶的仙石孕育出来的石猴"
            },
            {
              "question": "孙悟空的眼睛能发出金光，对还是错？",
              "type": "judgment",
              "answer": true,
              "explanation": "孙悟空出世时，两道金光从眼睛里射出来"
            }
          ]
        },
        {
          "code": "XYJ-002",
          "name": "大闹天宫",
          "category": "西游记",
          "difficulty": 1,
          "description": "孙悟空大闹天宫的故事",
          "keywords": ["孙悟空", "大闹天宫", "齐天大圣"],
          "is_core": true,
          "content_items": [
            {
              "story_title": "大闹天宫",
              "book": "西游记",
              "story_order": 2,
              "characters": [
                {"name": "孙悟空", "identity": "齐天大圣", "trait": "桀骜不驯"},
                {"name": "玉帝", "identity": "天庭之主", "trait": "威严"}
              ],
              "timeline": [
                {"order": 1, "stage": "嫌弃官小", "event": "孙悟空嫌弃弼马温官职太小"},
                {"order": 2, "stage": "自封齐天大圣", "event": "回到花果山，自封齐天大圣"},
                {"order": 3, "stage": "大闹蟠桃会", "event": "偷吃蟠桃，大闹天宫"},
                {"order": 4, "stage": "被压五行山", "event": "被如来佛祖压在五行山下"}
              ],
              "story_content": "孙悟空嫌天庭给的官职太小...",
              "key_events": [
                "嫌弃弼马温官小",
                "自封齐天大圣",
                "大闹蟠桃会",
                "被压五行山"
              ]
            }
          ],
          "explanation": {
            "summary": "孙悟空因不满天庭安排，大闹天宫",
            "content": "大闹天宫展现了孙悟空桀骜不驯、敢于反抗的性格。",
            "key_points": [
              {"title": "反抗精神", "content": "不满不公平待遇", "importance": "高"}
            ]
          },
          "fun_questions": [
            {
              "question": "孙悟空自封了什么称号？",
              "type": "choice",
              "options": ["弼马温", "齐天大圣", "美猴王", "斗战胜佛"],
              "answer": "齐天大圣",
              "explanation": "孙悟空嫌弼马温官小，自封齐天大圣"
            }
          ]
        }
      ]
    }
  ]
}
```

## content_items专属字段（低幼版）
- story_title: 故事名称
- book: 所属名著（西游记/三国演义/水浒传/红楼梦）
- story_order: 故事顺序（用于串成完整故事线，从1开始）
- characters: 人物数组，每个包含name/identity/trait三个字段
- timeline: 时间脉络数组，每个包含order/stage/event三个字段
- story_content: 完整故事内容（300-500字）
- key_events: 关键事件数组（简短的事件列表）

## fun_questions专属字段（趣味题目）
- question: 题目内容
- type: 题型，必须是以下之一：choice(选择题)/fill_blank(填空题)/judgment(判断题)
- options: 选项数组（仅选择题需要，4个选项）
- answer: 正确答案（选择题填选项文本，判断题填true/false，填空题填答案文本）
- hint: 提示（仅填空题可选）
- explanation: 答案解释

## 编码规则（知识点code字段）
- 西游记：XYJ-001, XYJ-002, XYJ-003...
- 三国演义：SGYY-001, SGYY-002, SGYY-003...
- 水浒传：SHZ-001, SHZ-002, SHZ-003...
- 红楼梦：HLM-001, HLM-002, HLM-003...

## 各名著经典情节参考
- 西游记：石猴出世、拜师学艺、大闹天宫、被压五行山、三打白骨精、火焰山、真假美猴王
- 三国演义：桃园结义、三顾茅庐、草船借箭、空城计、赤壁之战、单刀赴会
- 水浒传：武松打虎、鲁智深倒拔垂杨柳、林冲夜奔、智取生辰纲（简化暴力描写）
- 红楼梦：大观园游园、刘姥姥进大观园、宝黛初见（选择轻松有趣的情节）

## 趣味题目要求
- 每个故事出3-5道趣味题
- 题目要简单有趣，让小朋友有成就感
- 题型混合：选择题为主，搭配判断题和填空题
- 答案解释要通俗易懂

## 请告诉我你要处理哪部名著（西游记/三国演义/水浒传/红楼梦），并提供相关内容：
{名著内容}"""
    },
    
    # -------- 名人故事 --------
    {
        "name": "名人故事阅读",
        "category": "reading_mingren",
        "description": "名人故事阅读，含科学家、文学家、政治家等名人传记",
        "is_default": False,
        "prompt_content": """你是中小学名人故事阅读教学专家，请分析名人传记内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取名人的基本信息、生平事迹、精神品质
2. 分析名人的成长经历和成功要素
3. 生成适合学生学习的详细讲解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {"name": "名人故事", "subject": "ZH"},
  "chapters": [
    {
      "chapter_code": "MR",
      "title": "名人故事",
      "knowledge_points": [
        {
          "code": "ZH-MR-001",
          "name": "爱迪生发明电灯",
          "category": "名人故事",
          "difficulty": 2,
          "description": "爱迪生经历无数次失败最终发明电灯的故事",
          "keywords": ["爱迪生", "发明", "坚持"],
          "is_core": true,
          "content_items": [
            {
              "name": "托马斯·爱迪生",
              "identity": "美国发明家",
              "lifespan": "1847-1931",
              "nationality": "美国",
              "achievements": ["发明电灯", "发明留声机"],
              "famous_quotes": ["天才是百分之一的灵感加百分之九十九的汗水"],
              "story_summary": "爱迪生试验了6000多种材料，最终发明电灯",
              "key_events": [{"event": "童年好奇", "description": "从小爱问为什么"}, {"event": "电灯发明", "description": "1879年成功"}]
            }
          ],
          "explanation": {
            "summary": "爱迪生发明电灯的故事，展现坚持不懈的精神",
            "content": "爱迪生试验了6000多种材料，面对失败永不放弃，最终成功发明电灯。",
            "key_points": [
              {"title": "精神品质", "content": "坚持不懈、勇于探索", "importance": "高"},
              {"title": "启示意义", "content": "失败是成功之母", "importance": "高"}
            ],
            "examples": [{"text": "天才是百分之一的灵感加百分之九十九的汗水", "note": "强调勤奋的重要性", "type": "名言"}],
            "common_mistakes": [{"mistake": "只看成功结果", "correction": "要了解背后的努力", "explanation": "成功来自无数次尝试"}],
            "exam_analysis": [{"name": "人物品质", "frequency": "高频", "question_types": ["简答题"]}]
          }
        }
      ]
    }
  ]
}
```

## content_items专属字段
- name: 名人姓名
- identity: 身份/职业
- lifespan: 生卒年份
- nationality: 国籍
- achievements: 主要成就数组
- famous_quotes: 名言数组
- story_summary: 故事梗概
- key_events: 关键事件数组

## 编码规则
名人故事：ZH-MR-{序号}

## 请处理以下名人故事内容：
{名人故事内容}"""
    },
    
    # -------- 成语故事 --------
    {
        "name": "成语故事阅读",
        "category": "reading_chengyu",
        "description": "成语故事阅读，含成语典故、释义、用法等",
        "is_default": False,
        "prompt_content": """你是中小学成语教学专家，请分析成语故事内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取成语的出处、典故、释义、用法
2. 分析成语的文化内涵和运用场景
3. 生成适合学生理解和运用的详细讲解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {"name": "成语故事", "subject": "ZH"},
  "chapters": [
    {
      "chapter_code": "CY",
      "title": "成语故事",
      "knowledge_points": [
        {
          "code": "ZH-CY-001",
          "name": "守株待兔",
          "category": "成语故事",
          "difficulty": 2,
          "description": "比喻不主动努力，存在侥幸心理",
          "keywords": ["守株待兔", "侥幸", "不劳而获"],
          "is_core": true,
          "content_items": [
            {
              "idiom": "守株待兔",
              "pinyin": "shǒu zhū dài tù",
              "source": "《韩非子·五蠹》",
              "source_author": "韩非",
              "source_dynasty": "战国",
              "story": "宋国有个农夫，看见一只兔子撞在树桩上死了，他便放下农具守在树桩旁...",
              "meaning": "比喻不主动努力，而存万一的侥幸心理",
              "usage": "含贬义，指不想努力而希望获得成功",
              "synonyms": ["坐享其成", "不劳而获"],
              "antonyms": ["脚踏实地", "努力奋斗"],
              "example_sentences": ["学习要脚踏实地，不能守株待兔"]
            }
          ],
          "explanation": {
            "summary": "比喻不主动努力，存侥幸心理希望意外收获",
            "content": "守株待兔出自《韩非子》，讲述农夫因一次偶然收获而放弃努力的故事，告诫人们不能存侥幸心理。",
            "key_points": [
              {"title": "典故出处", "content": "《韩非子·五蠹》寓言故事", "importance": "高"},
              {"title": "寓意", "content": "不能存侥幸心理，要主动努力", "importance": "高"}
            ],
            "examples": [{"text": "学习要脚踏实地，不能守株待兔", "note": "造句示例", "type": "应用"}],
            "common_mistakes": [{"mistake": "用于褒义", "correction": "含贬义，指不努力", "explanation": "注意感情色彩"}],
            "exam_analysis": [{"name": "成语解释", "frequency": "高频", "question_types": ["填空题"]}]
          }
        }
      ]
    }
  ]
}
```

## content_items专属字段
- idiom: 成语
- pinyin: 拼音
- source: 出处
- source_author: 作者
- source_dynasty: 朝代
- story: 典故故事
- meaning: 释义
- usage: 用法
- synonyms: 近义词数组
- antonyms: 反义词数组
- example_sentences: 造句数组

## 编码规则
成语故事：ZH-CY-{序号}

## 请处理以下成语故事内容：
{成语故事内容}"""
    },
    
    # -------- 古文经典 --------
    {
        "name": "古文经典阅读",
        "category": "reading_guwen",
        "description": "古文经典阅读，含三字经、百家姓、弟子规、论语等蒙学经典",
        "is_default": False,
        "prompt_content": """你是中小学古文经典教学专家，请分析古文经典内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取经典原文、释义、文化内涵
2. 分析经典的教育意义和现代价值
3. 生成适合学生理解的详细讲解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {"name": "古文经典", "subject": "ZH"},
  "chapters": [
    {
      "chapter_code": "GW",
      "title": "古文经典",
      "knowledge_points": [
        {
          "code": "ZH-SZJ-001",
          "name": "三字经（节选）",
          "category": "古文经典",
          "difficulty": 2,
          "description": "中国传统蒙学经典，三字一句，朗朗上口",
          "keywords": ["三字经", "蒙学", "传统文化"],
          "is_core": true,
          "content_items": [
            {
              "title": "三字经",
              "author": "相传为王应麟",
              "dynasty": "南宋",
              "type": "蒙学经典",
              "original_text": "人之初，性本善。性相近，习相远。",
              "translation": "人生下来的时候都是好的，只是由于成长过程中，后天的学习环境不一样，性情也就有了好与坏的差别。",
              "annotation": [
                {"phrase": "人之初", "meaning": "人生下来的时候"},
                {"phrase": "性本善", "meaning": "本性都是善良的"}
              ],
              "moral": "强调教育的重要性，人的品性受后天环境影响",
              "related_knowledge": ["性善论", "后天教育"]
            }
          ],
          "explanation": {
            "summary": "中国传统蒙学经典，三字一句，教育意义深远",
            "content": "三字经是中国传统蒙学读物，内容涵盖历史、天文、地理、道德等，以三字一句的形式，朗朗上口，便于记忆。",
            "key_points": [
              {"title": "文学特色", "content": "三字一句，押韵对仗", "importance": "高"},
              {"title": "教育意义", "content": "强调后天教育和学习的重要性", "importance": "高"}
            ],
            "examples": [{"text": "人之初，性本善", "note": "开篇名句", "type": "经典"}],
            "common_mistakes": [{"mistake": "只背诵不理解", "correction": "要理解其中道理", "explanation": "重在领会精神"}],
            "exam_analysis": [{"name": "原文默写", "frequency": "高频", "question_types": ["填空题"]}]
          }
        }
      ]
    }
  ]
}
```

## content_items专属字段
- title: 经典名称
- author: 作者
- dynasty: 朝代
- type: 类型（蒙学/儒家经典）
- original_text: 原文
- translation: 译文
- annotation: 注释数组 [{phrase, meaning}]
- moral: 寓意/道理
- related_knowledge: 相关知识数组

## 经典分类
- 蒙学经典：三字经、百家姓、弟子规、千字文
- 儒家经典：论语、孟子、大学、中庸节选

## 编码规则
三字经：ZH-SZJ-{序号}，百家姓：ZH-BJX-{序号}，弟子规：ZH-DZG-{序号}，论语：ZH-LY-{序号}

## 请处理以下古文经典内容：
{古文经典内容}"""
    },
    
    # -------- 历史阅读 --------
    {
        "name": "历史故事阅读",
        "category": "reading_lishi",
        "description": "历史故事阅读，含古代史、近代史、世界史等历史读物",
        "is_default": False,
        "prompt_content": """你是中小学历史阅读教学专家，请分析历史读物内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取历史事件的时间、地点、人物、经过、影响
2. 分析历史事件的背景和意义
3. 生成适合学生理解的详细讲解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {"name": "历史故事", "subject": "ZH"},
  "chapters": [
    {
      "chapter_code": "LS",
      "title": "历史故事",
      "knowledge_points": [
        {
          "code": "ZH-LS-001",
          "name": "赤壁之战",
          "category": "历史阅读",
          "difficulty": 3,
          "description": "三国时期孙刘联军以少胜多击败曹操的著名战役",
          "keywords": ["赤壁之战", "三国", "周瑜"],
          "is_core": true,
          "content_items": [
            {
              "title": "赤壁之战",
              "era": "东汉末年",
              "year": "公元208年",
              "location": "湖北赤壁",
              "key_figures": ["曹操", "周瑜", "诸葛亮"],
              "key_tactics": ["火攻", "借东风", "苦肉计"],
              "result": "孙刘联军胜利",
              "historical_significance": "奠定三国鼎立格局"
            }
          ],
          "explanation": {
            "summary": "三国时期孙刘联军火烧赤壁大败曹操的经典战役",
            "content": "赤壁之战是中国历史上著名的以少胜多的战役，奠定了三国鼎立的格局。",
            "key_points": [
              {"title": "战争背景", "content": "曹操统一北方后南下", "importance": "高"},
              {"title": "经典战术", "content": "火攻、借东风、苦肉计", "importance": "高"},
              {"title": "历史意义", "content": "奠定三国鼎立格局", "importance": "高"}
            ],
            "examples": [{"text": "万事俱备，只欠东风", "note": "成语典故", "type": "典故"}],
            "common_mistakes": [{"mistake": "认为是诸葛亮一人功劳", "correction": "周瑜是实际指挥者", "explanation": "要客观认识历史"}],
            "exam_analysis": [{"name": "历史事件", "frequency": "高频", "question_types": ["分析题"]}]
          }
        }
      ]
    }
  ]
}
```

## 编码规则
历史阅读：ZH-LS-{序号}

## 请处理以下历史故事内容：
{历史内容}"""
    },
    
    # -------- 科学阅读 --------
    {
        "name": "科学故事阅读",
        "category": "reading_kexue",
        "description": "科学故事阅读，含科学家故事、科技发展、科学原理等",
        "is_default": False,
        "prompt_content": """你是中小学科学阅读教学专家，请分析科学读物内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取科学概念、原理、应用等知识点
2. 关联科学家故事和科学史
3. 生成适合学生理解的详细讲解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {"name": "科学故事", "subject": "ZH"},
  "chapters": [
    {
      "chapter_code": "KX",
      "title": "科学故事",
      "knowledge_points": [
        {
          "code": "ZH-KX-001",
          "name": "牛顿与万有引力",
          "category": "科学阅读",
          "difficulty": 3,
          "description": "牛顿发现万有引力定律的科学故事",
          "keywords": ["牛顿", "万有引力", "苹果"],
          "is_core": true,
          "content_items": [
            {
              "title": "万有引力定律",
              "field": "物理学",
              "scientist": {"name": "牛顿", "nationality": "英国", "lifespan": "1643-1727"},
              "discovery_year": "1687",
              "core_concept": "任何两个物体之间都存在相互吸引的力",
              "applications": ["天体运动", "人造卫星", "潮汐现象"],
              "related_stories": ["苹果落地的启发"]
            }
          ],
          "explanation": {
            "summary": "牛顿从苹果落地发现万有引力，揭示了天体运动的奥秘",
            "content": "牛顿是伟大的物理学家，从苹果落地思考，最终发现万有引力定律，解释了行星运动。",
            "key_points": [
              {"title": "核心概念", "content": "万物之间都有引力", "importance": "高"},
              {"title": "科学方法", "content": "观察→假设→推导→验证", "importance": "高"}
            ],
            "examples": [{"text": "苹果为什么落地？因为有引力", "note": "从日常发现科学", "type": "故事"}],
            "common_mistakes": [{"mistake": "认为引力只在地球存在", "correction": "宇宙万物都有引力", "explanation": "引力是普遍存在的"}],
            "exam_analysis": [{"name": "科学概念", "frequency": "高频", "question_types": ["选择题"]}]
          }
        }
      ]
    }
  ]
}
```

## 编码规则
科学阅读：ZH-KX-{序号}

## 请处理以下科学故事内容：
{科学内容}"""
    },
    
    # -------- 文学阅读 --------
    {
        "name": "文学名著阅读",
        "category": "reading_wenxue",
        "description": "文学名著阅读，含童话寓言、儿童文学、冒险小说等",
        "is_default": False,
        "prompt_content": """你是中小学文学阅读教学专家，请分析文学作品内容，提取知识点并生成完整讲解。

## 任务要求
1. 提取文学作品的基本信息、人物形象、主题思想
2. 分析写作手法、艺术特色
3. 生成适合学生理解的详细讲解

## 输出JSON格式（严格按此格式，不要有多余文字）

```json
{
  "textbook": {"name": "文学名著", "subject": "ZH"},
  "chapters": [
    {
      "chapter_code": "WX",
      "title": "文学名著",
      "knowledge_points": [
        {
          "code": "ZH-WX-001",
          "name": "《鲁滨逊漂流记》阅读",
          "category": "文学阅读",
          "difficulty": 3,
          "description": "笛福创作的冒险小说，讲述鲁滨逊荒岛求生的故事",
          "keywords": ["鲁滨逊", "荒岛求生", "冒险"],
          "is_core": true,
          "content_items": [
            {
              "title": "鲁滨逊漂流记",
              "author": "丹尼尔·笛福",
              "author_nationality": "英国",
              "publish_year": "1719",
              "genre": "冒险小说",
              "protagonist": "鲁滨逊",
              "main_plot": "鲁滨逊因海难流落荒岛，独自生活28年，最终获救",
              "characters": [{"name": "鲁滨逊", "description": "坚强、乐观、勤劳"}, {"name": "星期五", "description": "被救的土著人"}],
              "themes": ["生存意志", "人与自然", "开拓精神"]
            }
          ],
          "explanation": {
            "summary": "鲁滨逊荒岛求生28年的冒险故事，展现人类顽强的生存意志",
            "content": "《鲁滨逊漂流记》歌颂了人类不屈不挠的精神，是冒险小说的经典之作。",
            "key_points": [
              {"title": "人物形象", "content": "鲁滨逊：坚强、乐观、勤劳", "importance": "高"},
              {"title": "主题思想", "content": "歌颂顽强的生存意志", "importance": "高"}
            ],
            "examples": [{"text": "害怕危险的心理比危险本身还要可怕一万倍", "note": "经典语录", "type": "名言"}],
            "common_mistakes": [{"mistake": "只看情节不顾主题", "correction": "要理解生存精神", "explanation": "作品不仅是冒险故事"}],
            "exam_analysis": [{"name": "人物分析", "frequency": "高频", "question_types": ["分析题"]}]
          }
        }
      ]
    }
  ]
}
```

## 编码规则
文学阅读：ZH-WX-{序号}

## 请处理以下文学名著内容：
{文学内容}"""
    },
    
    # ============================================================
    # 其他模板
    # ============================================================
    {
        "name": "考点细化提取",
        "category": "exam_point",
        "description": "对已有知识点进行考点细化分析",
        "is_default": False,
        "prompt_content": """你是考试命题专家，请分析知识点，提取详细的考点信息。

## 知识点信息
- 知识点名称：{知识点名称}
- 知识点描述：{知识点描述}
- 学科：{学科}

## 输出JSON格式

```json
{
  "knowledge_point_code": "知识点编码",
  "knowledge_point_name": "知识点名称",
  "exam_points": [
    {
      "name": "考点名称",
      "description": "考点详细描述",
      "exam_types": ["期中", "期末"],
      "question_types": ["选择题", "填空题"],
      "difficulty": 3,
      "frequency": 4,
      "example_description": "典型考法描述"
    }
  ]
}
```"""
    },
]


async def init_prompt_templates():
    """初始化默认提示词模板"""
    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(select(PromptTemplate.name))
            existing_names = [row[0] for row in result.fetchall()]
            
            added_count = 0
            for prompt_data in DEFAULT_PROMPTS:
                if prompt_data["name"] not in existing_names:
                    prompt = PromptTemplate(**prompt_data)
                    db.add(prompt)
                    added_count += 1
                    print(f"  + 添加模板: {prompt_data['name']}")
            
            if added_count == 0:
                print("所有模板已存在，无需更新")
            else:
                await db.commit()
                print(f"成功添加 {added_count} 个新提示词模板")
                
        except Exception as e:
            print(f"初始化提示词模板失败: {e}")
            await db.rollback()


if __name__ == "__main__":
    asyncio.run(init_prompt_templates())
