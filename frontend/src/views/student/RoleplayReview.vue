<template>
  <div class="roleplay-review" v-loading="loading">
    <template v-if="review">
      <!-- 成绩卡 -->
      <div class="score-card">
        <div class="score-title">🎭 {{ review.title }}</div>
        <div class="score-sub">你演的是 {{ roleNameOf(review.role_id) }} · {{ difficultyLabel }}</div>
        <div class="score-main">
          <span class="score-num">{{ Math.round((review.total_score ?? 0) * 100) }}</span>
          <span class="score-unit">分</span>
        </div>
        <div class="score-stars">{{ starsOf(review.total_score ?? 0) }}</div>
        <div v-if="review.wrong_words.length > 0" class="wrong-summary">
          这些词要加油（已加进你的词卡复习）：
          <el-tag v-for="w in review.wrong_words" :key="w.word" type="danger" effect="plain" size="small">
            {{ w.word }}
          </el-tag>
        </div>
        <div v-else class="wrong-summary perfect">全部读对，太厉害啦！🎉</div>
      </div>

      <!-- 逐句复盘 -->
      <div class="review-list">
        <div class="list-title">逐句回看</div>
        <div
          v-for="line in review.lines"
          :key="line.line_index"
          class="review-line"
          :class="{ mine: line.role === review.role_id }"
        >
          <div class="line-head">
            <span class="line-role">{{ roleNameOf(line.role) }}</span>
            <span v-if="line.role === review.role_id && line.score !== null" class="line-score">
              {{ Math.round((line.score ?? 0) * 100) }} 分
            </span>
          </div>
          <div class="line-en">
            <template v-if="line.word_results.length > 0">
              <span
                v-for="(seg, i) in highlightSegments(line.en, line.word_results)"
                :key="i"
                :class="{ 'word-wrong': seg.wrong }"
              >{{ seg.text }}</span>
            </template>
            <template v-else>{{ line.en }}</template>
          </div>
          <div class="line-zh">{{ line.zh }}</div>
          <div v-if="line.asr_text" class="line-asr">你说的被听成：{{ line.asr_text }}</div>

          <!-- 回放对比 -->
          <div v-if="line.role === review.role_id" class="line-actions">
            <el-button
              v-if="line.recording_file"
              size="small"
              round
              :loading="playingKey === `rec-${line.line_index}`"
              @click="playRecording(line)"
            >
              🎧 听我当时的录音
            </el-button>
            <el-button
              size="small"
              round
              type="primary"
              plain
              :loading="playingKey === `std-${line.line_index}`"
              @click="playStandardLine(line.line_index)"
            >
              🔊 对比标准发音
            </el-button>
          </div>
        </div>
      </div>

      <!-- 底部行动 -->
      <div class="review-actions">
        <el-button size="large" round @click="router.push('/student/english/roleplay')">
          再演一篇
        </el-button>
        <el-button
          v-if="review.wrong_words.length > 0"
          type="primary"
          size="large"
          round
          @click="router.push({ path: '/student/english/wordcards/study', query: { mode: 'review' } })"
        >
          去词卡练错词
        </el-button>
        <el-button v-else type="primary" size="large" round @click="router.push('/student/english')">
          回英语乐园
        </el-button>
      </div>
    </template>

    <el-empty v-else-if="!loading" description="没有找到这次表演记录">
      <el-button type="primary" @click="router.push('/student/english/roleplay')">去选课文</el-button>
    </el-empty>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getRoleplayReview, fetchRecording, fetchLineTTS } from '@/api/roleplay'
import type { ReviewData, ReviewLine, WordResult } from '@/api/roleplay'

const route = useRoute()
const router = useRouter()

const loading = ref(true)
const review = ref<ReviewData | null>(null)
const playingKey = ref('')

let audio: HTMLAudioElement | null = null

const difficultyLabel = computed(() => {
  const map = { read: '照读', hint: '半脱稿', blind: '脱稿' } as const
  return review.value ? map[review.value.difficulty] ?? review.value.difficulty : ''
})

function roleNameOf(roleId: string): string {
  return review.value?.roles.find(r => r.id === roleId)?.name ?? roleId
}

function starsOf(score: number): string {
  if (score >= 0.8) return '⭐⭐⭐'
  if (score >= 0.5) return '⭐⭐'
  return '⭐'
}

