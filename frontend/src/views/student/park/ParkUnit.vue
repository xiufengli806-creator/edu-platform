<template>
  <div class="park-unit">
    <div class="unit-header">
      <div class="header-center">
        <div class="header-kicker" v-if="unit?.domain_name || unit?.group_name">
          {{ [unit?.domain_name, unit?.group_name].filter(Boolean).join(' · ') }}
        </div>
        <div class="header-title">{{ unit?.title }}</div>
        <div class="header-sub" v-if="unit?.subtitle">{{ unit.subtitle }}</div>
      </div>
    </div>

    <div v-if="loading" class="loading-wrap">
      <el-skeleton :rows="6" animated />
    </div>

    <template v-else-if="unit">
      <!-- 顶部操作栏 -->
      <div class="action-bar">
        <button class="read-btn" @click="speakAll">
          <span class="btn-icon">🔊</span> 朗读全文
        </button>
        <span class="word-count">共 {{ unit.word_count }} 字</span>
      </div>

      <!-- 知识块：与语法/情景对话共用同一套阅读器 -->
      <SectionReader
        :sections="unit.sections"
        variant="park"
        speakable
        @speak="speakItem"
      />

      <!-- 底部操作 -->
      <div class="bottom-bar">
        <button class="finish-btn" @click="finishLearning">
          {{ unit.finished ? '继续做练习 →' : '学完啦，去做练习 →' }}
        </button>
        <button v-if="unit.quiz_done" class="relearn-btn" @click="goBack">返回</button>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, onBeforeUnmount, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import SectionReader from '@/components/common/SectionReader.vue'
import type { Item } from '@/components/common/sectionParser'
import { parkApi, ParkUnitDetail } from '@/api/park'
import { fetchTTS } from '@/api/speech'
import { registerPageBack, unregisterPageBack } from '@/composables/usePageBack'

const route = useRoute()
const router = useRouter()
const unitId = route.params.id as string

const unit = ref<ParkUnitDetail | null>(null)
const loading = ref(true)
let audio: HTMLAudioElement | null = null

/** 去掉 markdown 符号，生成适合朗读的纯文本 */
function plainText(content: string): string {
  return content
    .replace(/```[\s\S]*?```/g, '')
    .replace(/^\s*(#{1,6})\s+/gm, '')
    .replace(/^\s*[-*+]\s+/gm, '')
    .replace(/^\s*>\s?/gm, '')
    .replace(/\|/g, '，')
    .replace(/[*_~`]/g, '')
    .replace(/\[([^\]]+)\]\([^)]*\)/g, '$1')
    .replace(/\n+/g, '。')
    .trim()
}

function stopSpeak() {
  if (audio) {
    audio.pause()
    audio = null
  }
}

async function speakText(text: string) {
  stopSpeak()
  const clean = plainText(text)
  if (!clean) return
  try {
    const url = await fetchTTS(clean.slice(0, 800), 'zh_child')
    audio = new Audio(url)
    await audio.play()
  } catch {
    ElMessage.warning('语音服务暂不可用')
  }
}

function speakItem(item: Item) {
  speakText(item.source)
}

function speakAll() {
  if (!unit.value) return
  const text = unit.value.sections.map(s => s.content).join('\n')
  speakText(text)
}

async function finishLearning() {
  try {
    await parkApi.updateUnitProgress(unitId, true)
    unit.value!.finished = true
    router.push(`/student/park/unit/${unitId}/quiz`)
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '操作失败，请重试')
  }
}

async function load() {
  loading.value = true
  try {
    unit.value = await parkApi.getUnit(unitId)
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '加载内容失败')
  } finally {
    loading.value = false
  }
}

/** 逐级后退：单元学习 → 所属学科地图（domain_code 由接口返回），未知时回乐园 */
function handleBack(): boolean {
  const dc = unit.value?.domain_code
  stopSpeak()
  router.push(dc ? `/student/park/${dc}` : '/student/park')
  return true
}

function goBack() {
  handleBack()
}

onMounted(() => {
  registerPageBack(handleBack)
  load()
})
onBeforeUnmount(stopSpeak)
onUnmounted(() => unregisterPageBack(handleBack))
</script>

<style scoped>
.park-unit {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding-bottom: 90px;
}

.unit-header {
  display: flex;
  align-items: center;
  gap: 10px;
}
.header-center {
  flex: 1;
  min-width: 0;
}
.header-kicker {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.4px;
  color: var(--text-tertiary);
}
.header-title {
  font-size: 19px;
  font-weight: 700;
}
.header-sub {
  font-size: 12px;
  color: #999;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.action-bar {
  display: flex;
  align-items: center;
  gap: 10px;
}
.read-btn {
  border: none;
  background: linear-gradient(135deg, var(--color-primary), #79bbff);
  color: #fff;
  font-size: 14px;
  border-radius: 20px;
  padding: 8px 16px;
  cursor: pointer;
}
.btn-icon {
  margin-right: 2px;
}
.word-count {
  font-size: 12px;
  color: #999;
}

.bottom-bar {
  position: fixed;
  left: 0;
  right: 0;
  bottom: 0;
  padding: 12px 16px calc(12px + env(safe-area-inset-bottom));
  background: #fff;
  box-shadow: 0 -2px 10px rgba(0, 0, 0, 0.06);
  display: flex;
  gap: 10px;
}
.finish-btn {
  flex: 1;
  border: none;
  background: linear-gradient(135deg, #ff9a56, #ff6b81);
  color: #fff;
  font-size: 16px;
  font-weight: 700;
  border-radius: 24px;
  padding: 12px;
  cursor: pointer;
}
.relearn-btn {
  border: 1.5px solid var(--border-dark);
  background: var(--bg-tertiary);
  color: var(--text-primary);
  font-size: 15px;
  font-weight: 600;
  border-radius: 24px;
  padding: 12px 22px;
  cursor: pointer;
}

.loading-wrap {
  padding: 16px;
}
</style>
