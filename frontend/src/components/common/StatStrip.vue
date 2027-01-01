<template>
  <!-- 数字报表：横向等分统计卡，样式在三个乐园页保持一致，指标按学科不同 -->
  <div class="stat-strip" :style="{ '--cols': columnCount }">
    <div
      v-for="(item, idx) in items"
      :key="idx"
      class="stat-cell"
      :class="item.tone ? `tone-${item.tone}` : ''"
    >
      <div class="stat-value">{{ item.value }}</div>
      <div class="stat-label">{{ item.label }}</div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

type StatTone = 'base' | 'info' | 'success' | 'warning' | 'danger'

interface StatItem {
  value: string | number
  label: string
  /** 单卡强调色：base 走学科主题色，info 走中性蓝，其余走状态色 */
  tone?: StatTone
}

const props = withDefaults(
  defineProps<{
    items: StatItem[]
  }>(),
  {},
)

/** 列数跟随指标数（最多 4），保证等分不留白 */
const columnCount = computed(() => Math.min(Math.max(props.items.length, 1), 4))
</script>

<style scoped>
.stat-strip {
  display: grid;
  grid-template-columns: repeat(var(--cols, 4), 1fr);
  gap: 10px;
}

.stat-cell {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  padding: 12px 8px;
  text-align: center;
}

.stat-value {
  font-family: var(--font-family-display);
  font-size: 20px;
  font-weight: 700;
  color: var(--subject-base, var(--color-primary));
  line-height: 1.2;
  word-break: break-word;
}

.stat-label {
  font-size: 11px;
  color: var(--text-tertiary);
  margin-top: 4px;
}

/* tone 覆盖数值色，正向/警示/危险各得其所 */
.tone-base .stat-value { color: var(--subject-base, var(--color-primary)); }
.tone-info .stat-value { color: var(--color-primary); }
.tone-success .stat-value { color: var(--color-success); }
.tone-warning .stat-value { color: var(--color-warning); }
.tone-danger .stat-value { color: var(--color-danger); }

/* 窄屏保持按指标数等分（P1-2：390px 下 3 个指标不折成两列+孤卡），只压缩字号与留白 */
@media (max-width: 480px) {
  .stat-strip {
    gap: 0;
    overflow: hidden;
    border: 1px solid var(--border-light);
    border-radius: var(--mobile-card-radius, 18px);
    background: var(--bg-primary);
  }
  .stat-cell {
    position: relative;
    padding: 11px 4px;
    border: 0;
    border-radius: 0;
    background: transparent;
  }
  .stat-cell + .stat-cell::before {
    position: absolute;
    top: 12px;
    bottom: 12px;
    left: 0;
    width: 1px;
    background: var(--border-light);
    content: '';
  }
  .stat-value { font-size: 17px; }
  .stat-label { font-size: 10px; }
}
</style>
