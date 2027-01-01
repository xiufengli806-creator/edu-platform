<template>
  <div class="story-generator">
    <div class="page-header">
      <h2>AI故事生成</h2>
      <el-button @click="$router.push('/student/stories')">
        <el-icon><List /></el-icon>
        我的故事
      </el-button>
    </div>

    <!-- 配置区域 -->
    <div class="config-section">
      <div class="config-card">
        <h3>选择生字</h3>
        <div class="char-selector">
          <div class="selected-chars" v-if="selectedChars.length > 0">
            <div class="selected-info">
              <span>已选 <b>{{ selectedChars.length }}</b> 个生字</span>
              <span class="total-hint">（共 {{ selectorChars.length }} 个可选）</span>
            </div>
            <el-tag 
              v-for="char in selectedChars" 
              :key="char.id" 
              closable 
              @close="removeChar(char.id)"
              type="primary"
              size="large"
            >
              {{ char.character }}
            </el-tag>
          </div>
          <el-button @click="showCharSelector = true" type="primary">
            <el-icon><Plus /></el-icon>
            添加生字
          </el-button>
        </div>
      </div>

      <div class="config-card">
        <h3>故事配置</h3>
        <div class="config-form">
          <div class="form-item">
            <label>故事主题</label>
            <el-select v-model="config.theme" placeholder="选择主题">
              <el-option-group label="🎬 动画片系列">
                <el-option label="🐷 小猪佩奇" value="小猪佩奇" />
                <el-option label="🐶 汪汪队立大功" value="汪汪队立大功" />
                <el-option label="✈️ 超级飞侠" value="超级飞侠" />
                <el-option label="🐻 熊出没" value="熊出没" />
              </el-option-group>
              <el-option-group label="📚 经典文化">
                <el-option label="🐵 西游记" value="西游记" />
                <el-option label="⚔️ 三国演义" value="三国演义" />
                <el-option label="📖 成语故事" value="成语故事" />
                <el-option label="🏛️ 历史故事" value="历史故事" />
                <el-option label="🌙 民间传说" value="民间传说" />
              </el-option-group>
              <el-option-group label="🔬 科普探索">
                <el-option label="🚀 太空探索" value="太空探索" />
                <el-option label="🦁 动物世界" value="动物世界" />
                <el-option label="🦕 恐龙时代" value="恐龙时代" />
              </el-option-group>
              <el-option-group label="✨ 通用主题">
                <el-option label="🧚 童话" value="童话" />
                <el-option label="🗺️ 冒险" value="冒险" />
                <el-option label="🏫 校园" value="校园" />
                <el-option label="🏠 家庭" value="家庭" />
                <el-option label="🐰 动物" value="动物" />
                <el-option label="🤖 科幻" value="科幻" />
                <el-option label="🌅 神话" value="神话" />
                <el-option label="🎉 节日" value="节日" />
                <el-option label="⚽ 运动" value="运动" />
                <el-option label="🍜 美食" value="美食" />
                <el-option label="🌍 旅行" value="旅行" />
                <el-option label="🤝 友谊" value="友谊" />
              </el-option-group>
            </el-select>
          </div>
          
          <div class="form-item">
            <label>故事字数</label>
            <div class="word-count-input">
              <el-input-number v-model="config.word_count" :min="50" :max="1000" :step="50" controls-position="right" />
              <span class="input-hint">字（50-1000）</span>
            </div>
          </div>
          
          <div class="form-item">
            <label>混入生字数量</label>
            <div class="word-count-input">
              <el-input-number v-model="config.extra_char_count" :min="0" :max="50" :step="1" controls-position="right" />
              <span class="input-hint">个（0-50）</span>
            </div>
          </div>
          
          <div class="form-item">
            <label>插图风格</label>
            <el-radio-group v-model="config.illustration_style">
              <el-radio-button label="卡通">卡通</el-radio-button>
              <el-radio-button label="水墨">水墨</el-radio-button>
              <el-radio-button label="简笔画">简笔画</el-radio-button>
            </el-radio-group>
          </div>
        </div>
      </div>

      <div class="generate-action">
        <el-button 
          type="primary" 
          size="large" 
          :loading="generating"
          :disabled="selectedChars.length === 0"
          @click="generateStoryAction"
        >
          <el-icon><MagicStick /></el-icon>
          生成故事
        </el-button>
      </div>
    </div>

    <!-- 生成的故事展示 -->
    <div class="story-result" v-if="generatedStory">
      <div class="story-card">
        <div class="story-header">
          <h3>{{ generatedStory.title }}</h3>
          <div class="story-meta">
            <el-tag type="info">{{ config.theme }}</el-tag>
            <el-tag type="info">{{ config.word_count }}字</el-tag>
          </div>
        </div>
        
        <div class="story-illustration" v-if="generatedStory.image_svg">
          <div v-html="generatedStory.image_svg"></div>
        </div>
        
        <div class="story-content">
          <p v-for="(paragraph, index) in storyParagraphs" :key="index">
            <span v-for="(part, pIndex) in parseStoryContent(paragraph)" :key="pIndex"
              :class="{ 'highlight-char': part.isTarget }"
            >
              {{ part.text }}
            </span>
          </p>
        </div>
        
        <div class="story-chars">
          <h4>本次学习的生字</h4>
          <div class="char-tags">
            <el-tag 
              v-for="char in generatedStory.characters_used" 
              :key="char"
              type="success"
              size="large"
            >
              {{ char }}
            </el-tag>
          </div>
        </div>
        
        <div class="story-actions">
          <el-button type="success" @click="markAllMastered">
            全部标记为已掌握
          </el-button>
          <el-button @click="saveAndContinue">
            保存并继续生成
          </el-button>
        </div>
      </div>
    </div>

    <!-- 生字选择对话框 -->
    <el-dialog v-model="showCharSelector" title="选择生字" width="90%" top="5vh" :close-on-click-modal="false">
      <div class="char-selector-dialog">
        <div class="selector-filters">
          <el-select v-model="selectorGrade" placeholder="选择年级" @change="loadSelectorChars">
            <el-option label="一年级上" value="1-upper" />
            <el-option label="一年级下" value="1-lower" />
            <el-option label="二年级上" value="2-upper" />
            <el-option label="二年级下" value="2-lower" />
            <el-option label="三年级上" value="3-upper" />
            <el-option label="三年级下" value="3-lower" />
            <el-option label="四年级上" value="4-upper" />
            <el-option label="四年级下" value="4-lower" />
            <el-option label="五年级上" value="5-upper" />
            <el-option label="五年级下" value="5-lower" />
            <el-option label="六年级上" value="6-upper" />
            <el-option label="六年级下" value="6-lower" />
          </el-select>
          <el-select v-model="selectorUnit" placeholder="选择单元" clearable @change="loadSelectorChars">
            <el-option label="全部单元" value="" />
            <el-option v-for="u in selectorUnits" :key="u" :label="u" :value="u" />
          </el-select>
        </div>
        
        <!-- 已选字展示 -->
        <div class="selected-summary" v-if="tempSelectedChars.length > 0">
          <div class="selected-header">
            <span>已选 <b>{{ tempSelectedChars.length }}</b> 个字</span>
            <el-button type="danger" size="small" @click="clearSelection">清空</el-button>
          </div>
          <div class="selected-tags">
            <span class="sel-tag" v-for="char in tempSelectedChars" :key="char.id" @click="toggleChar(char)">
              {{ char.character }}
            </span>
          </div>
        </div>
        
        <!-- 状态提示 -->
        <div class="status-hint" v-if="selectorChars.length === 0">
          <span>当前年级暂无待学生字，请先在识字学习中添加</span>
        </div>
        <div class="status-legend" v-else>
          <span class="legend-item legend-unknown">● 不认识 {{ selectorChars.filter(c => (charStatusMap[c.id] || 'unknown') === 'unknown').length }}</span>
          <span class="legend-item legend-learning">● 学习中 {{ selectorChars.filter(c => charStatusMap[c.id] === 'learning').length }}</span>
        </div>
        
        <!-- 生字网格 - 只展示不认识/学习中的字 -->
        <div class="char-grid">
          <div 
            class="char-item"
            :class="{ 
              selected: isSelected(char.id),
              'status-unknown': (charStatusMap[char.id] || 'unknown') === 'unknown',
              'status-learning': charStatusMap[char.id] === 'learning',
            }"
            v-for="char in selectorChars"
            :key="char.id"
            @click="toggleChar(char)"
          >
            <div class="char-text">{{ char.character }}</div>
            <div class="char-pinyin">{{ char.pinyin }}</div>
            <div class="char-check" v-if="isSelected(char.id)">✓</div>
          </div>
        </div>
        
        <div class="selector-footer">
          <span class="footer-hint">点击字即可选择/取消</span>
          <div class="selector-actions">
            <el-button @click="selectAllOnPage">全选本页</el-button>
            <el-button type="primary" @click="confirmSelection">确定 ({{ tempSelectedChars.length }})</el-button>
          </div>
        </div>
      </div>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { Plus, List, MagicStick } from '@element-plus/icons-vue'
