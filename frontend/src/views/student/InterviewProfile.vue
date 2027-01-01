<template>
  <main class="interview-profile">
    <RouterLink :to="{ name: 'StudentLearningMethods' }" class="back">← 返回学习方法库</RouterLink>
    <p v-if="loading" role="status">正在读取人物画像…</p>
    <p v-else-if="!profile" role="alert">
      人物画像加载失败 <el-button link type="primary" @click="load">重试</el-button>
    </p>
    <template v-else>
      <InterviewAudio
        v-if="selectedEntry"
        :profile-id="profile.id"
        :entry="selectedEntry"
        :source-index="sourceIndex"
        @close="closeExcerpt"
      />
      <div v-show="!selectedEntry">
        <header class="profile-title">
          <span class="initial" aria-hidden="true">{{ profile.name.slice(0, 1) }}</span>
          <h1>{{ profile.name }}</h1>
        </header>
        <p v-if="profile.intake_status" class="draft-note">初步录入 · {{ profile.intake_status === 'identity_pending' ? '身份待核' : '姓名待回听核对' }}。下方为自动转写片段，可能含主持人提问。</p>
        <section v-if="profile.background.length" class="panel">
          <h2>{{ profile.intake_status ? '访谈开场' : '个人背景' }}</h2>
          <ul><li v-for="line in profile.background" :key="line">{{ line }}</li></ul>
        </section>
        <section v-if="profile.portrait.length" class="panel">
          <h2>个人画像</h2>
          <dl class="portrait">
            <div v-for="item in profile.portrait" :key="item.label">
              <dt>{{ item.label }}</dt><dd>{{ item.text }}</dd>
            </div>
          </dl>
        </section>
        <section v-if="subjects.length" class="panel">
          <h2>学科学习</h2>
          <div class="subjects" aria-label="选择科目">
            <button v-for="subject in subjects" :key="subject" type="button"
              :aria-pressed="activeSubject === subject" @click="selectedSubject = subject">{{ subject }}</button>
          </div>
          <article v-for="entry in subjectEntries" :id="`interview-entry-${entry.id}`" :key="entry.id" class="entry">
            <h3>{{ entry.title }}</h3>
            <p>{{ entry.body }}</p>
            <aside v-if="entry.insight" class="insight">
              <strong>给我的启发</strong><p>{{ entry.insight }}</p>
            </aside>
            <div class="sources">
              <el-button v-for="(source, index) in entry.sources" :key="index" type="primary" plain
                @click="openExcerpt(entry.id, index)">回听原访谈 {{ formatTime(source.start) }}–{{ formatTime(source.end) }}</el-button>
            </div>
          </article>
        </section>
        <section v-if="experiences.length" class="panel">
          <h2>{{ profile.intake_status ? '学习片段' : '学习经历' }}</h2>
          <details v-for="entry in experiences" :id="`interview-entry-${entry.id}`" :key="entry.id" class="entry" open>
            <summary>{{ entry.title }}</summary>
            <p>{{ entry.body }}</p>
            <div class="sources">
              <el-button v-for="(source, index) in entry.sources" :key="index" type="primary" plain
                @click="openExcerpt(entry.id, index)">回听原访谈 {{ formatTime(source.start) }}–{{ formatTime(source.end) }}</el-button>
            </div>
          </details>
        </section>
      </div>
    </template>
  </main>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getInterviewProfile, type InterviewProfile } from '@/api/learningMethods'
import InterviewAudio from './InterviewAudio.vue'

const route = useRoute()
const router = useRouter()
const profile = ref<InterviewProfile>()
const loading = ref(true)
const retry = ref(0)
const selectedSubject = ref('')
let returnFocus: HTMLElement | undefined

const profileId = computed(() => String(route.params.profileId))
const selectedEntry = computed(() => profile.value?.entries.find(entry => entry.id === route.query.entry))
const sourceIndex = computed(() => {
  const value = route.query.source
  return typeof value === 'string' && /^\d+$/.test(value) ? Number(value) : 0
})
const subjects = computed(() => [...new Set(profile.value?.entries.flatMap(entry => entry.subject ? [entry.subject] : []))])
const activeSubject = computed(() => subjects.value.includes(selectedSubject.value) ? selectedSubject.value : subjects.value[0])
const subjectEntries = computed(() => profile.value?.entries.filter(entry => entry.subject === activeSubject.value) ?? [])
const experiences = computed(() => profile.value?.entries.filter(entry => entry.subject === null) ?? [])

