<template>
  <el-drawer
    v-model="visible"
    :title="knowledgePoint?.name || '知识点详情'"
    direction="rtl"
    size="50%"
    @close="handleClose"
  >
    <div class="detail-drawer" v-loading="loading">
      <!-- 基本信息卡片 -->
      <el-card shadow="never" class="info-card">
        <template #header>
          <div class="card-header">
            <span>基本信息</span>
            <el-tag :type="getDifficultyType(explanation?.difficulty_level)" size="small">
              {{ explanation?.difficulty_level || '基础' }}
            </el-tag>
          </div>
        </template>
        <el-descriptions :column="2" border size="small">
          <el-descriptions-item label="学科">
            {{ getSubjectLabel(knowledgePoint?.subject) }}
          </el-descriptions-item>
          <el-descriptions-item label="维度">
            {{ knowledgePoint?.dimension || '-' }}
          </el-descriptions-item>
          <el-descriptions-item label="教材">
            {{ knowledgePoint?.curriculum || '-' }}
          </el-descriptions-item>
          <el-descriptions-item label="级别">
            {{ knowledgePoint?.level || '-' }}
          </el-descriptions-item>
          <el-descriptions-item label="编码" :span="2">
            <code>{{ knowledgePoint?.code || '-' }}</code>
          </el-descriptions-item>
          <el-descriptions-item label="描述" :span="2">
            {{ knowledgePoint?.description || '-' }}
          </el-descriptions-item>
        </el-descriptions>
      </el-card>

      <!-- 内容项卡片 -->
      <el-card v-if="knowledgePoint?.content_items?.length" shadow="never" class="content-items-card">
        <template #header>
          <div class="card-header">
            <span>具体内容</span>
            <el-tag size="small">{{ knowledgePoint.content_items.length }} 项</el-tag>
          </div>
        </template>
        
        <!-- 字词类内容展示 -->
        <div v-if="hasTextItems" class="content-items-list">
          <div 
            v-for="(item, index) in knowledgePoint.content_items" 
            :key="index"
            class="content-item text-item"
          >
            <div class="item-main">
              <span class="item-text">{{ item.text }}</span>
              <el-tag v-if="item.type" size="small" type="info">{{ item.type }}</el-tag>
            </div>
            <div v-if="item.meaning" class="item-meaning">{{ item.meaning }}</div>
          </div>
        </div>
        
        <!-- 古诗类内容展示 -->
        <div v-else-if="hasPoemItems" class="content-items-list poem-list">
          <div 
            v-for="(item, index) in knowledgePoint.content_items" 
            :key="index"
            class="content-item poem-item"
          >
            <div class="poem-header">
              <span class="poem-title">{{ item.title }}</span>
              <span v-if="item.author" class="poem-author">{{ item.author }}</span>
            </div>
            <div v-if="item.content" class="poem-content">{{ item.content }}</div>
            <div v-if="item.requirements?.length" class="poem-requirements">
              <el-tag 
                v-for="req in item.requirements" 
                :key="req" 
                size="small" 
                type="success"
              >{{ req }}</el-tag>
            </div>
          </div>
        </div>
        
        <!-- 语法/句型类内容展示 -->
        <div v-else-if="hasPatternItems" class="content-items-list pattern-list">
          <div 
            v-for="(item, index) in knowledgePoint.content_items" 
            :key="index"
            class="content-item pattern-item"
          >
            <div class="pattern-main">
              <code class="pattern-code">{{ item.pattern }}</code>
              <span v-if="item.usage" class="pattern-usage">{{ item.usage }}</span>
            </div>
            <div v-if="item.examples?.length" class="pattern-examples">
              <div v-for="(ex, i) in item.examples" :key="i" class="example-sentence">
                {{ ex }}
              </div>
            </div>
          </div>
        </div>
        
        <!-- 故事类内容展示（四大名著低幼版） -->
        <div v-else-if="hasStoryItems" class="content-items-list story-list">
          <div 
            v-for="(item, index) in knowledgePoint.content_items" 
            :key="index"
            class="content-item story-item"
          >
            <!-- 故事标题 -->
            <div class="story-header" v-if="item.story_title">
              <h4 class="story-title">{{ item.story_title }}</h4>
              <el-tag v-if="item.book" size="small" type="primary">{{ item.book }}</el-tag>
            </div>
            
            <!-- 人物列表 -->
            <div class="story-section" v-if="item.characters?.length">
              <h5>👥 人物</h5>
              <div class="character-list">
                <div v-for="(char, i) in item.characters" :key="i" class="character-item">
                  <span class="char-name">{{ char.name }}</span>
                  <span class="char-identity">{{ char.identity }}</span>
                  <el-tag size="small" type="info">{{ char.trait }}</el-tag>
                </div>
              </div>
            </div>
            
            <!-- 时间线 -->
            <div class="story-section" v-if="item.timeline?.length">
              <h5>📅 时间线</h5>
              <div class="timeline-list">
                <div v-for="(tl, i) in item.timeline" :key="i" class="timeline-item">
                  <span class="tl-order">{{ tl.order }}</span>
                  <span class="tl-stage">{{ tl.stage }}</span>
                  <span class="tl-event">{{ tl.event }}</span>
                </div>
              </div>
            </div>
            
            <!-- 故事内容 -->
            <div class="story-section" v-if="item.story_content">
              <h5>📖 故事内容</h5>
              <div class="story-content">{{ item.story_content }}</div>
            </div>
            
            <!-- 关键事件 -->
            <div class="story-section" v-if="item.key_events?.length">
              <h5>🔑 关键事件</h5>
              <ul class="key-events-list">
                <li v-for="(event, i) in item.key_events" :key="i">{{ event }}</li>
              </ul>
            </div>
            
            <!-- 趣味题目 -->
            <div class="story-section fun-questions" v-if="item.fun_questions?.length">
              <h5>🎮 趣味题目</h5>
              <div class="questions-list">
                <div v-for="(q, i) in item.fun_questions" :key="i" class="question-item">
                  <div class="q-header">
                    <span class="q-number">第{{ i + 1 }}题</span>
                    <el-tag :type="getQuestionTypeTag(q.type)" size="small">
                      {{ getQuestionTypeLabel(q.type) }}
                    </el-tag>
                  </div>
                  <div class="q-content">{{ q.question }}</div>
                  
                  <!-- 选择题选项 -->
                  <div v-if="q.type === 'choice' && q.options?.length" class="q-options">
                    <div v-for="(opt, oi) in q.options" :key="oi" class="option-item">
                      {{ String.fromCharCode(65 + oi) }}. {{ opt }}
                    </div>
                  </div>
                  
                  <!-- 填空题提示 -->
                  <div v-if="q.type === 'fill_blank' && q.hint" class="q-hint">
                    💡 提示：{{ q.hint }}
                  </div>
                  
                  <!-- 答案 -->
                  <div class="q-answer">
                    <span class="answer-label">正确答案：</span>
                    <span class="answer-value">
                      {{ q.type === 'judgment' ? (q.answer ? '✓ 正确' : '✗ 错误') : q.answer }}
                    </span>
                  </div>
                  
                  <!-- 解释 -->
                  <div v-if="q.explanation" class="q-explanation">
                    📝 {{ q.explanation }}
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
        
        <!-- 通用展示 -->
        <div v-else class="content-items-list generic-list">
          <div 
            v-for="(item, index) in knowledgePoint.content_items" 
            :key="index"
            class="content-item generic-item"
          >
            <template v-for="(value, key) in item" :key="key">
              <div v-if="value && key !== 'id'" class="generic-field">
                <span class="field-label">{{ getFieldLabel(key as string) }}:</span>
                <span class="field-value">{{ formatValue(value) }}</span>
              </div>
            </template>
          </div>
        </div>
      </el-card>

      <!-- 讲解内容卡片 -->
      <el-card shadow="never" class="explanation-card">
        <template #header>
          <div class="card-header">
            <span>讲解内容</span>
            <div class="header-actions">
              <el-button
                v-if="!explanation"
                type="primary"
                size="small"
                @click="handleGenerateExplanation"
                :loading="generating"
              >
                <el-icon><MagicStick /></el-icon>
                AI生成讲解
              </el-button>
              <template v-else>
                <el-dropdown @command="handleOptimize" :loading="optimizing">
                  <el-button type="success" size="small">
                    <el-icon><MagicStick /></el-icon>
                    AI优化
                    <el-icon class="el-icon--right"><ArrowDown /></el-icon>
                  </el-button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="enhance">
                        <div class="optimize-option">
                          <span class="title">补充增强</span>
                          <span class="desc">保留原内容，补充缺失部分</span>
                        </div>
                      </el-dropdown-item>
                      <el-dropdown-item command="rewrite">
                        <div class="optimize-option">
                          <span class="title">重新生成</span>
                          <span class="desc">用AI重新编写讲解内容</span>
                        </div>
                      </el-dropdown-item>
                      <el-dropdown-item command="expand">
                        <div class="optimize-option">
                          <span class="title">扩展内容</span>
                          <span class="desc">增加更多示例和教学建议</span>
                        </div>
                      </el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
                <el-dropdown @command="handleExport" class="export-dropdown">
                  <el-button type="info" size="small">
                    <el-icon><Download /></el-icon>
                    导出
                    <el-icon class="el-icon--right"><ArrowDown /></el-icon>
                  </el-button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="word">
                        <div class="optimize-option">
                          <span class="title">📄 导出 Word</span>
                          <span class="desc">下载 .docx 文件</span>
                        </div>
                      </el-dropdown-item>
                      <el-dropdown-item command="pdf">
                        <div class="optimize-option">
                          <span class="title">📑 导出 PDF</span>
                          <span class="desc">下载 .pdf 文件</span>
                        </div>
                      </el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
                <el-button
                  type="primary"
                  size="small"
                  @click="handleEditExplanation"
                >
                  <el-icon><Edit /></el-icon>
                  编辑讲解
                </el-button>
              </template>
            </div>
          </div>
        </template>

        <template v-if="explanation">
          <!-- 概要 -->
          <div class="section" v-if="explanation.summary">
            <h4>概要</h4>
            <p class="summary">{{ explanation.summary }}</p>
          </div>

          <!-- 主要内容 -->
          <div class="section" v-if="explanation.content">
            <h4>主要内容</h4>
            <!-- 讲解正文一半 HTML 一半 markdown，直接 marked 会把标签和星号原样摆出来，
                 和学生端知识讲解页走同一套分节阅读器 -->
            <SectionReader :sections="contentSections" variant="explanation" />
          </div>

          <!-- 要点总结 -->
          <div class="section" v-if="explanation.key_points?.length">
            <h4>📌 要点总结</h4>
            <div class="key-points">
              <div
                v-for="(kp, index) in explanation.key_points"
                :key="index"
                class="key-point-item"
              >
                <!-- 要点里 title 和 content 相同的占大半，两个都摆就只剩重复；重要度标签一律摆在正文左侧 -->
                <el-tag class="kp-imp" :type="getImportanceType(kp.importance)" size="small">
                  {{ kp.importance || '中' }}
                </el-tag>
                <div class="kp-body">
                  <div v-if="kp.title && kp.title !== kp.content" class="kp-title">{{ kp.title }}</div>
                  <p class="kp-content">{{ kp.content || kp.title }}</p>
                </div>
              </div>
            </div>
          </div>

          <!-- 示例演示 -->
          <div class="section" v-if="explanation.examples?.length">
            <h4>💡 示例演示</h4>
            <div class="examples">
              <div
                v-for="(ex, index) in explanation.examples"
                :key="index"
                class="example-item"
                :class="ex.type"
              >
                <div class="example-text">{{ ex.text }}</div>
                <div class="example-note" v-if="ex.note">{{ ex.note }}</div>
              </div>
            </div>
          </div>

          <!-- 常见错误 -->
          <div class="section" v-if="explanation.common_mistakes?.length">
            <h4>⚠️ 常见错误</h4>
            <div class="mistakes">
              <div
                v-for="(m, index) in explanation.common_mistakes"
                :key="index"
                class="mistake-item"
              >
                <div class="mistake-row">
                  <span class="label">错误：</span>
                  <span class="mistake-text">{{ m.mistake }}</span>
                </div>
                <div class="mistake-row correct">
                  <span class="label">正确：</span>
                  <span class="correct-text">{{ m.correction }}</span>
                </div>
                <div class="mistake-explanation" v-if="m.explanation">
                  {{ m.explanation }}
                </div>
              </div>
            </div>
          </div>

          <!-- 考点分析 -->
          <div class="section" v-if="explanation.exam_analysis?.length">
            <h4>🎯 考点分析</h4>
            <div class="exam-analysis">
              <div
                v-for="(ea, index) in explanation.exam_analysis"
                :key="index"
                class="exam-item"
              >
                <div class="exam-header">
                  <span class="exam-name">{{ ea.name }}</span>
                  <el-tag :type="getFrequencyType(ea.frequency)" size="small">
                    {{ ea.frequency || '中频' }}
                  </el-tag>
                </div>
                <div class="exam-types" v-if="ea.question_types?.length">
                  题型：{{ ea.question_types.join('、') }}
                </div>
                <div class="exam-tips" v-if="ea.tips">{{ ea.tips }}</div>
              </div>
            </div>
          </div>

          <!-- 学习时长 -->
          <div class="meta-info">
            <el-tag type="info" size="small">
              预计学习时长：{{ explanation.estimated_time }} 分钟
            </el-tag>
            <el-tag type="info" size="small" v-if="explanation.ai_generated">
              AI 生成
            </el-tag>
          </div>
        </template>

        <template v-else>
          <el-empty description="暂无讲解内容">
            <el-button type="primary" @click="handleGenerateExplanation" :loading="generating">
              AI生成讲解
            </el-button>
          </el-empty>
        </template>
      </el-card>
    </div>
  </el-drawer>