import { 
  getCharacterList, 
  generateStory, 
  batchMarkCharacters,
  getStudentRecords,
} from '@/api/characters'
import type { Character, StoryGenerateConfig, GeneratedStory } from '@/api/characters'
import { ElMessage } from 'element-plus'

// 配置
const config = ref({
  theme: '童话',
  word_count: 200,
  extra_char_count: 5,
  illustration_style: '卡通'
})

// 选中的生字
const selectedChars = ref<Character[]>([])
const generating = ref(false)
const generatedStory = ref<GeneratedStory | null>(null)

// 生字选择器
const showCharSelector = ref(false)
const selectorGrade = ref('1-upper')
const selectorUnit = ref('')
const selectorChars = ref<Character[]>([])
const selectorUnits = ref<string[]>([])
const tempSelectedChars = ref<Character[]>([])
const charStatusMap = ref<Record<string, string>>({})

// 故事段落
const storyParagraphs = computed(() => {
  if (!generatedStory.value) return []
  return generatedStory.value.content.split('\n').filter(p => p.trim())
})

// 解析故事内容，高亮目标生字
function parseStoryContent(text: string) {
  const parts: Array<{ text: string; isTarget: boolean }> = []
  const targetChars = generatedStory.value?.characters_used || []
  
  // 匹配【字】格式
  const regex = /【([^】]+)】/g
  let lastIndex = 0
  let match
  
  while ((match = regex.exec(text)) !== null) {
    // 添加匹配前的文本
    if (match.index > lastIndex) {
      parts.push({ text: text.slice(lastIndex, match.index), isTarget: false })
    }
    // 添加高亮的字
    parts.push({ text: match[1], isTarget: true })
    lastIndex = regex.lastIndex
  }
  
  // 添加剩余文本
  if (lastIndex < text.length) {
    parts.push({ text: text.slice(lastIndex), isTarget: false })
  }
  
  // 如果没有匹配到，检查是否有直接包含的目标字
  if (parts.length === 0 || !parts.some(p => p.isTarget)) {
    let result = text
    targetChars.forEach(char => {
      result = result.replace(new RegExp(char, 'g'), `【${char}】`)
    })
    return parseStoryContent(result)
  }
  
  return parts
}

