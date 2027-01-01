<template>
  <div class="prompt-manage-page">
    <PageHeader
      title="提示词模板库"
      description="复制提示词到豆包，生成结构化内容后再导入系统"
    />

    <PanelCard>
      <el-steps :active="0" align-center>
        <el-step title="选择提示词" description="根据需要选择合适的提示词模板" />
        <el-step title="复制到豆包" description="将提示词复制到豆包 App 中" />
        <el-step title="AI 生成内容" description="在豆包中输入原始内容，AI 生成 JSON" />
        <el-step title="粘贴导入" description="将 JSON 粘贴到知识点导入页面" />
      </el-steps>
    </PanelCard>

    <PanelCard>
      <div class="filter-section">
        <el-radio-group v-model="activeCategory" size="large">
          <el-radio-button value="all">全部</el-radio-button>
          <el-radio-button value="textbook">教材提取</el-radio-button>
          <el-radio-button value="special">专项提取</el-radio-button>
          <el-radio-button value="reading">拓展阅读</el-radio-button>
          <el-radio-button value="kids">低幼版</el-radio-button>
        </el-radio-group>
      </div>
    </PanelCard>

    <div class="prompt-grid" v-loading="loading">
      <PanelCard
        v-for="template in filteredTemplates"
        :key="template.id"
        class="prompt-card"
        :class="{ expanded: expandedId === template.id }"
      >
        <div class="card-body">
          <div class="title-row">
            <el-tag :type="getCategoryType(template.category)" size="small">
              {{ getCategoryLabel(template.category) }}
            </el-tag>
            <h3 class="prompt-title">{{ template.name }}</h3>
          </div>
          <p class="prompt-desc">{{ template.description }}</p>

          <div class="card-actions">
            <el-button type="primary" size="small" @click="copyPrompt(template)">
              <el-icon><CopyDocument /></el-icon>
              复制提示词
            </el-button>
            <el-button size="small" @click="toggleExpand(template.id)">
              {{ expandedId === template.id ? '收起' : '查看详情' }}
              <el-icon>
                <ArrowDown v-if="expandedId !== template.id" />
                <ArrowUp v-else />
              </el-icon>
            </el-button>
          </div>

          <el-collapse-transition>
            <div v-show="expandedId === template.id" class="prompt-content">
              <el-divider />
              <div class="content-label">提示词内容：</div>
              <pre class="prompt-text">{{ template.prompt_content }}</pre>
            </div>
          </el-collapse-transition>
        </div>
      </PanelCard>
    </div>

    <el-empty v-if="!loading && filteredTemplates.length === 0" description="暂无提示词模板" />
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { CopyDocument, ArrowDown, ArrowUp } from '@element-plus/icons-vue'
import { getPromptTemplates } from '@/api/knowledgeImport'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'

const templates = ref<any[]>([])
const activeCategory = ref('all')
const expandedId = ref<string | null>(null)
const loading = ref(false)

const categoryMap: Record<string, { label: string; type: string; group: string }> = {
  'textbook_zh': { label: '语文教材', type: 'primary', group: 'textbook' },
  'textbook_ma': { label: '数学教材', type: 'primary', group: 'textbook' },
  'textbook_en': { label: '英语教材', type: 'primary', group: 'textbook' },
  'textbook_po': { label: '政治教材', type: 'primary', group: 'textbook' },
  'textbook_hi': { label: '历史教材', type: 'primary', group: 'textbook' },
  'textbook_ge': { label: '地理教材', type: 'primary', group: 'textbook' },
  'textbook_ph': { label: '物理教材', type: 'primary', group: 'textbook' },
  'textbook_ch': { label: '化学教材', type: 'primary', group: 'textbook' },
  'textbook_bi': { label: '生物教材', type: 'primary', group: 'textbook' },
  'vocab_extract': { label: '词汇表提取', type: 'success', group: 'special' },
  'question_import': { label: '试题导入', type: 'success', group: 'special' },
  'exam_point': { label: '考点细化', type: 'success', group: 'special' },
  'reading_gushi': { label: '古诗文', type: 'warning', group: 'reading' },
  'reading_sdmz': { label: '四大名著', type: 'warning', group: 'reading' },
  'reading_mingren': { label: '名人故事', type: 'warning', group: 'reading' },
  'reading_lishi': { label: '历史故事', type: 'warning', group: 'reading' },
  'reading_kexue': { label: '科学故事', type: 'warning', group: 'reading' },
  'reading_wenxue': { label: '文学名著', type: 'warning', group: 'reading' },
  'reading_chengyu': { label: '成语故事', type: 'warning', group: 'reading' },
  'reading_guwen': { label: '古文经典', type: 'warning', group: 'reading' },
  'reading_mingzhu_kids': { label: '四大名著(低幼版)', type: 'danger', group: 'kids' },
}

const filteredTemplates = computed(() => {
  if (activeCategory.value === 'all') return templates.value
  return templates.value.filter(t => {
    const cat = categoryMap[t.category]
    return cat && cat.group === activeCategory.value
  })
})

function getCategoryLabel(category: string): string {
  return categoryMap[category]?.label || category
}

function getCategoryType(category: string): 'success' | 'warning' | 'info' | 'primary' | 'danger' {
  return (categoryMap[category]?.type || 'info') as 'success' | 'warning' | 'info' | 'primary' | 'danger'
}

function toggleExpand(id: string) {
  expandedId.value = expandedId.value === id ? null : id
}

async function copyPrompt(template: any) {
  try {
    await navigator.clipboard.writeText(template.prompt_content)
    ElMessage.success('提示词已复制到剪贴板，请粘贴到豆包 App 中使用')
  } catch (err) {
    const textarea = document.createElement('textarea')
    textarea.value = template.prompt_content
    document.body.appendChild(textarea)
    textarea.select()
    document.execCommand('copy')
    document.body.removeChild(textarea)
    ElMessage.success('提示词已复制到剪贴板')
  }
}

async function loadTemplates() {
  loading.value = true
  try {
    const res = await getPromptTemplates()
    templates.value = res.data || []
  } catch (error) {
    console.error('加载模板失败', error)
    ElMessage.error('加载提示词模板失败')
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  loadTemplates()
})
</script>

<style scoped>
.prompt-manage-page {
  max-width: 1280px;
  margin: 0 auto;
}

.filter-section {
  display: flex;
  justify-content: center;
}

.prompt-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(380px, 1fr));
  gap: var(--spacing-4);
}

.prompt-card.expanded {
  grid-column: 1 / -1;
}

.title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 8px;
}

.prompt-title {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary);
}

.prompt-desc {
  margin: 0 0 12px;
  font-size: 13px;
  color: var(--text-secondary);
}

.card-actions {
  display: flex;
  gap: 10px;
}

.prompt-content {
  margin-top: 8px;
}

.content-label {
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 8px;
  font-weight: 500;
}

.prompt-text {
  background: var(--bg-secondary);
  padding: 16px;
  border-radius: var(--radius-md);
  font-size: 13px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-wrap: break-word;
  max-height: 400px;
  overflow-y: auto;
  margin: 0;
  color: var(--text-primary);
  border: 1px solid var(--border-light);
}

@media (max-width: 768px) {
  .prompt-grid {
    grid-template-columns: 1fr;
  }
}
</style>
