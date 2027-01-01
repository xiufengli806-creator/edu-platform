<template>
  <div class="listening-result" v-loading="loading">
    <LearnHubHeader title="听力结果" :description="result ? `共 ${result.total_count} 题` : ''">
      <template #icon><el-icon><Trophy /></el-icon></template>
    </LearnHubHeader>

    <template v-if="result">
      <!-- 成绩卡 -->
      <div class="score-card">
        <div class="score-circle" :class="scoreClass">
          <div class="score-num">{{ result.accuracy }}%</div>
          <div class="score-label">正确率</div>
        </div>
        <div class="score-details">
          <div class="score-row"><span class="lbl">总题数</span><span class="val">{{ result.total_count }}</span></div>
          <div class="score-row"><span class="lbl">正确</span><span class="val correct">{{ result.correct_count }}</span></div>
          <div class="score-row"><span class="lbl">错误</span><span class="val wrong">{{ result.total_count - result.correct_count }}</span></div>
          <div class="score-row"><span class="lbl">用时</span><span class="val">{{ formatDuration(result.duration_seconds) }}</span></div>
        </div>
      </div>

      <!-- 逐组解析 -->
      <section v-for="group in result.items" :key="group.group_index" class="lr-group">
        <div v-if="group.questions.length > 1" class="lr-badge">🎧 听力题组 · {{ group.questions.length }} 问</div>
        <ListeningPlayer
          :audio-text="group.audio_text"
          :max-plays="0"
          :dialogue="!!group.is_dialogue"
        />
        <div class="lr-script">
          <div class="lr-script-label">🎧 听力原文</div>
          <TranscriptBubbles :audio-text="group.audio_text" />
        </div>

        <div v-for="q in group.questions" :key="q.question_id" class="lr-q" :class="{ right: q.is_correct, bad: !q.is_correct }">
          <div class="lr-q-head">
            <span class="lr-q-flag">{{ q.is_correct ? '✓' : '✗' }}</span>
            <span class="lr-q-text">{{ q.text }}</span>
          </div>
          <div class="lr-q-ans">
            你的答案：<b>{{ q.student_answer || '未作答' }}</b>
            <span v-if="!q.is_correct" class="lr-q-correct">正确答案：<b>{{ q.correct }}</b></span>
          </div>
          <div v-if="q.explanation" class="lr-q-explain">💡 {{ q.explanation }}</div>
        </div>
      </section>

      <div class="lr-actions">
        <button class="lr-again" @click="router.replace('/student/english/listening')">再练一组</button>
        <button class="lr-home" @click="router.push('/student')">返回</button>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Trophy } from '@element-plus/icons-vue'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import ListeningPlayer from '@/components/grammar/ListeningPlayer.vue'
import TranscriptBubbles from '@/components/common/TranscriptBubbles.vue'
import { getListeningSession, type ListeningSessionDetail } from '@/api/listening'

const route = useRoute()
const router = useRouter()
const sessionId = route.query.sessionId as string

const loading = ref(true)
const result = ref<ListeningSessionDetail | null>(null)

const scoreClass = computed(() => {
  const a = result.value?.accuracy || 0
  if (a >= 90) return 'excellent'
  if (a >= 60) return 'good'
  return 'needs-work'
})

function formatDuration(sec: number) {
  if (!sec) return '—'
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return m > 0 ? `${m} 分 ${s} 秒` : `${s} 秒`
}

onMounted(async () => {
  if (!sessionId) {
    router.replace('/student/english/listening')
    return
  }
  try {
    result.value = await getListeningSession(sessionId)
  } catch (err) {
    console.error('加载听力结果失败:', err)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.listening-result {
  max-width: 680px;
  margin: 0 auto;
  padding: 4px 0 32px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.score-card {
  display: flex;
  align-items: center;
  gap: 20px;
  padding: 18px;
  border-radius: var(--radius-xl);
  background: var(--bg-primary);
  box-shadow: var(--shadow-sm);
}
.score-circle {
  width: 96px; height: 96px; border-radius: 50%;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  border: 6px solid var(--color-primary); flex-shrink: 0;
}
.score-circle.excellent { border-color: var(--color-success); }
.score-circle.good { border-color: var(--color-primary); }
.score-circle.needs-work { border-color: var(--color-warning, #f5a623); }
.score-num { font-size: 26px; font-weight: 800; color: var(--text-primary); }
.score-label { font-size: 12px; color: var(--text-tertiary); }
.score-details { flex: 1; display: flex; flex-direction: column; gap: 6px; }
.score-row { display: flex; justify-content: space-between; font-size: 14px; }
.score-row .lbl { color: var(--text-secondary); }
.score-row .val { font-weight: 600; color: var(--text-primary); }
.score-row .val.correct { color: var(--color-success); }
.score-row .val.wrong { color: var(--color-danger); }
.lr-group {
  display: flex; flex-direction: column; gap: 10px; padding: 14px;
  border-radius: var(--radius-xl); background: var(--bg-primary); box-shadow: var(--shadow-sm);
}
.lr-badge { font-size: 12px; font-weight: 600; color: var(--color-primary); }
.lr-script { display: flex; flex-direction: column; gap: 8px; padding: 10px 12px; border-radius: var(--radius-md); background: var(--bg-secondary); }
.lr-script-label { font-size: 12px; font-weight: 600; color: var(--color-primary); }
.lr-q { padding: 10px 12px; border-radius: var(--radius-md); border-left: 4px solid var(--border-light); }
.lr-q.right { border-left-color: var(--color-success); }
.lr-q.bad { border-left-color: var(--color-danger); }
.lr-q-head { display: flex; gap: 8px; align-items: flex-start; }
.lr-q-flag { font-weight: 800; }
.lr-q.right .lr-q-flag { color: var(--color-success); }
.lr-q.bad .lr-q-flag { color: var(--color-danger); }
.lr-q-text { font-size: 14px; font-weight: 600; color: var(--text-primary); white-space: pre-line; }
.lr-q-ans { font-size: 13px; color: var(--text-secondary); margin-top: 6px; }
.lr-q-correct { margin-left: 12px; color: var(--color-danger); }
.lr-q-explain { font-size: 13px; color: var(--text-tertiary); margin-top: 4px; line-height: 1.5; }
.lr-actions { display: flex; gap: 12px; }
.lr-again, .lr-home {
  flex: 1; padding: 13px; border-radius: var(--radius-full); font-size: 15px; font-weight: 600; cursor: pointer;
}
.lr-again { border: none; background: linear-gradient(135deg, var(--color-primary), var(--color-accent)); color: #fff; }
.lr-home { border: 1.5px solid var(--border-dark); background: var(--bg-tertiary); color: var(--text-primary); font-weight: 600; }
</style>
