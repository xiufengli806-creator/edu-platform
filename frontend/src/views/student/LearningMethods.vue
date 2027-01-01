<template>
  <div class="methods-page">
    <PageHeader title="学习方法库" description="按你遇到的问题查找做法和经验" />

    <el-tabs v-model="activeTab">
      <el-tab-pane label="按人看方法" name="people" lazy>
        <LearningMethodPeople />
      </el-tab-pane>
      <el-tab-pane label="学习方法问答" name="ask" lazy>
        <LearningMethodAsk />
      </el-tab-pane>
      <el-tab-pane label="按问题搜索" name="search">
        <form class="search" @submit.prevent="search">
          <el-input v-model="query" maxlength="100" aria-label="学习问题" placeholder="例如：错题、阅读、做不完" />
          <el-select v-model="spaceId" aria-label="来源空间" @change="search">
            <el-option label="全部来源" value="" />
            <el-option v-for="space in spaces" :key="space.id" :label="space.name" :value="space.id" />
          </el-select>
          <el-select v-model="checkpointType" aria-label="卡点类型" @change="search" style="width: 120px">
            <el-option label="全部类型" value="" />
            <el-option label="概念" value="concept" />
            <el-option label="联系" value="link" />
            <el-option label="熟练" value="fluency" />
            <el-option label="迁移" value="transfer" />
          </el-select>
          <el-button type="primary" native-type="submit">搜索</el-button>
          <el-button native-type="button" @click="clearFilters">清除筛选</el-button>
        </form>

        <p v-if="loading" role="status">正在查找方法…</p>
        <div v-else-if="failed" role="alert">
          方法库加载失败 <el-button link type="primary" @click="load">重试</el-button>
        </div>
        <el-empty v-else-if="!methods.length" description="没有找到匹配的方法，可以换个词再搜。" />
        <div v-else class="methods-grid">
          <LearningMethodCard v-for="method in methods" :key="method.id" :method="method" />
        </div>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import PageHeader from '@/components/common/PageHeader.vue'
import { getLearningMethods, type LearningMethod } from '@/api/learningMethods'

import LearningMethodCard from './LearningMethodCard.vue'
import LearningMethodPeople from './LearningMethodPeople.vue'
import LearningMethodAsk from './LearningMethodAsk.vue'

const route = useRoute()
const activeTab = ref(
  route.query.q || route.query.space || route.query.checkpoint_type ? 'search' : 'people',
)
const router = useRouter()
const query = ref('')
const spaceId = ref('')
const checkpointType = ref('')
const methods = ref<LearningMethod[]>([])
const spaces = ref<Awaited<ReturnType<typeof getLearningMethods>>['spaces']>([])
const loading = ref(false)
const failed = ref(false)
let activeRequest: AbortController | undefined

async function load() {
  activeRequest?.abort()
  const controller = new AbortController()
  activeRequest = controller
  loading.value = true
  failed.value = false
  try {
    const result = await getLearningMethods(
      query.value,
      spaceId.value,
      controller.signal,
      checkpointType.value,
    )
    if (controller.signal.aborted) return
    methods.value = result.items
    spaces.value = result.spaces
  } catch {
    if (!controller.signal.aborted) failed.value = true
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}

watch(() => [route.query.q, route.query.space, route.query.checkpoint_type], ([q, space, ct]) => {
  if (q || space || ct) activeTab.value = 'search'
  query.value = typeof q === 'string' ? q.slice(0, 100) : ''
  spaceId.value = typeof space === 'string' ? space.slice(0, 100) : ''
  checkpointType.value = typeof ct === 'string' ? ct.slice(0, 40) : ''
  void load()
}, { immediate: true })

function search() {
  const q = query.value.trim()
  if (
    q === (route.query.q ?? '')
    && spaceId.value === (route.query.space ?? '')
    && checkpointType.value === (route.query.checkpoint_type ?? '')
  ) {
    void load()
    return
  }
  void router.replace({ name: 'StudentLearningMethods', query: {
    q: q || undefined,
    space: spaceId.value || undefined,
    checkpoint_type: checkpointType.value || undefined,
  } })
}

function clearFilters() {
  query.value = ''
  spaceId.value = ''
  checkpointType.value = ''
  search()
}


onBeforeUnmount(() => activeRequest?.abort())
</script>

<style scoped>
.search { display: flex; flex-wrap: wrap; gap: 8px; margin-block: 16px 22px; }
.search .el-input { width: min(100%, 320px); }
.search .el-select { width: 160px; }
.search .el-button { margin-left: 0; }
.methods-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 360px), 1fr)); gap: 16px; }
</style>