</template>

<script setup lang="ts">
import { ref, watch, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { MagicStick, Edit, ArrowDown, Download } from '@element-plus/icons-vue'
import { explanationsApi, type Explanation, type KnowledgePointBrief } from '@/api/explanations'
import SectionReader from '@/components/common/SectionReader.vue'
import { explainSections, outlineOf, escapeHtml, type OutlineNode } from '@/components/common/sectionParser'

const props = defineProps<{
  modelValue: boolean
  knowledgePoint: KnowledgePointBrief | null
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void
  (e: 'updated'): void
  (e: 'edit', knowledgePoint: KnowledgePointBrief): void
}>()

const visible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val),
})

const loading = ref(false)
const generating = ref(false)
const optimizing = ref(false)
const explanation = ref<Explanation | null>(null)

// 讲解正文先分节，再交给共用阅读器（和学生端知识讲解页同一套规则）
const contentSections = computed(() => explainSections(explanation.value?.content || ''))

/**
 * PDF 的「主要内容」与屏幕共用 outlineOf。
 * 正文一半 HTML 一半 markdown，早前按行塞进 <p> 会把 <div> 标签和 ** 一起印到纸上。
 */
function outlineHtml(content: string): string {
  const row = (cells: string[], tag = 'td') => `<tr>${cells.map((c) => `<${tag}>${c}</${tag}>`).join('')}</tr>`
  return outlineOf(content)
    .map((n: OutlineNode) => {
      if (n.t === 'head') return `<h3 class="ex-head">${escapeHtml(n.text)}</h3>`
      if (n.t === 'sub') return `<h4 class="ex-sub">${escapeHtml(n.text)}</h4>`
      if (n.t === 'pairs')
        return `<table class="ex-pairs">${n.rows
          .map((r) => row([escapeHtml(r.en), `${escapeHtml(r.zh)}${r.note ? ` <i>（${escapeHtml(r.note)}）</i>` : ''}`]))
          .join('')}</table>`
      if (n.t === 'steps')
        return `<ol class="ex-steps">${n.items.map((x) => `<li>${escapeHtml(x.replace(/^\d+\.\s*/, ''))}</li>`).join('')}</ol>`
      if (n.t === 'chant') return `<div class="ex-chant">${n.lines.map(escapeHtml).join('<br>')}</div>`
      if (n.t === 'mm')
        return n.items
          .map(
            (m) =>
              `<div class="ex-mm"><div class="wrong">✗ ${escapeHtml(m.wrong)}</div>` +
              `<div class="right">✓ ${escapeHtml(m.right)}</div>` +
              `${m.why ? `<div class="why">${escapeHtml(m.why)}</div>` : ''}</div>`
          )
          .join('')
      if (n.t === 'table')
        return `<table class="ex-table">${n.head.length ? row(n.head.map(escapeHtml), 'th') : ''}${n.rows
          .map((r) => row(r.map(escapeHtml)))
          .join('')}</table>`
      return `<p${n.text.charAt(0) === '•' ? ' class="ex-li"' : ''}>${escapeHtml(n.text)}</p>`
    })
    .join('')
}

// 抽屉开着直接换下一个知识点时也要重新拉讲解（只看 modelValue 会留着上一个知识点的内容）
watch([() => props.modelValue, () => props.knowledgePoint?.id], async ([open]) => {
  if (open && props.knowledgePoint) {
    await loadExplanation()
  }
})