/** 把整句英文按错词切分，供模板高亮标红 */
function highlightSegments(en: string, wordResults: WordResult[]) {
  const wrongSet = new Set(
    wordResults.filter(w => w.status !== 'correct').map(w => w.word.toLowerCase())
  )
  return en.split(/(\s+)/).map(part => ({
    text: part,
    wrong: wrongSet.has(part.toLowerCase().replace(/[^a-z']/g, '')),
  }))
}

function stopAudio() {
  if (audio) { audio.pause(); audio = null }
  playingKey.value = ''
}

async function playUrl(url: string, key: string) {
  stopAudio()
  playingKey.value = key
  await new Promise<void>((resolve) => {
    audio = new Audio(url)
    audio.onended = () => { URL.revokeObjectURL(url); resolve() }
    audio.onerror = () => { URL.revokeObjectURL(url); resolve() }
    audio.play().catch(() => resolve())
  })
  playingKey.value = ''
}

async function playRecording(line: ReviewLine) {
  if (!line.recording_file) return
  try {
    const url = await fetchRecording(line.recording_file)
    await playUrl(url, `rec-${line.line_index}`)
  } catch (error) {
    console.error('Failed to play recording:', error)
    ElMessage.error('录音回放失败')
    playingKey.value = ''
  }
}

async function playStandardLine(lineIndex: number) {
  if (!review.value) return
  try {
    const url = await fetchLineTTS(review.value.session_id, lineIndex)
    await playUrl(url, `std-${lineIndex}`)
  } catch (error) {
    console.error('Failed to play standard TTS:', error)
    ElMessage.error('标准发音播放失败')
    playingKey.value = ''
  }
}

onMounted(async () => {
  const sessionId = String(route.params.sessionId ?? '')
  if (!sessionId) {
    loading.value = false
    return
  }
  try {
    review.value = await getRoleplayReview(sessionId)
  } catch (error) {
    console.error('Failed to load roleplay review:', error)
  } finally {
    loading.value = false
  }
})

onBeforeUnmount(stopAudio)
</script>

<style scoped>
.roleplay-review {
  max-width: 720px;
  margin: 0 auto;
  padding: 16px;
}

/* 成绩卡 */
.score-card {
  background: linear-gradient(135deg, #fff7ec, #ffffff);
  border: 2px solid #ffd9a0;
  border-radius: 20px;
  padding: 22px;
  text-align: center;
  margin-bottom: 18px;
}

.score-title {
  font-size: 18px;
  font-weight: 700;
  color: #303133;
}

.score-sub {
  font-size: 13px;
  color: #909399;
  margin: 4px 0 10px;
}

.score-main {
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 4px;
}

.score-num {
  font-size: 52px;
  font-weight: 800;
  color: #f5a623;
}

.score-unit {
  font-size: 16px;
  color: #e6a23c;
}

.score-stars {
  font-size: 22px;
  margin: 4px 0 10px;
}

.wrong-summary {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 13px;
  color: #606266;
}

.wrong-summary.perfect {
  color: #67c23a;
  font-weight: 600;
}

/* 逐句列表 */
.list-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 10px;
}

.review-line {
  background: #f8f9fb;
  border-radius: 12px;
  padding: 12px 14px;
  margin-bottom: 10px;
}

.review-line.mine {
  background: #fff8ee;
  border: 1px solid #ffd9a0;
}

.line-head {
  display: flex;
  justify-content: space-between;
  margin-bottom: 4px;
}

.line-role {
  font-size: 12px;
  font-weight: 600;
  color: #909399;
}

.line-score {
  font-size: 12px;
  color: #e6a23c;
  font-weight: 600;
}

.line-en {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}

.word-wrong {
  color: #f56c6c;
  text-decoration: underline wavy #f56c6c;
}

.line-zh {
  font-size: 12px;
  color: #909399;
  margin-top: 2px;
}

.line-asr {
  font-size: 12px;
  color: #b0855b;
  margin-top: 4px;
}

.line-actions {
  display: flex;
  gap: 8px;
  margin-top: 8px;
  flex-wrap: wrap;
}

/* 底部行动 */
.review-actions {
  display: flex;
  justify-content: center;
  gap: 12px;
  margin: 20px 0;
  flex-wrap: wrap;
}
</style>
