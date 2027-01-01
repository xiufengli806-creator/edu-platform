<template>
  <div class="character-management">
    <PageHeader title="教材字库管理" description="维护教材标准字表、导入生字与覆盖率">
      <template #actions>
        <el-button type="primary" @click="showAddTextbookDialog">
          <el-icon><Plus /></el-icon>
          添加教材
        </el-button>
      </template>
    </PageHeader>

    <!-- 年级统计概览 -->
    <PanelCard v-if="gradeStats.length > 0" title="字库统计概览">
      <div class="grade-cards">
        <button
          type="button"
          class="grade-card"
          v-for="stat in gradeStats"
          :key="`${stat.grade}-${stat.semester}`"
          @click="filterByTextbook(stat.grade, stat.semester)"
        >
          <div class="grade-label">{{ stat.grade }}年级{{ stat.semester === 'upper' ? '上' : '下' }}册</div>
          <div class="grade-count">{{ stat.character_count }}</div>
          <div class="grade-unit">字</div>
        </button>
      </div>
    </PanelCard>

    <!-- 教材列表 -->
    <PanelCard flush title="教材列表">
      <template #extra>
        <div class="filter-bar">
          <el-select v-model="filters.grade" placeholder="选择年级" clearable @change="loadTextbooks" style="width: 130px">
            <el-option v-for="g in 6" :key="g" :label="`${g}年级`" :value="g" />
          </el-select>
          <el-select v-model="filters.semester" placeholder="选择学期" clearable @change="loadTextbooks" style="width: 130px">
            <el-option label="上册" value="上" />
            <el-option label="下册" value="下" />
          </el-select>
        </div>
      </template>

      <el-table :data="textbooks" v-loading="loading" stripe>
        <el-table-column prop="name" label="教材名称" min-width="180" />
        <el-table-column label="年级学期" width="140" align="center">
          <template #default="{ row }">
            {{ row.grade }}年级{{ row.semester_display === 'upper' ? '上' : '下' }}册
          </template>
        </el-table-column>
        <el-table-column prop="publisher" label="出版社" width="100" />
        <el-table-column label="标准字表" width="100" align="center">
          <template #default="{ row }">
            <span style="font-weight:600;color:#333">{{ row.standard_count || 0 }}</span>
            <span style="color:#999;font-size:12px"> 字</span>
          </template>
        </el-table-column>
        <el-table-column label="已导入" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="row.imported_count > 0 ? 'success' : 'info'" size="small">
              {{ row.imported_count }} 字
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="覆盖率" width="140" align="center">
          <template #default="{ row }">
            <div v-if="row.standard_count > 0">
              <el-progress
                :percentage="row.coverage_rate"
                :stroke-width="14"
                :color="row.coverage_rate >= 80 ? '#67c23a' : row.coverage_rate >= 50 ? '#e6a23c' : '#f56c6c'"
                style="max-width:100px"
              />
              <div style="font-size:11px;color:#999;margin-top:2px">
                {{ row.matched_count }}/{{ row.standard_count }}
              </div>
            </div>
            <span v-else style="color:#ccc;font-size:12px">未设置</span>
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="80" align="center">
          <template #default="{ row }">
            <el-tag :type="row.status === 'active' ? 'success' : 'info'" size="small">
              {{ row.status === 'active' ? '启用' : '停用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="320" align="center">
          <template #default="{ row }">
            <el-button size="small" type="primary" @click="viewTextbookChars(row)">生字</el-button>
            <el-button size="small" type="warning" @click="viewStandardChars(row)">标准字表</el-button>
            <el-button size="small" @click="viewCoverage(row)">覆盖率</el-button>
            <el-button size="small" @click="showEditTextbookDialog(row)">编辑</el-button>
            <el-button size="small" type="danger" @click="handleDeleteTextbook(row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </PanelCard>

    <!-- 教材生字详情对话框 -->
    <el-dialog v-model="showCharsDialog" :title="currentTextbook ? `${currentTextbook.name} - 生字列表` : ''" width="800px" top="5vh">
      <div v-if="textbookChars" class="textbook-chars">
        <div class="chars-summary">
          共 <strong>{{ textbookChars.total_count }}</strong> 个生字，
          分 <strong>{{ Object.keys(textbookChars.units).length }}</strong> 个单元
        </div>
        <div class="unit-section" v-for="(chars, unitName) in textbookChars.units" :key="unitName">
          <div class="unit-title">{{ unitName }} ({{ chars.length }}字)</div>
          <div class="char-tags">
            <el-tag
              v-for="c in chars"
              :key="c.id"
              class="char-tag"
              effect="plain"
              closable
              @close="handleDeleteChar(c)"
            >
              <span class="tag-char">{{ c.character }}</span>
              <span class="tag-pinyin" v-if="c.pinyin">{{ c.pinyin }}</span>
            </el-tag>
          </div>
        </div>
        <div class="dialog-actions">
          <el-button type="primary" @click="showImportDialog = true">
            <el-icon><Upload /></el-icon>
            批量导入生字
          </el-button>
        </div>
      </div>
      <div v-else-if="charsLoading" v-loading="true" style="min-height: 200px" />
    </el-dialog>

    <!-- 添加/编辑教材对话框 -->
    <el-dialog v-model="showTextbookDialog" :title="editingTextbook ? '编辑教材' : '添加教材'" width="500px">
      <el-form :model="textbookForm" label-width="90px">
        <el-form-item label="教材名称" required>
          <el-input v-model="textbookForm.name" placeholder="如：人教版语文一年级上册" />
        </el-form-item>
        <el-form-item label="年级" required>
          <el-select v-model="textbookForm.grade" placeholder="选择年级">
            <el-option v-for="g in 6" :key="g" :label="`${g}年级`" :value="g" />
          </el-select>
        </el-form-item>
        <el-form-item label="学期" required>
          <el-select v-model="textbookForm.semester" placeholder="选择学期">
            <el-option label="上册" value="上" />
            <el-option label="下册" value="下" />
          </el-select>
        </el-form-item>
        <el-form-item label="出版社">
          <el-input v-model="textbookForm.publisher" placeholder="默认：人教版" />
        </el-form-item>
        <el-form-item label="课标要求字数">
          <el-input-number v-model="textbookForm.total_required" :min="0" :max="1000" />
          <span class="form-hint">该年级学期课标要求认识的总字数</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showTextbookDialog = false">取消</el-button>
        <el-button type="primary" @click="handleSaveTextbook" :loading="saving">保存</el-button>
      </template>
    </el-dialog>

    <!-- 批量导入生字对话框 -->
    <el-dialog v-model="showImportDialog" title="批量导入生字" width="600px">
      <div class="batch-help">
        <p>请输入生字信息，每行一个字，格式：</p>
        <code>汉字,拼音,笔画数,部首,结构,单元,组词1/组词2</code>
        <p>示例：天,tiān,4,一,独体,第1课,天空/天上</p>
      </div>
      <el-input
        type="textarea"
        v-model="importText"
        :rows="12"
        placeholder="天,tiān,4,一,独体,第1课,天空/天上&#10;地,dì,6,土,左右,第1课,土地/大地"
      />
      <template #footer>
        <el-button @click="showImportDialog = false">取消</el-button>
        <el-button type="primary" @click="handleImportChars" :loading="saving">导入</el-button>
      </template>
    </el-dialog>

    <!-- 标准字表对话框 -->
    <el-dialog v-model="showStandardDialog" :title="currentStandardTextbook ? `${currentStandardTextbook.name} - 标准字表` : ''" width="800px" top="5vh">
      <!-- 已有标准字表 -->
      <div v-if="standardChars" class="standard-chars-view">
        <div class="chars-summary">
          标准字表共 <strong>{{ standardChars.total_count }}</strong> 字，
          分 <strong>{{ Object.keys(standardChars.units).length }}</strong> 个单元
        </div>
        <div class="unit-section" v-for="(chars, unitName) in standardChars.units" :key="unitName">
          <div class="unit-title">{{ unitName }} ({{ chars.length }}字)</div>
          <div class="char-tags">
            <el-tag
              v-for="c in chars"
              :key="c.id"
              class="char-tag"
              effect="plain"
              closable
              @close="handleDeleteStandardChar(c.id!)"
            >
              <span class="tag-char">{{ c.character }}</span>
              <span v-if="c.is_required_write" class="write-badge">写</span>
            </el-tag>
          </div>
        </div>
      </div>
      <div v-else-if="standardLoading" v-loading="true" style="min-height:200px" />
      <div v-else class="empty-hint">该教材尚未设置标准字表</div>

      <!-- 设置/追加区域 -->
      <el-divider>设置标准字表</el-divider>
      <div class="batch-help">
        <p>每行一个字，格式：<code>汉字,单元,认/写</code>（单元和认写可省略）</p>
        <p>示例：天,第1课,写</p>
        <p style="color:#e6a23c">⚠️「设置」会清空已有字表，「追加」仅添加新字</p>
      </div>
      <el-input
        type="textarea"
        v-model="standardImportText"
        :rows="8"
        placeholder="天,第1课,写&#10;地,第1课,写&#10;人,第1课,认"
      />
      <template #footer>
        <el-button @click="showStandardDialog = false">关闭</el-button>
        <el-button type="warning" @click="handleAppendStandardChars" :loading="standardLoading">追加</el-button>
        <el-button type="danger" @click="handleSetStandardChars" :loading="standardLoading">覆盖设置</el-button>
      </template>
    </el-dialog>

    <!-- 覆盖率对话框 -->
    <el-dialog v-model="showCoverageDialog" :title="coverageData ? `${coverageData.textbook.name} - 覆盖率分析` : ''" width="600px">
      <div v-if="coverageData">
        <!-- 统计卡片 -->
        <div class="coverage-stats">
          <div class="stat-card">
            <div class="stat-label">标准字表</div>
            <div class="stat-value">{{ coverageData.standard_count }}</div>
            <div class="stat-unit">字</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">已导入</div>
            <div class="stat-value" style="color:#67c23a">{{ coverageData.matched_count }}</div>
            <div class="stat-unit">字</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">未导入</div>
            <div class="stat-value" style="color:#f56c6c">{{ coverageData.missing_count }}</div>
            <div class="stat-unit">字</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">覆盖率</div>
            <div class="stat-value" :style="{color: coverageData.coverage_rate >= 80 ? '#67c23a' : coverageData.coverage_rate >= 50 ? '#e6a23c' : '#f56c6c'}">
              {{ coverageData.coverage_rate }}%
            </div>
            <el-progress :percentage="coverageData.coverage_rate" :stroke-width="10" style="margin-top:4px" />
          </div>
        </div>

        <!-- 缺字列表 -->
        <div v-if="coverageData.missing_characters.length > 0" class="missing-section">
          <h4>未导入的生字（{{ coverageData.missing_characters.length }}字）</h4>
          <div class="char-tags">
            <el-tag v-for="c in coverageData.missing_characters" :key="c.character" class="char-tag" effect="plain" type="danger">
              <span class="tag-char">{{ c.character }}</span>
              <span class="tag-pinyin" v-if="c.unit">{{ c.unit }}</span>
            </el-tag>
          </div>
        </div>
        <div v-else class="empty-hint" style="color:#67c23a"> 标准字表已全部导入！</div>
      </div>
      <div v-else-if="coverageLoading" v-loading="true" style="min-height:200px" />
      <template #footer>
        <el-button @click="showCoverageDialog = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { Plus, Upload } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import {
  adminListTextbooks,
  adminCreateTextbook,
  adminUpdateTextbook,
  adminDeleteTextbook,
  adminGetTextbookCharacters,
  adminImportTextbookCharacters,
  adminDeleteCharacter,
  adminGetGradeStats,
  adminGetStandardChars,
  adminSetStandardChars,
  adminAppendStandardChars,
  adminDeleteStandardChar,
  adminGetCoverage,
} from '@/api/characters'
import type { Textbook, TextbookCharactersResponse, GradeStatsItem, TextbookCharacter, StandardCharListResponse, CoverageResponse, StandardCharItem } from '@/api/characters'

// 筛选
const filters = reactive({
  grade: undefined as number | undefined,
  semester: undefined as string | undefined,
})

// 数据
const textbooks = ref<Textbook[]>([])
const gradeStats = ref<GradeStatsItem[]>([])
const loading = ref(false)

// 教材表单
const showTextbookDialog = ref(false)
const editingTextbook = ref<Textbook | null>(null)
const saving = ref(false)
const textbookForm = reactive({
  name: '',
  grade: 1,
  semester: '上',
  publisher: '人教版',
  total_required: 0,
})

// 生字查看
const showCharsDialog = ref(false)
const currentTextbook = ref<Textbook | null>(null)
const textbookChars = ref<TextbookCharactersResponse | null>(null)
const charsLoading = ref(false)

// 批量导入
const showImportDialog = ref(false)
const importText = ref('')

// 标准字表
const showStandardDialog = ref(false)
const currentStandardTextbook = ref<Textbook | null>(null)
const standardChars = ref<StandardCharListResponse | null>(null)
const standardLoading = ref(false)
const standardImportText = ref('')

// 覆盖率
const showCoverageDialog = ref(false)
const coverageData = ref<CoverageResponse | null>(null)
const coverageLoading = ref(false)

function filterByTextbook(grade: number, semester: string) {
  filters.grade = grade
  filters.semester = semester === 'upper' ? '上' : '下'
  loadTextbooks()
}

async function loadTextbooks() {
  loading.value = true
  try {
    textbooks.value = await adminListTextbooks({
      grade: filters.grade,
      semester: filters.semester,
    })
  } catch (error) {
    console.error('Failed to load textbooks:', error)
    ElMessage.error('加载教材列表失败')
  } finally {
    loading.value = false
  }
}

async function loadGradeStats() {
  try {
    gradeStats.value = await adminGetGradeStats()
  } catch (error) {
    console.error('Failed to load grade stats:', error)
  }
}

function showAddTextbookDialog() {
  editingTextbook.value = null
  Object.assign(textbookForm, { name: '', grade: 1, semester: '上', publisher: '人教版', total_required: 0 })
  showTextbookDialog.value = true
}

function showEditTextbookDialog(row: Textbook) {
  editingTextbook.value = row
  Object.assign(textbookForm, {
    name: row.name,
    grade: row.grade,
    semester: row.semester_display === 'upper' ? '上' : '下',
    publisher: row.publisher,
    total_required: 0,
  })
  showTextbookDialog.value = true
}

async function handleSaveTextbook() {
  if (!textbookForm.name) {
    ElMessage.warning('请输入教材名称')
    return
  }
  saving.value = true
  try {
    if (editingTextbook.value) {
      await adminUpdateTextbook(editingTextbook.value.id, {
        name: textbookForm.name,
        grade: textbookForm.grade,
        semester: textbookForm.semester,
        publisher: textbookForm.publisher,
      })
      ElMessage.success('教材更新成功')
    } else {
      await adminCreateTextbook({
        name: textbookForm.name,
        grade: textbookForm.grade,
        semester: textbookForm.semester,
        publisher: textbookForm.publisher,
        total_required: textbookForm.total_required,
      })
      ElMessage.success('教材创建成功')
    }
    showTextbookDialog.value = false
    loadTextbooks()
    loadGradeStats()
  } catch (error) {
    console.error('Failed to save textbook:', error)
    ElMessage.error('保存教材失败')
  } finally {
    saving.value = false
  }
}

async function handleDeleteTextbook(row: Textbook) {
  try {
    await ElMessageBox.confirm(`确定要删除教材"${row.name}"吗？`, '确认删除', { type: 'warning' })
    await adminDeleteTextbook(row.id)
    ElMessage.success('教材已删除')
    loadTextbooks()
    loadGradeStats()
  } catch (error: any) {
    if (error !== 'cancel') {
      const msg = error?.response?.data?.detail || '删除失败'
      ElMessage.error(msg)
    }
  }
}

async function viewTextbookChars(row: Textbook) {
  currentTextbook.value = row
  charsLoading.value = true
  showCharsDialog.value = true
  textbookChars.value = null
  try {
    textbookChars.value = await adminGetTextbookCharacters(row.id)
  } catch (error) {
    console.error('Failed to load textbook chars:', error)
    ElMessage.error('加载生字失败')
  } finally {
    charsLoading.value = false
  }
}

async function handleDeleteChar(c: TextbookCharacter) {
  try {
    await ElMessageBox.confirm(`确定要删除生字"${c.character}"吗？`, '确认删除', { type: 'warning' })
    await adminDeleteCharacter(c.id)
    ElMessage.success('生字已删除')
    // 重新加载
    if (currentTextbook.value) {
      textbookChars.value = await adminGetTextbookCharacters(currentTextbook.value.id)
    }
    loadTextbooks()
    loadGradeStats()
  } catch (error: any) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

async function handleImportChars() {
  if (!importText.value.trim()) {
    ElMessage.warning('请输入生字信息')
    return
  }
  if (!currentTextbook.value) return

  saving.value = true
  try {
    const chars = importText.value.trim().split('\n').map(line => {
      const parts = line.trim().split(',')
      return {
        grade: currentTextbook.value!.grade,
        semester: currentTextbook.value!.semester_display,
        character: parts[0]?.trim() || '',
        pinyin: parts[1]?.trim() || undefined,
        stroke_count: parts[2] ? parseInt(parts[2]) : undefined,
        radical: parts[3]?.trim() || undefined,
        structure: parts[4]?.trim() || undefined,
        unit: parts[5]?.trim() || undefined,
        words: parts[6] ? parts[6].split('/').map(w => w.trim()) : [],
      }
    }).filter(c => c.character)

    const result = await adminImportTextbookCharacters(currentTextbook.value.id, chars)
    ElMessage.success(result.message || `成功导入${result.created}个生字`)
    showImportDialog.value = false
    importText.value = ''
    // 刷新
    textbookChars.value = await adminGetTextbookCharacters(currentTextbook.value.id)
    loadTextbooks()
    loadGradeStats()
  } catch (error) {
    console.error('Failed to import chars:', error)
    ElMessage.error('导入失败')
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  loadTextbooks()
  loadGradeStats()
})

// ============ 标准字表功能 ============

async function viewStandardChars(row: Textbook) {
  currentStandardTextbook.value = row
  standardLoading.value = true
  showStandardDialog.value = true
  standardChars.value = null
  standardImportText.value = ''
  try {
    standardChars.value = await adminGetStandardChars(row.id)
  } catch (error) {
    console.error('Failed to load standard chars:', error)
    ElMessage.error('加载标准字表失败')
  } finally {
    standardLoading.value = false
  }
}

async function handleSetStandardChars() {
  if (!standardImportText.value.trim() || !currentStandardTextbook.value) {
    ElMessage.warning('请输入标准字表')
    return
  }
  standardLoading.value = true
  try {
    const chars: StandardCharItem[] = standardImportText.value.trim().split('\n').map((line, idx) => {
      const parts = line.trim().split(',')
      return {
        character: parts[0]?.trim() || '',
        unit: parts[1]?.trim() || undefined,
        order_index: idx,
        is_required_write: parts[2]?.trim() === '写',
      }
    }).filter(c => c.character)

    await adminSetStandardChars(currentStandardTextbook.value.id, chars)
    ElMessage.success(`标准字表已设置，共${chars.length}字`)
    showStandardDialog.value = false
    standardImportText.value = ''
    loadTextbooks()
  } catch (error) {
    console.error('Failed to set standard chars:', error)
    ElMessage.error('设置标准字表失败')
  } finally {
    standardLoading.value = false
  }
}

async function handleAppendStandardChars() {
  if (!standardImportText.value.trim() || !currentStandardTextbook.value) {
    ElMessage.warning('请输入要追加的生字')
    return
  }
  standardLoading.value = true
  try {
    const chars: StandardCharItem[] = standardImportText.value.trim().split('\n').map((line, idx) => {
      const parts = line.trim().split(',')
      return {
        character: parts[0]?.trim() || '',
        unit: parts[1]?.trim() || undefined,
        order_index: idx,
        is_required_write: parts[2]?.trim() === '写',
      }
    }).filter(c => c.character)

    const result = await adminAppendStandardChars(currentStandardTextbook.value.id, chars)
    ElMessage.success(result.message || `新增${chars.length}字`)
    showStandardDialog.value = false
    standardImportText.value = ''
    loadTextbooks()
  } catch (error) {
    console.error('Failed to append standard chars:', error)
    ElMessage.error('追加失败')
  } finally {
    standardLoading.value = false
  }
}

async function handleDeleteStandardChar(charId: string) {
  if (!currentStandardTextbook.value) return
  try {
    await adminDeleteStandardChar(currentStandardTextbook.value.id, charId)
    ElMessage.success('已从标准字表移除')
    // 刷新
    standardChars.value = await adminGetStandardChars(currentStandardTextbook.value.id)
    loadTextbooks()
  } catch (error) {
    ElMessage.error('删除失败')
  }
}

// ============ 覆盖率功能 ============

async function viewCoverage(row: Textbook) {
  coverageLoading.value = true
  showCoverageDialog.value = true
  coverageData.value = null
  try {
    coverageData.value = await adminGetCoverage(row.id)
  } catch (error) {
    console.error('Failed to load coverage:', error)
    ElMessage.error('加载覆盖率失败')
  } finally {
    coverageLoading.value = false
  }
}
</script>

<style scoped>
.character-management {
  max-width: 1280px;
  margin: 0 auto;
}

.grade-cards {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.grade-card {
  background: var(--bg-secondary);
  border-radius: var(--radius-lg);
  padding: 16px 24px;
  text-align: center;
  cursor: pointer;
  transition: border-color var(--transition-fast), transform var(--transition-fast);
  min-width: 100px;
  border: 1px solid var(--border-light);
  font: inherit;
  color: inherit;
}

.grade-card:hover {
  transform: translateY(-2px);
  border-color: var(--color-primary);
}

.grade-label {
  font-size: 13px;
  color: var(--text-secondary);
  margin-bottom: 4px;
}

.grade-count {
  font-size: 28px;
  font-weight: bold;
  color: var(--color-primary);
}

.grade-unit {
  font-size: 12px;
  color: var(--text-tertiary);
}

.filter-bar {
  display: flex;
  gap: 8px;
}

/* 生字详情 */
.textbook-chars {
  max-height: 60vh;
  overflow-y: auto;
}

.chars-summary {
  margin-bottom: 16px;
  padding: 10px 14px;
  background: #f0f9ff;
  border-radius: 8px;
  font-size: 14px;
  color: #555;
}

.unit-section {
  margin-bottom: 16px;
}

.unit-title {
  font-size: 14px;
  font-weight: 600;
  color: #333;
  margin-bottom: 8px;
  padding-bottom: 4px;
  border-bottom: 1px solid #eee;
}

.char-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.char-tag {
  display: flex;
  align-items: center;
  gap: 4px;
}

.tag-char {
  font-size: 16px;
  font-weight: bold;
}

.tag-pinyin {
  font-size: 11px;
  color: #999;
}

.dialog-actions {
  margin-top: 16px;
  padding-top: 12px;
  border-top: 1px solid #eee;
}

/* 批量导入 */
.batch-help {
  margin-bottom: 16px;
  padding: 12px;
  background: #f0f9ff;
  border-radius: 8px;
}

.batch-help p {
  margin: 4px 0;
  font-size: 13px;
  color: #666;
}

.batch-help code {
  background: #e1f0ff;
  padding: 2px 6px;
  border-radius: 4px;
  font-size: 12px;
}

.form-hint {
  margin-left: 8px;
  font-size: 12px;
  color: #999;
}

/* 标准字表 */
.standard-chars-view {
  max-height: 50vh;
  overflow-y: auto;
}

.write-badge {
  margin-left: 2px;
  font-size: 10px;
  color: #f56c6c;
  font-weight: bold;
}

.empty-hint {
  text-align: center;
  color: #999;
  padding: 40px 0;
  font-size: 14px;
}

/* 覆盖率统计卡片 */
.coverage-stats {
  display: flex;
  gap: 16px;
  margin-bottom: 20px;
  flex-wrap: wrap;
}

.stat-card {
  flex: 1;
  min-width: 100px;
  background: #f5f7fa;
  border-radius: 10px;
  padding: 14px;
  text-align: center;
}

.stat-label {
  font-size: 12px;
  color: #999;
  margin-bottom: 4px;
}

.stat-value {
  font-size: 28px;
  font-weight: bold;
  color: #333;
}

.stat-unit {
  font-size: 12px;
  color: #999;
}

.missing-section {
  margin-top: 16px;
}

.missing-section h4 {
  margin: 0 0 10px;
  font-size: 14px;
  color: #f56c6c;
}
</style>