async function loadExplanation() {
  if (!props.knowledgePoint) return
  
  loading.value = true
  try {
    explanation.value = await explanationsApi.getByKnowledgePointId(props.knowledgePoint.id)
  } catch (error: any) {
    if (error.response?.status !== 404) {
      console.error('加载讲解失败:', error)
    }
    explanation.value = null
  } finally {
    loading.value = false
  }
}

async function handleGenerateExplanation() {
  if (!props.knowledgePoint) return
  
  generating.value = true
  try {
    const results = await explanationsApi.aiGenerate({
      knowledge_point_ids: [props.knowledgePoint.id],
      mode: 'complete',
      style: 'standard',
    })
    
    if (results[0]?.success) {
      explanation.value = results[0].explanation || null
      ElMessage.success('讲解生成成功')
      emit('updated')
    } else {
      ElMessage.error(results[0]?.message || '生成失败')
    }
  } catch (error) {
    console.error('生成讲解失败:', error)
    ElMessage.error('生成讲解失败')
  } finally {
    generating.value = false
  }
}

async function handleOptimize(mode: 'enhance' | 'rewrite' | 'expand') {
  if (!props.knowledgePoint) return
  
  optimizing.value = true
  try {
    const result = await explanationsApi.aiOptimize(props.knowledgePoint.id, mode)
    
    if (result.success) {
      explanation.value = result.explanation
      const modeNames = {
        enhance: '补充增强',
        rewrite: '重新生成',
        expand: '扩展内容'
      }
      ElMessage.success(`${modeNames[mode]}成功`)
      emit('updated')
    } else {
      ElMessage.error(result.message || '优化失败')
    }
  } catch (error) {
    console.error('优化讲解失败:', error)
    ElMessage.error('优化讲解失败')
  } finally {
    optimizing.value = false
  }
}

function handleEditExplanation() {
  if (props.knowledgePoint) {
    emit('edit', props.knowledgePoint)
  }
}

// 导出功能
async function handleExport(format: 'word' | 'pdf') {
  if (!props.knowledgePoint || !explanation.value) {
    ElMessage.warning('暂无讲解内容可导出')
    return
  }
  
  try {
    ElMessage.info('正在生成文档，请稍候...')
    
    if (format === 'word') {
      await exportToWord()
    } else {
      await exportToPdf()
    }
  } catch (error) {
    console.error('导出失败:', error)
    ElMessage.error('导出失败，请重试')
  }
}

