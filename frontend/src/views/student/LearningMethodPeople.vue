<template>
  <div v-if="profiles.length" class="intake-filter" aria-label="人物录入状态">
    <el-button :type="showPending ? 'default' : 'primary'" @click="showPending = false">人物 {{ readyProfiles.length }}</el-button>
    <el-button :type="showPending ? 'primary' : 'default'" @click="showPending = true">身份待核 {{ pendingProfiles.length }}</el-button>
  </div>
  <div v-if="visibleProfiles.length" class="profile-list">
    <RouterLink
      v-for="profile in visibleProfiles" :key="profile.id" class="profile-link"
      :to="{ name: 'StudentInterviewProfile', params: { profileId: profile.id } }"
    >
      <span class="initial" aria-hidden="true">{{ profile.name.slice(0, 1) }}</span>
      <span><strong>{{ profile.name }}</strong> <small v-if="profile.intake_status === 'named_pending'">姓名待核</small><span class="summary">{{ profile.summary }}</span></span>
      <span class="view-profile">{{ profile.intake_status ? '查看记录' : '查看画像' }} →</span>
    </RouterLink>
  </div>
  <p v-if="profilesFailed" role="alert">
    人物画像加载失败 <el-button link type="primary" @click="loadProfiles">重试</el-button>
  </p>
  <p v-if="loading" role="status">正在读取人物汇总…</p>
  <p v-else-if="failed" role="alert">
    人物汇总加载失败 <el-button link type="primary" @click="load">重试</el-button>
  </p>
  <el-empty v-else-if="!people.length && !profiles.length" description="还没有人物汇总" />
  <div v-else class="people">
    <details v-for="person in people" :key="person.id">
      <summary>{{ person.name }} <el-tag v-if="person.identity_status === 'pending'" effect="plain">身份待确认</el-tag></summary>
      <p>{{ person.summary }}</p>
      <div class="cards">
        <LearningMethodCard v-for="method in person.methods" :key="method.id" :method="method" />
      </div>
    </details>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { getInterviewProfiles, getMethodPeople, type InterviewProfileSummary, type MethodPerson } from '@/api/learningMethods'
import LearningMethodCard from './LearningMethodCard.vue'

const people = ref<MethodPerson[]>([])
const loading = ref(true)
const failed = ref(false)
const controller = new AbortController()

async function load() {
  loading.value = true
  failed.value = false
  try {
    people.value = await getMethodPeople(controller.signal)
  } catch {
    if (!controller.signal.aborted) failed.value = true
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}

const profiles = ref<InterviewProfileSummary[]>([])
const profilesFailed = ref(false)
const showPending = ref(false)
const readyProfiles = computed(() => profiles.value.filter(profile => profile.intake_status !== 'identity_pending'))
const pendingProfiles = computed(() => profiles.value.filter(profile => profile.intake_status === 'identity_pending'))
const visibleProfiles = computed(() => showPending.value ? pendingProfiles.value : readyProfiles.value)

async function loadProfiles() {
  profilesFailed.value = false
  try {
    profiles.value = await getInterviewProfiles(controller.signal)
  } catch {
    profilesFailed.value = !controller.signal.aborted
  }
}

onMounted(() => {
  void load()
  void loadProfiles()
})
onBeforeUnmount(() => controller.abort())
</script>

<style scoped>
.people, .cards { display: grid; gap: 12px; }
.people > details { padding: 14px 16px; border: 1px solid var(--el-border-color); border-radius: 8px; }
.people > details > summary { cursor: pointer; font-weight: 600; }
.cards { grid-template-columns: repeat(auto-fit, minmax(min(100%, 320px), 1fr)); }
.intake-filter { margin-top: 12px; }
.profile-list { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 370px), 1fr)); gap: 12px; margin: 12px 0 24px; }
.profile-link { display: grid; grid-template-columns: auto 1fr auto; align-items: start; gap: 12px; padding: 16px; text-decoration: none; color: var(--el-text-color-primary); border: 1px solid var(--el-border-color); border-radius: 8px; background: var(--el-bg-color); }
.profile-link:hover, .profile-link:focus-visible { border-color: var(--el-color-primary); }
.initial { display: grid; place-items: center; width: 36px; height: 36px; border-radius: 8px; color: var(--el-color-primary); background: var(--el-color-primary-light-9); font-weight: 700; }
.summary { display: block; margin-top: 4px; color: var(--el-text-color-secondary); font-size: 14px; line-height: 1.55; }
.view-profile { color: var(--el-color-primary); font-size: 13px; white-space: nowrap; }
</style>
