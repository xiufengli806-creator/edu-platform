<template>
  <div class="math-practice-home">
    <LearnHubHeader title="数学随手练" description="选知识点，做几道题巩固">
      <template #icon>
        <el-icon><EditPen /></el-icon>
      </template>
    </LearnHubHeader>

    <div class="grade-section">
      <div class="grade-tabs">
        <button
          v-for="g in 6"
          :key="g"
          type="button"
          :class="['grade-tab', { active: selectedGrade === g }]"
          @click="selectGrade(g)"
        >
          {{ g }}年级
        </button>
      </div>
    </div>

    <div class="kp-list" v-loading="loadingKps">
      <div v-if="knowledgePoints.length === 0 && !loadingKps" class="empty-tip">
        暂无该年级的知识点数据
      </div>
      <button
        v-for="kp in knowledgePoints"
        :key="kp.id"
        type="button"
        :class="['kp-item', { selected: selectedKpIds.includes(kp.id) }]"
        @click="toggleKp(kp.id)"
      >
        <span class="kp-name">{{ kp.name }}</span>
        <span class="kp-unit">{{ kp.unit }}</span>
      </button>
    </div>

    <div class="bottom-bar" v-if="selectedKpIds.length > 0">
      <div class="selected-info">
        已选 <b>{{ selectedKpIds.length }}</b> 个知识点
      </div>
      <el-button type="primary" size="large" @click="startPractice" :loading="starting">
        开始练习
      </el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { EditPen } from '@element-plus/icons-vue'
import request from '@/utils/request'
import { playClickSound } from '@/utils/soundEffects'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'

const router = useRouter()
const route = useRoute()
const selectedGrade = ref(1)
const knowledgePoints = ref<any[]>([])
const selectedKpIds = ref<string[]>([])
const loadingKps = ref(false)
const starting = ref(false)
const loopKp = typeof route.query.kp === 'string' ? route.query.kp : ''
const fromLoop = route.query.from === 'loop' || route.query.from === 'loop_retest'
let loopAutoStarted = false

function selectGrade(g: number) {
  playClickSound()
  selectedGrade.value = g
  selectedKpIds.value = []
}

async function loadKnowledgePoints() {
  loadingKps.value = true
  try {
    const levelPrefixes: Record<number, string[]> = {
      1: ['一年上'],
      2: ['一年下'],
      3: ['二年上'],
      4: ['二年下'],
      5: ['三年上'],
      6: ['三年下'],
    }
    const prefixes = levelPrefixes[selectedGrade.value] || ['一年上']
    const res = await request.get('/api/v1/knowledge-points', {
      params: { subject: 'MA' },
    })
    const allKps = res.data.items || res.data || []
    let filtered = allKps.filter((kp: any) =>
      prefixes.some(p => kp.level?.startsWith(p) || kp.level === p)
    )
    // 闭环入口：若带 kp，保证该点可见并预选
    if (loopKp) {
      const hit = allKps.find((kp: any) => kp.id === loopKp)
      if (hit && !filtered.some((kp: any) => kp.id === loopKp)) {
        filtered = [hit, ...filtered]
      }
      if (hit && !selectedKpIds.value.includes(loopKp)) {
        selectedKpIds.value = [loopKp]
      }
    }
    knowledgePoints.value = filtered
    // 闭环入口：预选后自动开练（会话就绪）
    if (fromLoop && loopKp && selectedKpIds.value.includes(loopKp) && !loopAutoStarted) {
      loopAutoStarted = true
      await startPractice()
    }
  } catch (e) {
    console.warn('加载知识点失败', e)
    knowledgePoints.value = []
  } finally {
    loadingKps.value = false
  }
}

function toggleKp(id: string) {
  playClickSound()
  const idx = selectedKpIds.value.indexOf(id)
  if (idx >= 0) {
    selectedKpIds.value.splice(idx, 1)
  } else if (selectedKpIds.value.length < 3) {
    selectedKpIds.value.push(id)
  }
}

async function startPractice() {
  starting.value = true
  playClickSound()
  try {
    const res = await request.post('/api/v1/math/practice/create', {
      knowledge_point_ids: selectedKpIds.value,
      question_count: 5,
      grade: selectedGrade.value,
    })
    const sessionId = res.data.session_id
    router.push(`/student/math/practice/${sessionId}`)
  } catch (e) {
    console.error('创建练习失败', e)
  } finally {
    starting.value = false
  }
}

watch(selectedGrade, loadKnowledgePoints)
onMounted(loadKnowledgePoints)
</script>

<style scoped>
.math-practice-home {
  max-width: 640px;
  margin: 0 auto;
  padding: 4px 0 100px;
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.grade-tabs {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.grade-tab {
  padding: 8px 14px;
  border: 1px solid var(--border-base);
  border-radius: var(--radius-md);
  background: var(--bg-primary);
  color: var(--text-secondary);
  cursor: pointer;
  font: inherit;
  font-size: 13px;
  transition: border-color var(--transition-fast), background var(--transition-fast), color var(--transition-fast);
}

.grade-tab.active {
  border-color: var(--color-primary);
  background: color-mix(in srgb, var(--color-primary) 12%, var(--bg-primary));
  color: var(--color-primary);
  font-weight: 600;
}

.kp-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  min-height: 200px;
}

.kp-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
  padding: 12px 16px;
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  background: var(--bg-primary);
  cursor: pointer;
  text-align: left;
  font: inherit;
  color: inherit;
  transition: border-color var(--transition-fast), background var(--transition-fast);
}

.kp-item.selected {
  border-color: var(--color-primary);
  background: color-mix(in srgb, var(--color-primary) 10%, var(--bg-primary));
}

.kp-name {
  font-size: 14px;
  color: var(--text-primary);
}

.kp-unit {
  font-size: 12px;
  color: var(--text-tertiary);
}

.empty-tip {
  text-align: center;
  color: var(--text-tertiary);
  padding: 40px 0;
  font-size: 14px;
}

.bottom-bar {
  position: fixed;
  bottom: 0;
  left: 0;
  right: 0;
  background: var(--bg-primary);
  border-top: 1px solid var(--border-light);
  padding: 12px 16px;
  padding-bottom: calc(12px + env(safe-area-inset-bottom));
  display: flex;
  justify-content: space-between;
  align-items: center;
  max-width: 640px;
  margin: 0 auto;
  z-index: 20;
}

.selected-info {
  font-size: 14px;
  color: var(--text-secondary);
}
</style>