// Word 导出 - 丰富排版版本
async function exportToWord() {
  const { 
    Document, Packer, Paragraph, TextRun, 
    Table, TableRow, TableCell, WidthType, AlignmentType,
    BorderStyle, VerticalAlign, Header, Footer, PageNumber,
    PageBreak, ShadingType
  } = await import('docx')
  
  const kp = props.knowledgePoint!
  const exp = explanation.value!
  const now = new Date()
  const dateStr = `${now.getFullYear()}年${now.getMonth() + 1}月${now.getDate()}日`
  
  // 辅助函数：安全获取数组
  const safeArray = <T>(arr: T[] | undefined): T[] => arr || []
  
  // 构建文档内容
  const children: any[] = []
  
  // ========== 封面页 ==========
  // 增加顶部空白
  for (let i = 0; i < 3; i++) {
    children.push(new Paragraph({ text: '', spacing: { after: 300 } }))
  }
  
  // 封面标题背景框
  const coverTable = new Table({
    width: { size: 100, type: WidthType.PERCENTAGE },
    rows: [
      new TableRow({
        children: [
          new TableCell({
            children: [
              new Paragraph({ text: '', spacing: { after: 200 } }),
              new Paragraph({
                children: [new TextRun({ text: '知识点讲解', size: 56, bold: true, color: 'FFFFFF' })],
                alignment: AlignmentType.CENTER,
                spacing: { after: 300 }
              }),
              new Paragraph({
                children: [new TextRun({ text: kp.name, size: 40, bold: true, color: 'FFFFFF' })],
                alignment: AlignmentType.CENTER,
                spacing: { after: 400 }
              }),
              new Paragraph({
                children: [
                  new TextRun({ text: `教材：${kp.curriculum || '通用教材'}`, size: 22, color: 'E0E0E0' }),
                  new TextRun({ text: '    ', size: 22 }),
                  new TextRun({ text: `级别：${kp.level || '-'}`, size: 22, color: 'E0E0E0' }),
                  new TextRun({ text: '    ', size: 22 }),
                  new TextRun({ text: `编码：${kp.code || '-'}`, size: 22, color: 'E0E0E0' })
                ],
                alignment: AlignmentType.CENTER,
                spacing: { after: 300 }
              }),
              new Paragraph({
                children: [new TextRun({ text: `生成日期：${dateStr}`, size: 20, color: 'B0B0B0' })],
                alignment: AlignmentType.CENTER
              }),
              new Paragraph({ text: '', spacing: { after: 200 } })
            ],
            shading: { fill: '409EFF', type: ShadingType.CLEAR, color: '409EFF' },
            borders: {
              top: { style: BorderStyle.NONE },
              bottom: { style: BorderStyle.NONE },
              left: { style: BorderStyle.NONE },
              right: { style: BorderStyle.NONE }
            }
          })
        ]
      })
    ]
  })
  children.push(coverTable)
  
  // 分页
  children.push(new Paragraph({ children: [new PageBreak()] }))
  
  // ========== 目录页 ==========
  children.push(new Paragraph({
    children: [new TextRun({ text: '目 录', size: 36, bold: true, color: '303133' })],
    alignment: AlignmentType.CENTER,
    spacing: { after: 400 },
    border: { bottom: { color: '409EFF', size: 12, style: BorderStyle.SINGLE } }
  }))
  
  const tocItems = [
    { num: '一', title: '基本信息' },
    { num: '二', title: '概要' },
    { num: '三', title: '主要内容' },
    { num: '四', title: '要点总结' },
    { num: '五', title: '示例演示' },
    { num: '六', title: '常见错误' },
    { num: '七', title: '考点分析' },
    { num: '八', title: '学习建议' }
  ]
  
  const tocTable = new Table({
    width: { size: 80, type: WidthType.PERCENTAGE },
    alignment: AlignmentType.CENTER,
    rows: tocItems.map((item, index) => new TableRow({
      children: [
        new TableCell({
          children: [new Paragraph({
            children: [
              new TextRun({ text: item.num, size: 24, bold: true, color: 'FFFFFF' })
            ],
            alignment: AlignmentType.CENTER
          })],
          width: { size: 12, type: WidthType.PERCENTAGE },
          shading: { fill: '409EFF' },
          verticalAlign: VerticalAlign.CENTER,
          borders: { top: { style: BorderStyle.NONE }, bottom: { style: BorderStyle.NONE }, left: { style: BorderStyle.NONE }, right: { style: BorderStyle.NONE } }
        }),
        new TableCell({
          children: [new Paragraph({
            children: [new TextRun({ text: item.title, size: 24, color: '303133' })],
            spacing: { before: 80, after: 80 }
          })],
          width: { size: 88, type: WidthType.PERCENTAGE },
          shading: { fill: index % 2 === 0 ? 'F5F7FA' : 'FFFFFF' },
          borders: { top: { style: BorderStyle.NONE }, bottom: { style: BorderStyle.NONE }, left: { style: BorderStyle.NONE }, right: { style: BorderStyle.NONE } }
        })
      ]
    }))
  })
  children.push(tocTable)
  
  children.push(new Paragraph({ children: [new PageBreak()] }))
  
  // ========== 正文内容 ==========
  
  // 创建章节标题的辅助函数
  const createSectionTitle = (text: string) => {
    return new Table({
      width: { size: 100, type: WidthType.PERCENTAGE },
      rows: [
        new TableRow({
          children: [
            new TableCell({
              children: [new Paragraph({
                children: [new TextRun({ text, size: 28, bold: true, color: 'FFFFFF' })],
                spacing: { before: 100, after: 100 }
              })],
              shading: { fill: '409EFF' },
              borders: { top: { style: BorderStyle.NONE }, bottom: { style: BorderStyle.NONE }, left: { style: BorderStyle.NONE }, right: { style: BorderStyle.NONE } }
            })
          ]
        })
      ]
    })
  }
  
  // 一、基本信息
  children.push(createSectionTitle('一、基本信息'))
  children.push(new Paragraph({ text: '', spacing: { after: 100 } }))
  
  const infoData = [
    { label: '学科', value: getSubjectLabel(kp.subject) },
    { label: '维度', value: kp.dimension || '-' },
    { label: '教材', value: kp.curriculum || '-' },
    { label: '级别', value: kp.level || '-' },
    { label: '编码', value: kp.code || '-' },
    { label: '描述', value: kp.description || '-' },
    { label: '难度', value: exp.difficulty_level || '基础' },
    { label: '预计时长', value: `${exp.estimated_time || 5} 分钟` }
  ]
  
  const infoTable = new Table({
    width: { size: 100, type: WidthType.PERCENTAGE },
    rows: infoData.map((item, index) => new TableRow({
      children: [
        new TableCell({
          children: [new Paragraph({ 
            children: [
              new TextRun({ text: item.label, bold: true, size: 22 })
            ],
            alignment: AlignmentType.CENTER
          })],
          width: { size: 25, type: WidthType.PERCENTAGE },
          shading: { fill: index % 2 === 0 ? 'ECF5FF' : 'FFFFFF' },
          verticalAlign: VerticalAlign.CENTER,
          margins: { top: 80, bottom: 80, left: 150, right: 150 }
        }),
        new TableCell({
          children: [new Paragraph({ 
            children: [new TextRun({ text: item.value, size: 22 })],
            alignment: AlignmentType.LEFT
          })],
          width: { size: 75, type: WidthType.PERCENTAGE },
          shading: { fill: index % 2 === 0 ? 'ECF5FF' : 'FFFFFF' },
          verticalAlign: VerticalAlign.CENTER,
          margins: { top: 80, bottom: 80, left: 150, right: 150 }
        })
      ]
    }))
  })
  children.push(infoTable)
  children.push(new Paragraph({ text: '', spacing: { after: 200 } }))
  
  // 二、概要
  if (exp.summary) {
    children.push(createSectionTitle('二、概要'))
    children.push(new Paragraph({ text: '', spacing: { after: 100 } }))
    
    const summaryTable = new Table({
      width: { size: 100, type: WidthType.PERCENTAGE },
      rows: [
        new TableRow({
          children: [
            new TableCell({
              children: [new Paragraph({
                children: [new TextRun({ text: exp.summary, size: 22, color: '2E7D32' })],
                spacing: { before: 150, after: 150 }
              })],
              shading: { fill: 'E8F5E9' },
              margins: { top: 100, bottom: 100, left: 200, right: 200 }
            })
          ]
        })
      ]
    })
    children.push(summaryTable)
    children.push(new Paragraph({ text: '', spacing: { after: 200 } }))
  }
  
  // 大纲节点落成 docx 元素，版式尽量贴着屏幕上的阅读器走
  const docxCell = (
    text: string,
    o: { width?: number; bold?: boolean; fill?: string; color?: string; center?: boolean }
  ) =>
    new TableCell({
      children: [
        new Paragraph({
          children: [new TextRun({ text, size: 22, bold: !!o.bold, color: o.color || '303133' })],
          alignment: o.center ? AlignmentType.CENTER : AlignmentType.LEFT,
          spacing: { before: 60, after: 60 }
        })
      ],
      width: o.width ? { size: o.width, type: WidthType.PERCENTAGE } : undefined,
      shading: o.fill ? { fill: o.fill } : undefined,
      verticalAlign: VerticalAlign.CENTER,
      margins: { top: 80, bottom: 80, left: 150, right: 150 }
    })

  const outlineBlocks = (n: OutlineNode): any[] => {
    if (n.t === 'head') {
      return [new Paragraph({
        children: [new TextRun({ text: n.text, size: 26, bold: true, color: '1565C0' })],
        spacing: { before: 200, after: 100 },
        border: { left: { color: '409EFF', space: 8, style: BorderStyle.SINGLE, size: 24 } }
      })]
    }
    if (n.t === 'sub') {
      return [new Paragraph({
        children: [new TextRun({ text: n.text, size: 23, bold: true, color: '303133' })],
        spacing: { before: 140, after: 60 }
      })]
    }
    if (n.t === 'pairs') {
      return [
        new Table({
          width: { size: 100, type: WidthType.PERCENTAGE },
          rows: n.rows.map((r, i) => new TableRow({
            children: [
              docxCell(r.en, { width: 52, bold: true, fill: i % 2 ? 'FFFFFF' : 'F5F9FF' }),
              docxCell(`${r.zh}${r.note ? `（${r.note}）` : ''}`, { width: 48, color: '4A5568', fill: i % 2 ? 'FFFFFF' : 'F5F9FF' })
            ]
          }))
        }),
        new Paragraph({ text: '', spacing: { after: 120 } })
      ]
    }
    if (n.t === 'steps') {
      return n.items.map((x) => new Paragraph({
        children: [new TextRun({ text: x, size: 22 })],
        spacing: { after: 80, line: 340 },
        indent: { left: 300, hanging: 300 }
      }))
    }
    if (n.t === 'chant') {
      return [
        new Table({
          width: { size: 100, type: WidthType.PERCENTAGE },
          rows: [new TableRow({
            children: [new TableCell({
              children: n.lines.map((l) => new Paragraph({
                children: [new TextRun({ text: l, size: 22, bold: true, color: 'B45309' })],
                alignment: AlignmentType.CENTER,
                spacing: { before: 40, after: 40 }
              })),
              shading: { fill: 'FFF7E6' },
              margins: { top: 120, bottom: 120, left: 150, right: 150 }
            })]
          })]
        }),
        new Paragraph({ text: '', spacing: { after: 120 } })
      ]
    }
    if (n.t === 'mm') {
      return n.items.flatMap((m) => [
        new Paragraph({
          children: [new TextRun({ text: `✗ ${m.wrong}`, size: 22, color: 'C62828' })],
          spacing: { before: 80, after: 40 }
        }),
        new Paragraph({
          children: [new TextRun({ text: `✓ ${m.right}`, size: 22, bold: true, color: '2E7D32' })],
          spacing: { after: 40 }
        }),
        ...(m.why ? [new Paragraph({
          children: [new TextRun({ text: `原因：${m.why}`, size: 20, color: '666666' })],
          spacing: { after: 120 }
        })] : [])
      ])
    }
    if (n.t === 'table') {
      return [
        new Table({
          width: { size: 100, type: WidthType.PERCENTAGE },
          rows: [
            ...(n.head.length ? [new TableRow({
              tableHeader: true,
              children: n.head.map((h) => docxCell(h, { bold: true, fill: '409EFF', color: 'FFFFFF', center: true }))
            })] : []),
            ...n.rows.map((r, i) => new TableRow({
              children: r.map((c) => docxCell(c, { fill: i % 2 ? 'FFFFFF' : 'F5F7FA' }))
            }))
          ]
        }),
        new Paragraph({ text: '', spacing: { after: 120 } })
      ]
    }
    return [new Paragraph({
      children: [new TextRun({ text: n.text, size: 22 })],
      spacing: { after: 120, line: 360 },
      indent: n.text.charAt(0) === '•' ? { left: 360 } : { firstLine: 440 }
    })]
  }

  // 三、主要内容
  if (exp.content) {
    children.push(createSectionTitle('三、主要内容'))
    children.push(new Paragraph({ text: '', spacing: { after: 100 } }))

    // 正文一半 HTML 一半 markdown，按行塞进 TextRun 会把标签原样打出来；
    // 改成与屏幕同源的 outlineOf，再逐个落成 docx 元素
    outlineOf(exp.content).forEach((n) => children.push(...outlineBlocks(n)))
    children.push(new Paragraph({ text: '', spacing: { after: 200 } }))
  }
  
  // 四、要点总结
  const keyPoints = safeArray(exp.key_points)
  if (keyPoints.length) {
    children.push(createSectionTitle('四、要点总结'))
    children.push(new Paragraph({ text: '', spacing: { after: 100 } }))
    
    keyPoints.forEach((point, index) => {
      const importanceColors: Record<string, { bg: string; text: string }> = {
        '高': { bg: 'FFEBEE', text: 'C62828' },
        '中': { bg: 'FFF3E0', text: 'E65100' },
        '低': { bg: 'E8F5E9', text: '2E7D32' }
      }
      const colors = importanceColors[point.importance || '中']
      
      const kpTable = new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: [
          new TableRow({
            children: [
              new TableCell({
                children: [new Paragraph({
                  children: [new TextRun({ text: String(index + 1), bold: true, size: 22, color: 'FFFFFF' })],
                  alignment: AlignmentType.CENTER
                })],
                width: { size: 6, type: WidthType.PERCENTAGE },
                shading: { fill: '409EFF' },
                verticalAlign: VerticalAlign.CENTER,
                margins: { top: 100, bottom: 100, left: 50, right: 50 }
              }),
              new TableCell({
                children: [
                  new Paragraph({
                    children: [
                      new TextRun({ text: `【${point.importance || '中'}】`, bold: true, size: 20, color: colors.text }),
                      new TextRun({ text: ` ${point.title}`, bold: true, size: 22 })
                    ],
                    spacing: { before: 100, after: 50 }
                  }),
                  new Paragraph({
                    children: [new TextRun({ text: point.content, size: 20, color: '666666' })],
                    spacing: { after: 100 }
                  })
                ],
                width: { size: 94, type: WidthType.PERCENTAGE },
                shading: { fill: colors.bg },
                margins: { left: 150, right: 150 }
              })
            ]
          })
        ]
      })
      children.push(kpTable)
      children.push(new Paragraph({ text: '', spacing: { after: 80 } }))
    })
  }
  
  // 五、示例演示
  const examples = safeArray(exp.examples)
  if (examples.length) {
    children.push(createSectionTitle('五、示例演示'))
    children.push(new Paragraph({ text: '', spacing: { after: 100 } }))
    
    examples.forEach((ex, index) => {
      const exampleTable = new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: [
          new TableRow({
            children: [
              new TableCell({
                children: [
                  new Paragraph({
                    children: [
                      new TextRun({ text: `示例 ${index + 1}`, bold: true, size: 22, color: '409EFF' }),
                      new TextRun({ text: `  ${ex.text}`, bold: true, size: 22, color: '303133' })
                    ],
                    spacing: { before: 100, after: ex.note ? 50 : 100 }
                  }),
                  ...(ex.note ? [
                    new Paragraph({
                      children: [new TextRun({ text: `说明：${ex.note}`, size: 20, italics: true, color: '909399' })],
                      spacing: { after: 100 }
                    })
                  ] : [])
                ],
                shading: { fill: 'F5F7FA' },
                margins: { left: 150, right: 150 }
              })
            ]
          })
        ]
      })
      children.push(exampleTable)
      children.push(new Paragraph({ text: '', spacing: { after: 100 } }))
    })
  }
  
  // 六、常见错误
  const commonMistakes = safeArray(exp.common_mistakes)
  if (commonMistakes.length) {
    children.push(createSectionTitle('六、常见错误'))
    children.push(new Paragraph({ text: '', spacing: { after: 100 } }))
    
    commonMistakes.forEach((m) => {
      const mistakeTable = new Table({
        width: { size: 100, type: WidthType.PERCENTAGE },
        rows: [
          new TableRow({
            children: [
              new TableCell({
                children: [new Paragraph({
                  children: [new TextRun({ text: '错误', bold: true, size: 22, color: 'C62828' })],
                  alignment: AlignmentType.CENTER
                })],
                width: { size: 12, type: WidthType.PERCENTAGE },
                shading: { fill: 'FFEBEE' },
                verticalAlign: VerticalAlign.CENTER
              }),
              new TableCell({
                children: [new Paragraph({
                  children: [new TextRun({ text: m.mistake, size: 22 })],
                  spacing: { before: 100, after: 100 }
                })],
                width: { size: 88, type: WidthType.PERCENTAGE },
                shading: { fill: 'FFEBEE' },
                margins: { left: 150 }
              })
            ]
          }),
          new TableRow({
            children: [
              new TableCell({
                children: [new Paragraph({
                  children: [new TextRun({ text: '正确', bold: true, size: 22, color: '2E7D32' })],
                  alignment: AlignmentType.CENTER
                })],
                width: { size: 12, type: WidthType.PERCENTAGE },
                shading: { fill: 'E8F5E9' },
                verticalAlign: VerticalAlign.CENTER
              }),
              new TableCell({
                children: [new Paragraph({
                  children: [new TextRun({ text: m.correction, size: 22 })],
                  spacing: { before: 100, after: 100 }
                })],
                width: { size: 88, type: WidthType.PERCENTAGE },
                shading: { fill: 'E8F5E9' },
                margins: { left: 150 }
              })
            ]
          }),
          ...(m.explanation ? [
            new TableRow({
              children: [
                new TableCell({
                  children: [new Paragraph({
                    children: [new TextRun({ text: '解析', size: 20, color: '666666' })],
                    alignment: AlignmentType.CENTER
                  })],
                  width: { size: 12, type: WidthType.PERCENTAGE },
                  shading: { fill: 'FFF8E1' },
                  verticalAlign: VerticalAlign.CENTER
                }),
                new TableCell({
                  children: [new Paragraph({
                    children: [new TextRun({ text: m.explanation, size: 20, color: '666666' })],
                    spacing: { before: 80, after: 80 }
                  })],
                  width: { size: 88, type: WidthType.PERCENTAGE },
                  shading: { fill: 'FFF8E1' },
                  margins: { left: 150 }
                })
              ]
            })
          ] : [])
        ]
      })
      children.push(mistakeTable)
      children.push(new Paragraph({ text: '', spacing: { after: 150 } }))
    })
  }
  
  // 七、考点分析
  const examAnalysis = safeArray(exp.exam_analysis)
  if (examAnalysis.length) {
    children.push(createSectionTitle('七、考点分析'))
    children.push(new Paragraph({ text: '', spacing: { after: 100 } }))
    
    const examTable = new Table({
      width: { size: 100, type: WidthType.PERCENTAGE },
      rows: [
        new TableRow({
          children: [
            new TableCell({
              children: [new Paragraph({
                children: [new TextRun({ text: '考点名称', bold: true, size: 22, color: 'FFFFFF' })],
                alignment: AlignmentType.CENTER
              })],
              width: { size: 35, type: WidthType.PERCENTAGE },
              shading: { fill: '409EFF' },
              margins: { top: 100, bottom: 100 }
            }),
            new TableCell({
              children: [new Paragraph({
                children: [new TextRun({ text: '考查频率', bold: true, size: 22, color: 'FFFFFF' })],
                alignment: AlignmentType.CENTER
              })],
              width: { size: 20, type: WidthType.PERCENTAGE },
              shading: { fill: '409EFF' },
              margins: { top: 100, bottom: 100 }
            }),
            new TableCell({
              children: [new Paragraph({
                children: [new TextRun({ text: '常见题型', bold: true, size: 22, color: 'FFFFFF' })],
                alignment: AlignmentType.CENTER
              })],
              width: { size: 45, type: WidthType.PERCENTAGE },
              shading: { fill: '409EFF' },
              margins: { top: 100, bottom: 100 }
            })
          ]
        }),
        ...examAnalysis.map((ea, i) => {
          const freqColors: Record<string, string> = {
            '高频': 'C62828',
            '中频': 'E65100',
            '低频': '757575'
          }
          return new TableRow({
            children: [
              new TableCell({
                children: [new Paragraph({
                  children: [new TextRun({ text: ea.name, bold: true, size: 22 })],
                  alignment: AlignmentType.LEFT
                })],
                width: { size: 35, type: WidthType.PERCENTAGE },
                shading: { fill: i % 2 === 0 ? 'F5F7FA' : 'FFFFFF' },
                margins: { top: 80, bottom: 80, left: 150, right: 150 }
              }),
              new TableCell({
                children: [new Paragraph({
                  children: [new TextRun({ text: `● ${ea.frequency || '中频'}`, bold: true, size: 22, color: freqColors[ea.frequency || '中频'] })],
                  alignment: AlignmentType.CENTER
                })],
                width: { size: 20, type: WidthType.PERCENTAGE },
                shading: { fill: i % 2 === 0 ? 'F5F7FA' : 'FFFFFF' },
                margins: { top: 80, bottom: 80 }
              }),
              new TableCell({
                children: [new Paragraph({
                  children: [new TextRun({ text: ea.question_types?.join('、') || '-', size: 20 })],
                  alignment: AlignmentType.LEFT
                })],
                width: { size: 45, type: WidthType.PERCENTAGE },
                shading: { fill: i % 2 === 0 ? 'F5F7FA' : 'FFFFFF' },
                margins: { top: 80, bottom: 80, left: 150, right: 150 }
              })
            ]
          })
        })
      ]
    })
    children.push(examTable)
    children.push(new Paragraph({ text: '', spacing: { after: 200 } }))
  }
  
  // 八、学习建议
  children.push(createSectionTitle('八、学习建议'))
  children.push(new Paragraph({ text: '', spacing: { after: 100 } }))
  
  const suggestionTable = new Table({
    width: { size: 100, type: WidthType.PERCENTAGE },
    rows: [
      new TableRow({
        children: [
          new TableCell({
            children: [
              new Paragraph({
                children: [new TextRun({ text: '1. 先理解概念，再做练习', size: 22, color: '1565C0' })],
                spacing: { before: 100, after: 80 }
              }),
              new Paragraph({
                children: [new TextRun({ text: '2. 注意总结规律和方法', size: 22, color: '1565C0' })],
                spacing: { after: 80 }
              }),
              new Paragraph({
                children: [new TextRun({ text: '3. 针对常见错误加强练习', size: 22, color: '1565C0' })],
                spacing: { after: 80 }
              }),
              new Paragraph({
                children: [new TextRun({ text: '4. 定期复习巩固知识点', size: 22, color: '1565C0' })],
                spacing: { after: 100 }
              })
            ],
            shading: { fill: 'E3F2FD' },
            margins: { left: 200, right: 200 }
          })
        ]
      })
    ]
  })
  children.push(suggestionTable)
  
  // 页脚
  children.push(new Paragraph({ text: '', spacing: { before: 400 } }))
  children.push(new Paragraph({
    children: [
      new TextRun({ text: '—— 本文档由 AI学习平台 自动生成 ——', size: 18, color: 'B0B0B0' })
    ],
    alignment: AlignmentType.CENTER
  }))
  children.push(new Paragraph({
    children: [
      new TextRun({ text: `生成时间：${dateStr}`, size: 18, color: 'B0B0B0' })
    ],
    alignment: AlignmentType.CENTER
  }))
  
  // 创建文档
  const doc = new Document({
    sections: [{
      properties: {
        page: {
          margin: { top: 1134, right: 1134, bottom: 1134, left: 1134 }
        }
      },
      headers: {
        default: new Header({
          children: [new Paragraph({
            children: [new TextRun({ text: `知识点：${kp.name}`, size: 18, color: 'B0B0B0' })],
            alignment: AlignmentType.RIGHT
          })]
        })
      },
      footers: {
        default: new Footer({
          children: [new Paragraph({
            children: [
              new TextRun({ text: 'AI学习平台  ·  第 ', size: 18, color: 'B0B0B0' }),
              new TextRun({ children: [PageNumber.CURRENT], size: 18, color: 'B0B0B0' }),
              new TextRun({ text: ' 页', size: 18, color: 'B0B0B0' })
            ],
            alignment: AlignmentType.CENTER
          })]
        })
      },
      children
    }]
  })
  
  const blob = await Packer.toBlob(doc)
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `【${kp.level || '知识点'}】${kp.name}.docx`
  a.click()
  URL.revokeObjectURL(url)
  
  ElMessage.success('Word 文档导出成功')
}