watch([profileId, retry], async ([id], _, onCleanup) => {
  const controller = new AbortController()
  onCleanup(() => controller.abort())
  loading.value = true
  profile.value = undefined
  selectedSubject.value = ''
  try {
    const result = await getInterviewProfile(id, controller.signal)
    if (!controller.signal.aborted) profile.value = result
  } catch {
    if (!controller.signal.aborted) profile.value = undefined
  } finally {
    if (!controller.signal.aborted) loading.value = false
  }
}, { immediate: true })

function load() {
  retry.value++
}

function formatTime(seconds: number) {
  return [Math.floor(seconds / 60), seconds % 60].map(value => String(value).padStart(2, '0')).join(':')
}

async function openExcerpt(entry: string, source: number) {
  const active = document.activeElement
  returnFocus = active instanceof HTMLElement ? active : undefined
  await router.push({ query: { entry, source } })
}

async function closeExcerpt() {
  const entry = selectedEntry.value
  if (entry?.subject) selectedSubject.value = entry.subject
  if (returnFocus) router.back()
  else await router.replace({ query: {} })
}

watch(selectedEntry, async (entry, previous) => {
  await nextTick()
  if (entry) {
    document.getElementById('interview-audio-title')?.focus()
  } else if (previous) {
    const target = returnFocus ?? document.getElementById(`interview-entry-${previous.id}`)
    target?.scrollIntoView({ block: 'nearest' })
    returnFocus?.focus({ preventScroll: true })
    returnFocus = undefined
  }
})
</script>

<style scoped>
.interview-profile { max-width: 960px; margin: 0 auto; padding-bottom: 32px; color: var(--el-text-color-primary); }
.draft-note { color: var(--el-text-color-secondary); }
.back { display: inline-block; margin: 0 0 16px; color: var(--el-color-primary); text-decoration: none; }
.profile-title { display: flex; align-items: center; gap: 14px; margin-bottom: 18px; }
.profile-title h1 { margin: 0; font-size: 30px; }
.initial { display: grid; place-items: center; width: 48px; height: 48px; border-radius: 8px; background: var(--el-color-primary); color: white; font-size: 22px; }
.panel { padding: clamp(16px, 3vw, 24px); margin-bottom: 16px; background: var(--el-bg-color); border: 1px solid var(--el-border-color-light); border-radius: 8px; }
h2 { margin: 0 0 14px; font-size: 20px; padding-left: 10px; border-left: 3px solid var(--el-color-primary); }
ul { padding-left: 1.3em; margin-bottom: 0; }
li, p, dd { line-height: 1.7; }
.portrait { margin: 0; }
.portrait > div { display: grid; grid-template-columns: minmax(5em, 8em) 1fr; gap: 12px; padding: 10px 0; border-top: 1px solid var(--el-border-color-lighter); }
dt { color: var(--el-color-primary); font-weight: 650; }
dd { margin: 0; }
.subjects, .sources { display: flex; flex-wrap: wrap; gap: 8px; }
.subjects button { padding: 6px 14px; color: var(--el-text-color-primary); background: var(--el-bg-color); border: 1px solid var(--el-border-color); border-radius: 6px; cursor: pointer; font: inherit; }
.subjects button[aria-pressed="true"] { background: var(--el-color-primary); color: white; border-color: var(--el-color-primary); }
.entry { margin-top: 12px; padding: 14px; border: 1px solid var(--el-border-color-light); border-radius: 8px; scroll-margin-block: 20px; }
.entry h3, summary { margin: 0; font-size: 16px; font-weight: 700; }
summary { cursor: pointer; }
.insight { margin: 0 0 12px; padding: 10px 12px; background: var(--el-color-primary-light-9); border-radius: 6px; }
.insight p { margin: 4px 0 0; }
.sources :deep(.el-button + .el-button) { margin-left: 0; }
</style>