function isSelected(charId: string) {
  return tempSelectedChars.value.some(c => c.id === charId)
}

// 简单点击切换选择
function toggleChar(char: Character) {
  if (isSelected(char.id)) {
    tempSelectedChars.value = tempSelectedChars.value.filter(c => c.id !== char.id)
  } else {
    tempSelectedChars.value.push(char)
  }
}

// 清空选择
function clearSelection() {
  tempSelectedChars.value = []
}

function removeChar(charId: string) {
  selectedChars.value = selectedChars.value.filter(c => c.id !== charId)
}

function confirmSelection() {
  selectedChars.value = [...tempSelectedChars.value]
  showCharSelector.value = false
  // 自动预填充混入生字数量（同年级剩余可选字数，上限50）
  const remaining = selectorChars.value.length - selectedChars.value.length
  config.value.extra_char_count = Math.min(Math.max(remaining, 0), 50)
}

// 全选本页生字
function selectAllOnPage() {
  // 将当前页所有字加入临时选择（去重）
  const existingIds = new Set(tempSelectedChars.value.map(c => c.id))
  selectorChars.value.forEach(char => {
    if (!existingIds.has(char.id)) {
      tempSelectedChars.value.push(char)
    }
  })
}

async function loadSelectorChars() {
  if (!selectorGrade.value) return
  const [grade, semester] = selectorGrade.value.split('-')
  
  try {
    // 并行加载字库（全量）和学生记录
    const [data, records] = await Promise.all([
      getCharacterList(parseInt(grade), semester, selectorUnit.value || undefined, 1, 10000),
      getStudentRecords(undefined, parseInt(grade), semester),
    ])
    
    // 构建当前年级的状态映射
    const statusMap: Record<string, string> = {}
    records.forEach((r: any) => { statusMap[r.character_id] = r.status })
    charStatusMap.value = statusMap
    
    // 保留"不认识"（含无记录）和"学习中"的字，"不认识"排前面
    const filtered = data.items.filter((c: Character) => {
      const status = statusMap[c.id] || 'unknown'
      return status === 'unknown' || status === 'learning'
    }).sort((a: Character, b: Character) => {
      const sa = statusMap[a.id] || 'unknown'
      const sb = statusMap[b.id] || 'unknown'
      if (sa === sb) return 0
      return sa === 'unknown' ? -1 : 1
    })
    
    selectorChars.value = filtered
    selectorUnits.value = data.units || []
  } catch (error) {
    console.error('Failed to load characters:', error)
  }
}