// PDF 导出 - 丰富排版版本
async function exportToPdf() {
  const html2pdf = (await import('html2pdf.js')).default
  
  const kp = props.knowledgePoint!
  const exp = explanation.value!
  const now = new Date()
  const dateStr = `${now.getFullYear()}年${now.getMonth() + 1}月${now.getDate()}日`
  
  // 辅助函数：安全获取数组
  const safeArray = <T>(arr: T[] | undefined): T[] => arr || []
  
  // 构建 HTML 内容（使用表格布局确保兼容性）
  const htmlContent = `
<!DOCTYPE html>
<html>
<head>
  <meta charset="UTF-8">
  <style>
    body { font-family: 'Microsoft YaHei', 'PingFang SC', sans-serif; margin: 0; padding: 20px; }
    .cover { text-align: center; padding: 40px 20px; background-color: #4a5568; color: white; margin-bottom: 25px; }
    .cover-subtitle { font-size: 12px; letter-spacing: 3px; margin-bottom: 15px; }
    .cover-title { font-size: 28px; margin: 0 0 25px 0; font-weight: bold; }
    .cover-info { margin: 15px 0; font-size: 13px; }
    .cover-date { margin-top: 20px; font-size: 11px; opacity: 0.8; }
    .toc { background-color: #f7fafc; padding: 15px 20px; margin-bottom: 25px; border-left: 4px solid #409EFF; }
    .toc-title { font-size: 16px; margin: 0 0 10px 0; color: #333; font-weight: bold; }
    .toc-grid { font-size: 13px; color: #666; }
    .toc-grid td { padding: 4px 15px 4px 0; }
    .section { margin-bottom: 25px; }
    .section-title { font-size: 18px; color: #409EFF; border-left: 4px solid #409EFF; padding-left: 10px; margin: 0 0 15px 0; }
    .info-table { width: 100%; border-collapse: collapse; font-size: 13px; }
    .info-table td { padding: 10px 12px; border: 1px solid #e2e8f0; }
    .info-table .label { width: 25%; font-weight: bold; background-color: #f7fafc; color: #4a5568; }
    .summary-box { background-color: #c6f6d5; padding: 15px 20px; border-left: 4px solid #48bb78; font-size: 14px; line-height: 1.7; color: #276749; }
    .content-text { font-size: 13px; line-height: 1.8; color: #333; text-align: justify; }
    .content-text p { margin: 0 0 10px 0; text-indent: 2em; }
    .content-text .ex-head { font-size: 15px; color: #1565C0; border-left: 4px solid #409EFF; padding-left: 8px; margin: 18px 0 8px 0; }
    .content-text .ex-sub { font-size: 14px; color: #303133; margin: 12px 0 6px 0; }
    .content-text .ex-steps { margin: 0 0 10px 0; padding-left: 22px; }
    .content-text .ex-steps li { margin-bottom: 4px; text-indent: 0; }
    .content-text .ex-li { text-indent: 0; padding-left: 6px; }
    .content-text .ex-chant { background-color: #FFF7E6; border: 1px dashed #ED8936; border-radius: 4px; padding: 8px 12px; margin: 0 0 12px 0; font-weight: bold; color: #B45309; text-align: center; text-indent: 0; }
    .content-text .ex-mm { background-color: #FFF5F5; border-radius: 4px; padding: 8px 12px; margin: 0 0 10px 0; text-indent: 0; }
    .content-text .ex-mm .wrong { color: #C53030; }
    .content-text .ex-mm .right { color: #276749; font-weight: bold; }
    .content-text .ex-mm .why { color: #718096; font-size: 12px; }
    .content-text .ex-pairs, .content-text .ex-table { width: 100%; border-collapse: collapse; margin: 0 0 12px 0; font-size: 12px; text-indent: 0; }
    .content-text .ex-pairs td, .content-text .ex-table td, .content-text .ex-table th { border: 1px solid #e2e8f0; padding: 6px 10px; text-align: left; }
    .content-text .ex-pairs td:first-child { font-weight: bold; width: 52%; }
    .content-text .ex-table th { background-color: #409EFF; color: #fff; }
    .keypoint-item { margin-bottom: 12px; padding: 12px 15px; border-radius: 4px; }
    .keypoint-high { background-color: #fed7d7; border-left: 4px solid #f56565; }
    .keypoint-mid { background-color: #feebc8; border-left: 4px solid #ed8936; }
    .keypoint-low { background-color: #c6f6d5; border-left: 4px solid #48bb78; }
    .keypoint-header { font-weight: bold; margin-bottom: 5px; }
    .keypoint-high .keypoint-header { color: #c53030; }
    .keypoint-mid .keypoint-header { color: #c05621; }
    .keypoint-low .keypoint-header { color: #276749; }
    .keypoint-content { font-size: 13px; color: #4a5568; }
    .example-item { background-color: #f7fafc; padding: 12px 15px; margin-bottom: 10px; border-radius: 4px; }
    .example-title { font-size: 14px; margin-bottom: 5px; }
    .example-note { font-size: 12px; color: #718096; padding-left: 10px; border-left: 2px solid #cbd5e0; }
    .mistake-box { border: 1px solid #e2e8f0; margin-bottom: 12px; border-radius: 4px; overflow: hidden; }
    .mistake-row { padding: 10px 15px; }
    .mistake-error { background-color: #fed7d7; }
    .mistake-correct { background-color: #c6f6d5; }
    .mistake-explain { background-color: #f7fafc; font-size: 12px; color: #718096; }
    .exam-table { width: 100%; border-collapse: collapse; font-size: 13px; }
    .exam-table th { background-color: #409EFF; color: white; padding: 10px 12px; text-align: left; border: 1px solid #409EFF; }
    .exam-table td { padding: 10px 12px; border: 1px solid #e2e8f0; }
    .exam-table tr:nth-child(even) td { background-color: #f7fafc; }
    .freq-high { color: #f56565; font-weight: bold; }
    .freq-mid { color: #ed8936; font-weight: bold; }
    .freq-low { color: #a0aec0; font-weight: bold; }
    .suggestion-box { background-color: #bee3f8; padding: 15px 20px; border-radius: 4px; }
    .suggestion-box ul { margin: 0; padding-left: 20px; color: #2b6cb0; }
    .suggestion-box li { margin-bottom: 8px; line-height: 1.6; }
    .footer { text-align: center; padding: 15px; border-top: 1px solid #e2e8f0; color: #a0aec0; font-size: 11px; margin-top: 20px; }
    .badge { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; color: white; }
    .badge-easy { background-color: #48bb78; }
    .badge-medium { background-color: #ed8936; }
    .badge-hard { background-color: #f56565; }
    .badge-importance { padding: 1px 5px; border-radius: 3px; font-size: 10px; margin-right: 6px; }
  </style>
</head>
<body>
  <!-- 封面 -->
  <div class="cover">
    <div class="cover-subtitle">知 识 点 讲 解</div>
    <h1 class="cover-title">${kp.name}</h1>
    <div class="cover-info">
      📚 ${kp.curriculum || '通用教材'} &nbsp;&nbsp; 📖 ${kp.level || '-'} &nbsp;&nbsp; 🏷️ ${kp.code || '-'}
    </div>
    <div class="cover-date">生成日期：${dateStr}</div>
  </div>
  
  <!-- 目录 -->
  <div class="toc">
    <h2 class="toc-title">📋 目录</h2>
    <table class="toc-grid">
      <tr>
        <td>一、基本信息</td>
        <td>二、概要</td>
      </tr>
      <tr>
        <td>三、主要内容</td>
        <td>四、要点总结</td>
      </tr>
      <tr>
        <td>五、示例演示</td>
        <td>六、常见错误</td>
      </tr>
      <tr>
        <td>七、考点分析</td>
        <td>八、学习建议</td>
      </tr>
    </table>
  </div>
  
  <!-- 一、基本信息 -->
  <div class="section">
    <h2 class="section-title">一、基本信息</h2>
    <table class="info-table">
      <tr><td class="label">学科</td><td>${getSubjectLabel(kp.subject)}</td></tr>
      <tr><td class="label">维度</td><td>${kp.dimension || '-'}</td></tr>
      <tr><td class="label">教材</td><td>${kp.curriculum || '-'}</td></tr>
      <tr><td class="label">级别</td><td>${kp.level || '-'}</td></tr>
      <tr><td class="label">编码</td><td><code style="background:#e6f3ff;padding:2px 6px;border-radius:3px;color:#409EFF;">${kp.code || '-'}</code></td></tr>
      <tr><td class="label">描述</td><td>${kp.description || '-'}</td></tr>
      <tr><td class="label">难度</td><td><span class="badge badge-${exp.difficulty_level === '基础' ? 'easy' : exp.difficulty_level === '进阶' ? 'medium' : 'hard'}">${exp.difficulty_level || '基础'}</span></td></tr>
      <tr><td class="label">预计时长</td><td>⏱️ ${exp.estimated_time || 5} 分钟</td></tr>
    </table>
  </div>
  
  ${exp.summary ? `
  <!-- 二、概要 -->
  <div class="section">
    <h2 class="section-title">二、概要</h2>
    <div class="summary-box">${exp.summary}</div>
  </div>
  ` : ''}
  
  ${exp.content ? `
  <!-- 三、主要内容 -->
  <div class="section">
    <h2 class="section-title">三、主要内容</h2>
    <div class="content-text">
      ${outlineHtml(exp.content)}
    </div>
  </div>
  ` : ''}
  
  ${safeArray(exp.key_points).length ? `
  <!-- 四、要点总结 -->
  <div class="section">
    <h2 class="section-title">四、📌 要点总结</h2>
    ${safeArray(exp.key_points).map((point, i) => {
      const importance = point.importance || '中'
      const levelClass = importance === '高' ? 'high' : importance === '低' ? 'low' : 'mid'
      const badgeColor = importance === '高' ? '#f56565' : importance === '低' ? '#48bb78' : '#ed8936'
      return `
      <div class="keypoint-item keypoint-${levelClass}">
        <div class="keypoint-header">
          <span class="badge-importance" style="background:${badgeColor};color:white;">${importance}</span>
          ${i + 1}. ${point.title}
        </div>
        <div class="keypoint-content">${point.content}</div>
      </div>`
    }).join('')}
  </div>
  ` : ''}
  
  ${safeArray(exp.examples).length ? `
  <!-- 五、示例演示 -->
  <div class="section">
    <h2 class="section-title">五、💡 示例演示</h2>
    ${safeArray(exp.examples).map((ex, i) => `
      <div class="example-item">
        <div class="example-title"><span style="color:#409EFF;font-weight:bold;">示例${i + 1}：</span><strong>${ex.text}</strong></div>
        ${ex.note ? `<div class="example-note">${ex.note}</div>` : ''}
      </div>
    `).join('')}
  </div>
  ` : ''}
  
  ${safeArray(exp.common_mistakes).length ? `
  <!-- 六、常见错误 -->
  <div class="section">
    <h2 class="section-title">六、⚠️ 常见错误</h2>
    ${safeArray(exp.common_mistakes).map(m => `
      <div class="mistake-box">
        <div class="mistake-row mistake-error"><span style="color:#f56565;font-weight:bold;">✗ 错误：</span>${m.mistake}</div>
        <div class="mistake-row mistake-correct"><span style="color:#48bb78;font-weight:bold;">✓ 正确：</span>${m.correction}</div>
        ${m.explanation ? `<div class="mistake-row mistake-explain">💡 解析：${m.explanation}</div>` : ''}
      </div>
    `).join('')}
  </div>
  ` : ''}
  
  ${safeArray(exp.exam_analysis).length ? `
  <!-- 七、考点分析 -->
  <div class="section">
    <h2 class="section-title">七、🎯 考点分析</h2>
    <table class="exam-table">
      <thead>
        <tr>
          <th style="width:30%;">考点名称</th>
          <th style="width:20%;text-align:center;">考查频率</th>
          <th style="width:50%;">常见题型</th>
        </tr>
      </thead>
      <tbody>
        ${safeArray(exp.exam_analysis).map((ea) => {
          const freq = ea.frequency || '中频'
          const freqClass = freq === '高频' ? 'freq-high' : freq === '低频' ? 'freq-low' : 'freq-mid'
          return `
          <tr>
            <td style="font-weight:bold;">${ea.name}</td>
            <td style="text-align:center;"><span class="${freqClass}">● ${freq}</span></td>
            <td>${ea.question_types?.join('、') || '-'}</td>
          </tr>`
        }).join('')}
      </tbody>
    </table>
  </div>
  ` : ''}
  
  <!-- 八、学习建议 -->
  <div class="section">
    <h2 class="section-title">八、📝 学习建议</h2>
    <div class="suggestion-box">
      <ul>
        <li>先理解概念，再做练习</li>
        <li>注意总结规律和方法</li>
        <li>针对常见错误加强练习</li>
        <li>定期复习巩固知识点</li>
      </ul>
    </div>
  </div>
  
  <!-- 页脚 -->
  <div class="footer">
    <p style="margin:0 0 3px 0;">本文档由 AI学习平台 自动生成</p>
    <p style="margin:0;">生成时间：${dateStr}</p>
  </div>
</body>
</html>`
  
  const element = document.createElement('div')
  element.innerHTML = htmlContent
  document.body.appendChild(element)
  
  const opt = {
    margin: [10, 10, 10, 10] as [number, number, number, number],
    filename: `【${kp.level || '知识点'}】${kp.name}.pdf`,
    image: { type: 'jpeg' as const, quality: 0.98 },
    html2canvas: { scale: 2, useCORS: true, logging: false },
    jsPDF: { unit: 'mm' as const, format: 'a4' as const, orientation: 'portrait' as const },
    pagebreak: { mode: 'avoid-all' as const }
  }
  
  await html2pdf().set(opt).from(element).save()
  document.body.removeChild(element)
  
  ElMessage.success('PDF 文档导出成功')
}

