<template>
  <section class="daily-learning" aria-labelledby="daily-learning-title">
    <div class="learning-heading">
      <h2 id="daily-learning-title">每日学习</h2>
      <label v-if="students.length > 1" class="student-picker">
        <span class="sr-only">选择学生</span>
        <select v-model="studentId">
          <option v-for="item in students" :key="item.id" :value="item.id">{{ item.name }}</option>
        </select>
      </label>
      <span v-else-if="parent && student" class="student-name">{{ student.name }}</span>
    </div>

    <p v-if="loading" class="learning-status" role="status">正在加载学习记录…</p>
    <p v-else-if="failed" class="learning-status" role="status">
      学习记录加载失败 <button type="button" @click="load">重试</button>
    </p>
    <p v-else-if="!student" class="learning-status">{{ parent ? '绑定学生后可查看学习记录' : '暂无学习记录' }}</p>
    <template v-else-if="day">
      <div class="learning-dates" role="group" aria-label="最近七天">
        <button
          v-for="(item, index) in student.days"
          :key="item.date"
          type="button"
          :aria-label="`${weekdayLabel(item.date)}，${dateLabel(item.date)}${index === student.days.length - 1 ? '，今天' : ''}${hasActivity(item) ? '，有学习记录' : ''}`"
          :aria-pressed="item.date === day.date"
          :aria-current="index === student.days.length - 1 ? 'date' : undefined"
          @click="selectedDate = item.date"
        >
          <span class="date-weekday">{{ weekdayLabel(item.date) }}</span>
          <span class="date-number">{{ dateLabel(item.date) }}</span>
          <span class="date-dot" :class="{ recorded: hasActivity(item) }" aria-hidden="true"></span>
        </button>
      </div>
      <div class="learning-metrics" aria-live="polite">
        <component
          :is="parent ? 'div' : RouterLink"
          v-for="metric in metrics"
          :key="metric.title"
          :to="parent ? undefined : metric.route"
          class="learning-metric"
          :class="metric.tone"
        >
          <span class="metric-title">{{ metric.title }}</span>
          <span class="metric-total"><strong>{{ metric.count }}</strong>{{ metric.unit }}</span>
          <small v-if="metric.detail">{{ metric.detail }}</small>
        </component>
      </div>
      <p v-if="!hasActivity(day)" class="learning-status">这一天暂无已保存的学习记录</p>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { getDailyLearning, type DailyLearningDay, type DailyLearningStudent } from '@/api/portal'

defineProps<{ parent: boolean }>()

const students = ref<DailyLearningStudent[]>([])
const studentId = ref('')
const selectedDate = ref('')
const loading = ref(true)
const failed = ref(false)
const student = computed(() => students.value.find(item => item.id === studentId.value))
const day = computed(() => {
  const days = student.value?.days ?? []
  return days.find(item => item.date === selectedDate.value) ?? days[days.length - 1]
})

const metrics = computed(() => {
  const item = day.value
  return [
    { title: '单词', count: item?.words ?? 0, unit: '个', tone: 'words', route: '/student/english/word-learn' },
    {
      title: '口算', count: item?.math_questions ?? 0, unit: '题', tone: 'math',
      route: '/student/math/calc-daily',
      detail: item?.math_questions ? `答对 ${item.math_correct} 题` : '',
    },
    { title: '生字', count: item?.characters ?? 0, unit: '个', tone: 'characters', route: '/student/characters' },
  ]
})

const weekdayFormatter = new Intl.DateTimeFormat('zh-CN', {
  weekday: 'short',
  timeZone: 'UTC',
})

function weekdayLabel(date: string) {
  return weekdayFormatter.format(new Date(`${date}T00:00:00Z`))
}

function dateLabel(date: string) {
  const [, month, dayOfMonth] = date.split('-')
  return `${Number(month)}/${Number(dayOfMonth)}`
}

function hasActivity(item: DailyLearningDay) {
  return item.words > 0 || item.characters > 0 || item.math_questions > 0
}

async function load() {
  loading.value = true
  failed.value = false
  try {
    students.value = await getDailyLearning()
    studentId.value = students.value[0]?.id ?? ''
  } catch {
    failed.value = true
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.daily-learning {
  padding: clamp(14px, 2.5vw, 24px);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  background: var(--bg-primary);
}
.learning-heading {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 12px;
}
.learning-heading h2 {
  margin: 0;
  font-size: 20px;
  color: var(--text-primary);
}
.student-name, .learning-status {
  color: var(--text-secondary);
  font-size: 13px;
}
.student-picker select, .learning-status button {
  color: var(--text-primary);
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: 8px;
  padding: 6px 10px;
}
.learning-dates {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 4px;
  padding: 4px;
  border: 1px solid var(--border-light);
  border-radius: 12px;
  margin-bottom: 12px;
}
.learning-dates button {
  display: grid;
  justify-items: center;
  align-content: center;
  gap: 4px;
  min-height: 44px;
  padding: 2px;
  border: 0;
  border-radius: 8px;
  color: var(--text-secondary);
  background: transparent;
  font: inherit;
  font-size: 12px;
  cursor: pointer;
}
.learning-dates button[aria-pressed="true"] {
  color: var(--text-primary);
  background: color-mix(in srgb, var(--color-primary) 14%, var(--bg-primary));
  font-weight: 700;
}
.date-weekday {
  font-weight: 700;
}
.date-number {
  font-size: 11px;
  font-variant-numeric: tabular-nums;
}
.learning-dates button[aria-current="date"] .date-weekday {
  text-decoration: underline;
  text-underline-offset: 3px;
}
.date-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
}
.date-dot.recorded {
  background: var(--color-primary);
}
.learning-metrics {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: clamp(6px, 1.5vw, 14px);
}
.learning-metric {
  --metric-accent: #307b66;
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
  padding: clamp(8px, 2vw, 16px);
  border-radius: 10px;
  border-top: 2px solid var(--metric-accent);
  background: color-mix(in srgb, var(--metric-accent) 9%, var(--bg-primary));
  color: var(--text-primary);
  text-decoration: none;
}
.learning-metric.math { --metric-accent: #496cb4; }
.learning-metric.characters { --metric-accent: #b76c34; }
a.learning-metric:hover {
  background: color-mix(in srgb, var(--metric-accent) 16%, var(--bg-primary));
}
.metric-title, .metric-total, .learning-metric small { font-size: 13px; }
.metric-total strong {
  margin-right: 3px;
  font-size: clamp(22px, 4vw, 32px);
  line-height: 1.2;
  font-variant-numeric: tabular-nums;
}
.learning-metric small { color: var(--text-secondary); }
.learning-status { margin: 10px 0 0; }
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}
</style>