async function generateStoryAction() {
  if (selectedChars.value.length === 0) {
    ElMessage.warning('请先选择生字')
    return
  }
  
  generating.value = true
  generatedStory.value = null // 清空旧故事，防止白屏
  try {
    // 从第一个选中的字获取年级信息
    const firstChar = selectedChars.value[0]
    if (!firstChar.grade || !firstChar.semester) {
      ElMessage.error('生字信息不完整，请重新选择')
      return
    }
    const storyConfig: StoryGenerateConfig = {
      character_ids: selectedChars.value.map(c => c.id),
      grade: firstChar.grade,
      semester: firstChar.semester,
      theme: config.value.theme,
      word_count: config.value.word_count,
      extra_char_count: config.value.extra_char_count,
      illustration_style: config.value.illustration_style
    }
    
    const result = await generateStory(storyConfig)
    if (!result || !result.content) {
      ElMessage.error('故事生成失败：内容为空')
      return
    }
    generatedStory.value = result
    ElMessage.success('故事生成成功！')
    // 滚动到故事展示区
    setTimeout(() => {
      document.querySelector('.story-result')?.scrollIntoView({ behavior: 'smooth' })
    }, 100)
  } catch (error) {
    console.error('Failed to generate story:', error)
    ElMessage.error('故事生成失败，请稍后重试')
  } finally {
    generating.value = false
  }
}

async function markAllMastered() {
  try {
    const marks = selectedChars.value.map(c => ({ character_id: c.id, status: 'mastered' }))
    await batchMarkCharacters(marks)
    ElMessage.success('已将所有生字标记为已掌握')
  } catch (error) {
    ElMessage.error('标记失败')
  }
}

function saveAndContinue() {
  generatedStory.value = null
  ElMessage.success('故事已保存，可以继续生成新的故事')
}

onMounted(() => {
  loadSelectorChars()
})
</script>

<style scoped>
.story-generator {
  max-width: 1000px;
  margin: 0 auto;
  padding: 20px;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
}

.page-header h2 {
  margin: 0;
  font-size: 24px;
  color: #333;
}

.config-section {
  display: flex;
  flex-direction: column;
  gap: 20px;
  margin-bottom: 32px;
}

.config-card {
  background: white;
  border-radius: 12px;
  padding: 24px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.05);
}

.config-card h3 {
  margin: 0 0 16px 0;
  font-size: 18px;
  color: #333;
}