function handleClose() {
  explanation.value = null
}

function getSubjectLabel(subject?: string): string {
  const labels: Record<string, string> = {
    EN: '英语',
    ZH: '语文',
    MA: '数学',
  }
  return labels[subject || ''] || subject || '-'
}

function getDifficultyType(level?: string): 'success' | 'warning' | 'danger' | 'info' {
  const types: Record<string, 'success' | 'warning' | 'danger'> = {
    '基础': 'success',
    '进阶': 'warning',
    '拓展': 'danger',
  }
  return types[level || '基础'] || 'info'
}

function getImportanceType(importance?: string): 'danger' | 'warning' | 'info' {
  const types: Record<string, 'danger' | 'warning' | 'info'> = {
    '高': 'danger',
    '中': 'warning',
    '低': 'info',
  }
  return types[importance || '中'] || 'info'
}

function getFrequencyType(frequency?: string): 'danger' | 'warning' | 'info' {
  const types: Record<string, 'danger' | 'warning' | 'info'> = {
    '高频': 'danger',
    '中频': 'warning',
    '低频': 'info',
  }
  return types[frequency || '中频'] || 'info'
}

// 内容项类型判断
const hasTextItems = computed(() => {
  const items = props.knowledgePoint?.content_items
  return items?.length && items[0].text !== undefined
})

