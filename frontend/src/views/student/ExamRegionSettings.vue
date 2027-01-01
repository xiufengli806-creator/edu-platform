<template>
  <div class="exam-region-page">
    <PageHeader
      title="升学考区"
      description="选定考区后，推荐与知识地图按本考区规则瞄准。全文政策后议，这里只做轻量配置。"
    >
      <template #actions>
        <el-button plain @click="$router.push({ name: 'StudentLearningLoops' })">我的学习闭环</el-button>
      </template>
    </PageHeader>

    <PanelCard title="当前考区" v-loading="loading">
      <div class="current-row" v-if="myRegion">
        <div>
          <div class="region-name">{{ myRegion.region?.name_zh || myRegion.region_id }}</div>
          <div class="region-meta">
            学年 {{ myRegion.year_id }}
            <el-tag size="small" style="margin-left: 8px">
              {{ priorityLabel(myRegion.region?.priority) }}
            </el-tag>
          </div>
        </div>
      </div>

      <div class="picker">
        <el-radio-group v-model="selectedRegionId" class="region-radios">
          <el-radio
            v-for="r in regions"
            :key="r.region_id"
            :value="r.region_id"
            :disabled="r.status !== 'active'"
            border
          >
            <span class="radio-title">{{ r.name_zh }}</span>
            <span class="radio-desc">{{ priorityLabel(r.priority) }} · {{ r.notes || '' }}</span>
          </el-radio>
        </el-radio-group>
        <el-button type="primary" :loading="saving" :disabled="!selectedRegionId" @click="saveRegion">
          保存考区
        </el-button>
      </div>
    </PanelCard>

    <PanelCard title="本考区中考口径（草稿）" v-if="zhongkao">
      <div class="profile-grid">
        <div class="profile-item">
          <span class="label">规则档</span>
          <span>{{ zhongkao.profile_id }}</span>
        </div>
        <div class="profile-item">
          <span class="label">状态</span>
          <el-tag size="small" :type="zhongkao.status === 'active' ? 'success' : 'warning'">
            {{ zhongkao.status }}
          </el-tag>
        </div>
        <div class="profile-item" v-if="zhongkao.score_scheme?.total">
          <span class="label">总分</span>
          <span>{{ zhongkao.score_scheme.total }}</span>
        </div>
        <div class="profile-item" v-if="zhongkao.subject_scheme?.label_zh">
          <span class="label">科目口径</span>
          <span>{{ zhongkao.subject_scheme.label_zh }}</span>
        </div>
      </div>
      <p class="hint">人工终核前均为 draft，不影响你先练闭环；主路径推荐会尽量按已有范围映射过滤。</p>
    </PanelCard>

    <PanelCard title="国家层要点（内部对照）" v-if="principles.length">
      <ul class="principle-list">
        <li v-for="p in principles" :key="p.id">
          <strong>{{ p.label_zh }}</strong>
          <span>{{ p.summary }}</span>
        </li>
      </ul>
    </PanelCard>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import {
  getMyRegion,
  getNationalPrinciples,
  listRegions,
  setMyRegion,
  type ExamProfileSummary,
  type RegionInfo,
} from '@/api/policy'

const loading = ref(true)
const saving = ref(false)
const regions = ref<RegionInfo[]>([])
const selectedRegionId = ref('')
const myRegion = ref<Awaited<ReturnType<typeof getMyRegion>> | null>(null)
const principles = ref<{ id: string; label_zh: string; summary: string }[]>([])

const zhongkao = computed<ExamProfileSummary | null>(() => myRegion.value?.resolved_zhongkao || null)

function priorityLabel(p?: string) {
  if (p === 'primary') return '主服务'
  if (p === 'secondary') return '辅服务'
  if (p === 'benchmark') return '风向标对照'
  return p || ''
}

async function load() {
  loading.value = true
  try {
    const [regionCatalog, mine, nat] = await Promise.all([
      listRegions(),
      getMyRegion(),
      getNationalPrinciples().catch(() => ({ principles: [] })),
    ])
    regions.value = regionCatalog.regions || []
    myRegion.value = mine
    selectedRegionId.value = mine.region_id || regionCatalog.default_region_id
    principles.value = nat.principles || []
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '加载考区失败')
  } finally {
    loading.value = false
  }
}

async function saveRegion() {
  if (!selectedRegionId.value) return
  saving.value = true
  try {
    await setMyRegion(selectedRegionId.value, myRegion.value?.year_id || '2025-2026')
    ElMessage.success('考区已更新')
    await load()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.exam-region-page {
  padding: 16px 20px 40px;
  max-width: 880px;
  margin: 0 auto;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.current-row {
  margin-bottom: 16px;
}

.region-name {
  font-size: 20px;
  font-weight: 600;
}

.region-meta {
  margin-top: 6px;
  color: var(--text-secondary);
  font-size: 13px;
}

.picker {
  display: flex;
  flex-direction: column;
  gap: 14px;
  align-items: flex-start;
}

.region-radios {
  display: flex;
  flex-direction: column;
  gap: 10px;
  width: 100%;
}

.region-radios :deep(.el-radio) {
  height: auto;
  padding: 10px 14px;
  margin: 0;
  width: 100%;
}

.radio-title {
  display: block;
  font-weight: 600;
}

.radio-desc {
  display: block;
  font-size: 12px;
  color: var(--text-tertiary);
  white-space: normal;
  line-height: 1.4;
  margin-top: 2px;
}

.profile-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px 16px;
}

.profile-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 14px;
}

.profile-item .label {
  font-size: 12px;
  color: var(--text-tertiary);
}

.hint {
  margin-top: 12px;
  font-size: 13px;
  color: var(--text-secondary);
}

.principle-list {
  margin: 0;
  padding-left: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.principle-list li {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 13px;
  color: var(--text-secondary);
}

.principle-list strong {
  color: var(--text-primary);
}

@media (max-width: 640px) {
  .profile-grid {
    grid-template-columns: 1fr;
  }
}
</style>