.char-selector {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.selected-chars {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.selected-info {
  display: flex;
  align-items: baseline;
  gap: 4px;
  font-size: 14px;
  color: #333;
}
.selected-info b {
  color: #67c23a;
  font-size: 18px;
}
.total-hint {
  font-size: 12px;
  color: #999;
}

.config-form {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 20px;
}

.form-item {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.form-item label {
  font-size: 14px;
  color: #666;
}

.generate-action {
  text-align: center;
  padding: 20px;
}

/* 故事展示 */
.story-result {
  margin-top: 32px;
}

.story-card {
  background: white;
  border-radius: 16px;
  padding: 32px;
  box-shadow: 0 4px 16px rgba(0, 0, 0, 0.08);
}

.story-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
  padding-bottom: 16px;
  border-bottom: 2px solid #f0f0f0;
}

.story-header h3 {
  margin: 0;
  font-size: 22px;
  color: #333;
}

.story-meta {
  display: flex;
  gap: 8px;
}

.story-illustration {
  text-align: center;
  margin-bottom: 24px;
  padding: 20px;
  background: #f8f9fa;
  border-radius: 12px;
}

.story-illustration :deep(svg) {
  max-width: 200px;
  height: auto;
}

.story-content {
  font-size: 18px;
  line-height: 2;
  color: #333;
  margin-bottom: 24px;
}

.story-content p {
  margin: 0 0 16px 0;
  text-indent: 2em;
}

.highlight-char {
  color: #f56c6c;
  font-weight: bold;
  background: #fef0f0;
  padding: 2px 4px;
  border-radius: 4px;
}

.story-chars {
  margin-bottom: 24px;
  padding: 16px;
  background: #f0f9ff;
  border-radius: 12px;
}

.story-chars h4 {
  margin: 0 0 12px 0;
  font-size: 16px;
  color: #333;
}

.char-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.story-actions {
  display: flex;
  justify-content: center;
  gap: 16px;
  padding-top: 20px;
  border-top: 1px solid #f0f0f0;
}

/* 生字选择对话框 */
.char-selector-dialog {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.selector-filters {
  display: flex;
  gap: 12px;
}

/* 已选字展示 */
.selected-summary {
  background: #f0f9eb;
  border-radius: 10px;
  padding: 10px 14px;
}
.selected-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 14px;
  color: #333;
  margin-bottom: 8px;
}
.selected-header b {
  color: #67c23a;
  font-size: 18px;
}
.selected-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.sel-tag {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 36px;
  height: 36px;
  background: #67c23a;
  color: white;
  border-radius: 8px;
  font-size: 18px;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.2s;
}
.sel-tag:hover {
  background: #f56c6c;
  transform: scale(0.9);
}

.char-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(80px, 1fr));
  gap: 8px;
  max-height: 45vh;
  overflow-y: auto;
  padding: 12px;
  background: #f8f9fa;
  border-radius: 8px;
  user-select: none;
  -webkit-tap-highlight-color: transparent;
}

.char-item {
  position: relative;
  text-align: center;
  padding: 14px 8px;
  background: white;
  border-radius: 10px;
  cursor: pointer;
  transition: all 0.15s ease;
  border: 2.5px solid #e8e8e8;
  min-height: 70px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
}

.char-item:active {
  transform: scale(0.92);
}

.char-item.selected {
  border-color: #67c23a;
  background: #f0f9eb;
  box-shadow: 0 2px 8px rgba(103, 194, 58, 0.3);
}

.char-check {
  position: absolute;
  top: 2px;
  right: 4px;
  font-size: 14px;
  font-weight: 800;
  color: #67c23a;
}

/* 状态指示：不认识 / 学习中 */
.char-item.status-unknown {
  border-color: #fbc4c4;
  background: #fff5f5;
}
.char-item.status-learning {
  border-color: #f5dab1;
  background: #fffbf5;
}
.char-item.selected.status-unknown,
.char-item.selected.status-learning {
  border-color: #67c23a;
  background: #f0f9eb;
}

.status-hint {
  text-align: center;
  padding: 24px 16px;
  color: #999;
  font-size: 14px;
}
.status-legend {
  display: flex;
  gap: 16px;
  padding: 4px 0 8px;
  font-size: 13px;
  font-weight: 600;
}
.legend-unknown { color: #f56c6c; }
.legend-learning { color: #e6a23c; }

.char-text {
  font-size: 28px;
  font-weight: bold;
  color: #333;
  line-height: 1.2;
}

.char-pinyin {
  font-size: 12px;
  color: #999;
  margin-top: 2px;
}

.selector-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 10px;
  border-top: 1px solid #f0f0f0;
}
.footer-hint {
  font-size: 13px;
  color: #999;
}

.selector-actions {
  display: flex;
  gap: 8px;
}

.word-count-input {
  display: flex;
  align-items: center;
  gap: 8px;
}

.input-hint {
  font-size: 12px;
  color: #999;
}

@media (max-width: 768px) {
  .config-form {
    grid-template-columns: 1fr;
  }
  
  .page-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 16px;
  }
}
</style>