const hasPoemItems = computed(() => {
  const items = props.knowledgePoint?.content_items
  return items?.length && items[0].title !== undefined
})

const hasPatternItems = computed(() => {
  const items = props.knowledgePoint?.content_items
  return items?.length && items[0].pattern !== undefined
})

const hasStoryItems = computed(() => {
  const items = props.knowledgePoint?.content_items
  return items?.length && (items[0].story_title !== undefined || items[0].story_content !== undefined)
})

function getQuestionTypeTag(type: string): 'success' | 'warning' | 'danger' | 'info' | 'primary' {
  const map: Record<string, 'success' | 'warning' | 'danger' | 'info' | 'primary'> = {
    choice: 'primary',
    fill_blank: 'warning',
    judgment: 'success'
  }
  return map[type] || 'info'
}

function getQuestionTypeLabel(type: string): string {
  const map: Record<string, string> = {
    choice: '选择题',
    fill_blank: '填空题',
    judgment: '判断题'
  }
  return map[type] || type
}

function getFieldLabel(key: string): string {
  const labels: Record<string, string> = {
    text: '文本',
    meaning: '含义',
    type: '类型',
    title: '标题',
    author: '作者',
    content: '内容',
    requirements: '要求',
    pattern: '句型',
    usage: '用法',
    examples: '示例',
  }
  return labels[key] || key
}

function formatValue(value: unknown): string {
  if (Array.isArray(value)) {
    return value.join(', ')
  }
  return String(value)
}
</script>

<style scoped>
.detail-drawer {
  padding: 0 20px 20px;
}

.info-card,
.explanation-card {
  margin-bottom: 16px;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.header-actions {
  display: flex;
  gap: 8px;
}

.section {
  margin-bottom: 20px;
}

.section h4 {
  margin: 0 0 12px 0;
  padding-bottom: 8px;
  border-bottom: 1px solid #ebeef5;
  color: #303133;
  font-size: 15px;
}

.summary {
  color: #606266;
  line-height: 1.6;
  margin: 0;
}

/* 抽屉本身是白底，给阅读器垫一层浅灰，白卡才分得出层级 */
.section :deep(.sr) {
  padding: 12px;
  border-radius: 12px;
  background: var(--bg-secondary);
}

.key-points {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.key-point-item {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  padding: 12px;
  background: #f5f7fa;
  border-radius: 6px;
}

.kp-imp {
  flex-shrink: 0;
  margin-top: 1px;
}

.kp-body {
  flex: 1;
  min-width: 0;
}

.kp-title {
  margin-bottom: 6px;
  font-weight: 500;
  color: #303133;
}

.kp-content {
  margin: 0;
  color: #606266;
  font-size: 14px;
}

.examples {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.example-item {
  padding: 12px;
  background: #f0f9eb;
  border-radius: 6px;
  border-left: 3px solid #67c23a;
}

.example-item.negative {
  background: #fef0f0;
  border-left-color: #f56c6c;
}

.example-text {
  font-weight: 500;
  color: #303133;
}

.example-note {
  margin-top: 8px;
  font-size: 13px;
  color: #909399;
}

.mistakes {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.mistake-item {
  padding: 12px;
  background: #fdf6ec;
  border-radius: 6px;
}

.mistake-row {
  display: flex;
  align-items: flex-start;
  margin-bottom: 8px;
}

.mistake-row .label {
  flex-shrink: 0;
  width: 50px;
  color: #909399;
}

.mistake-text {
  color: #f56c6c;
}

.correct-text {
  color: #67c23a;
}

.mistake-explanation {
  padding-top: 8px;
  border-top: 1px dashed #e4e7ed;
  font-size: 13px;
  color: #909399;
}

.exam-analysis {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.exam-item {
  padding: 12px;
  background: #ecf5ff;
  border-radius: 6px;
}

.exam-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.exam-name {
  font-weight: 500;
}

.exam-types {
  font-size: 13px;
  color: #606266;
  margin-bottom: 4px;
}

.exam-tips {
  font-size: 13px;
  color: #909399;
}

.meta-info {
  display: flex;
  gap: 8px;
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid #ebeef5;
}

code {
  padding: 2px 6px;
  background: #f5f7fa;
  border-radius: 3px;
  font-family: monospace;
  font-size: 13px;
}

/* 内容项卡片样式 */
.content-items-card {
  margin-bottom: 16px;
}

.content-items-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.content-item {
  padding: 12px;
  background: #f5f7fa;
  border-radius: 6px;
}

/* 字词类样式 */
.text-item .item-main {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 4px;
}

.text-item .item-text {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.text-item .item-meaning {
  font-size: 14px;
  color: #606266;
}

/* 古诗类样式 */
.poem-item .poem-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
}

.poem-item .poem-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
}

.poem-item .poem-author {
  font-size: 14px;
  color: #909399;
}

.poem-item .poem-content {
  font-size: 14px;
  color: #606266;
  line-height: 1.8;
  white-space: pre-line;
  margin-bottom: 8px;
}

.poem-item .poem-requirements {
  display: flex;
  gap: 8px;
}

/* 句型类样式 */
.pattern-item .pattern-main {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 8px;
}

.pattern-item .pattern-code {
  font-size: 15px;
  background: #ecf5ff;
  padding: 4px 8px;
  border-radius: 4px;
}

.pattern-item .pattern-usage {
  color: #606266;
}

.pattern-item .pattern-examples {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.pattern-item .example-sentence {
  font-size: 14px;
  color: #606266;
  padding-left: 12px;
  border-left: 2px solid #dcdfe6;
}

/* 通用样式 */
.generic-item .generic-field {
  display: flex;
  gap: 8px;
  margin-bottom: 4px;
}

.generic-item .field-label {
  color: #909399;
  min-width: 60px;
}

.generic-item .field-value {
  color: #606266;
}

/* AI优化下拉菜单样式 */
.optimize-option {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.optimize-option .title {
  font-weight: 500;
  color: #303133;
}

.optimize-option .desc {
  font-size: 12px;
  color: #909399;
}

/* 故事类样式（四大名著低幼版） */
.story-item {
  padding: 16px;
}

.story-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.story-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
  margin: 0;
}

.story-section {
  margin-bottom: 16px;
}

.story-section h5 {
  font-size: 14px;
  font-weight: 600;
  color: #606266;
  margin: 0 0 8px 0;
}

.character-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.character-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 12px;
  background: #fff;
  border-radius: 6px;
  border: 1px solid #e4e7ed;
}

.char-name {
  font-weight: 600;
  color: #303133;
  min-width: 60px;
}

.char-identity {
  color: #606266;
  flex: 1;
}

.timeline-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.timeline-item {
  display: flex;
  align-items: flex-start;
  gap: 12px;
  padding: 10px 12px;
  background: #fff;
  border-radius: 6px;
  border: 1px solid #e4e7ed;
}

.tl-order {
  width: 24px;
  height: 24px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--color-primary);
  color: #fff;
  border-radius: 50%;
  font-size: 12px;
  font-weight: 600;
  flex-shrink: 0;
}

.tl-stage {
  font-weight: 600;
  color: #303133;
  min-width: 80px;
}

.tl-event {
  color: #606266;
  flex: 1;
}

.story-content {
  font-size: 14px;
  line-height: 1.8;
  color: #606266;
  white-space: pre-line;
  padding: 12px;
  background: #fff;
  border-radius: 6px;
  border: 1px solid #e4e7ed;
}

.key-events-list {
  margin: 0;
  padding-left: 20px;
}

.key-events-list li {
  margin-bottom: 6px;
  color: #606266;
}

.fun-questions {
  background: #fdf6ec;
  padding: 16px;
  border-radius: 8px;
  margin-top: 8px;
}

.questions-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.question-item {
  padding: 12px;
  background: #fff;
  border-radius: 6px;
  border: 1px solid #e4e7ed;
}

.q-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.q-number {
  font-weight: 600;
  color: #e6a23c;
}

.q-content {
  font-size: 15px;
  color: #303133;
  margin-bottom: 10px;
}

.q-options {
  display: flex;
  flex-direction: column;
  gap: 4px;
  margin-bottom: 10px;
  padding-left: 12px;
}

.option-item {
  font-size: 14px;
  color: #606266;
}

.q-hint {
  font-size: 13px;
  color: #909399;
  margin-bottom: 10px;
}

.q-answer {
  padding: 8px 12px;
  background: #f0f9eb;
  border-radius: 4px;
  margin-bottom: 8px;
}

.answer-label {
  color: #909399;
}

.answer-value {
  font-weight: 600;
  color: #67c23a;
}

.q-explanation {
  font-size: 13px;
  color: #606266;
  padding-top: 8px;
  border-top: 1px dashed #e4e7ed;
}
</style>
