<template>
  <button
    type="button"
    class="learn-entry"
    :class="[`learn-entry--${tone}`, `learn-entry--${density}`]"
    @click="$emit('click')"
  >
    <span
      v-if="pattern"
      class="learn-entry__corner"
      aria-hidden="true"
      :style="cornerStyle"
    ></span>
    <div class="learn-entry__icon" aria-hidden="true">
      <slot name="icon" />
    </div>
    <div class="learn-entry__body">
      <div class="learn-entry__title">{{ title }}</div>
      <div v-if="description" class="learn-entry__desc">{{ description }}</div>
    </div>
    <div v-if="$slots.badge" class="learn-entry__badge">
      <slot name="badge" />
    </div>
  </button>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { getPattern } from './subjectPatterns'

const props = withDefaults(
  defineProps<{
    title: string
    description?: string
    tone?: 'primary' | 'accent' | 'success' | 'warning' | 'info' | 'ink'
    /** 密度：compact 保持原有外观；comfortable 加大高度与内边距 */
    density?: 'compact' | 'comfortable'
    /** 主题插画角标（右下角低透明纹样，缺省不渲染） */
    pattern?: string
  }>(),
  { tone: 'primary', density: 'compact', pattern: undefined },
)

defineEmits<{ click: [] }>()

const cornerStyle = computed(() => {
  const def = getPattern(props.pattern)
  if (!def) return { display: 'none' }
  return {
    backgroundColor: 'var(--entry-fg)',
    maskImage: def.url,
    webkitMaskImage: def.url,
    maskRepeat: 'no-repeat',
    webkitMaskRepeat: 'no-repeat',
    maskPosition: 'right bottom',
    webkitMaskPosition: 'right bottom',
    maskSize: `${def.size * 0.5}px`,
    webkitMaskSize: `${def.size * 0.5}px`,
  }
})
</script>

<style scoped>
.learn-entry {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 10px;
  width: 100%;
  min-height: 128px;
  padding: 16px 14px;
  border-radius: var(--radius-xl);
  border: 1px solid var(--entry-border);
  background: var(--entry-bg);
  cursor: pointer;
  text-align: left;
  font: inherit;
  color: inherit;
  transition: transform var(--transition-fast), border-color var(--transition-fast);
}

.learn-entry:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--entry-fg) 35%, var(--entry-border));
}

.learn-entry--primary {
  --entry-fg: var(--color-primary);
  --entry-bg: color-mix(in srgb, var(--color-primary) 8%, var(--bg-primary));
  --entry-border: color-mix(in srgb, var(--color-primary) 18%, var(--border-light));
}
.learn-entry--accent {
  --entry-fg: var(--color-accent);
  --entry-bg: color-mix(in srgb, var(--color-accent) 8%, var(--bg-primary));
  --entry-border: color-mix(in srgb, var(--color-accent) 18%, var(--border-light));
}
.learn-entry--success {
  --entry-fg: var(--color-success);
  --entry-bg: color-mix(in srgb, var(--color-success) 8%, var(--bg-primary));
  --entry-border: color-mix(in srgb, var(--color-success) 18%, var(--border-light));
}
.learn-entry--warning {
  --entry-fg: var(--color-warning);
  --entry-bg: color-mix(in srgb, var(--color-warning) 8%, var(--bg-primary));
  --entry-border: color-mix(in srgb, var(--color-warning) 18%, var(--border-light));
}
.learn-entry--info {
  --entry-fg: var(--color-info);
  --entry-bg: color-mix(in srgb, var(--color-info) 8%, var(--bg-primary));
  --entry-border: color-mix(in srgb, var(--color-info) 18%, var(--border-light));
}
.learn-entry--ink {
  --entry-fg: var(--bg-sidebar);
  --entry-bg: color-mix(in srgb, var(--bg-sidebar) 6%, var(--bg-primary));
  --entry-border: var(--border-light);
}

.learn-entry__icon {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-md);
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--entry-fg);
  color: var(--text-inverse);
}

.learn-entry__icon :deep(svg) {
  width: 20px;
  height: 20px;
}

.learn-entry__title {
  font-size: 15px;
  font-weight: 650;
  color: var(--text-primary);
}

.learn-entry__desc {
  font-size: 12px;
  line-height: 1.5;
  color: var(--text-tertiary);
}

.learn-entry__badge {
  position: absolute;
  top: 10px;
  right: 10px;
}

/* 右下角主题插画角标（mask 上色，低透明） */
.learn-entry__corner {
  position: absolute;
  inset: 0;
  z-index: 0;
  opacity: 0.08;
  pointer-events: none;
}

.learn-entry__icon,
.learn-entry__body,
.learn-entry__badge {
  position: relative;
  z-index: 1;
}

/* 密度：comfortable 加大最小高度与内边距（compact 为默认） */
.learn-entry--comfortable {
  min-height: 156px;
  padding: 20px 18px;
}

.learn-entry--comfortable .learn-entry__icon {
  width: 46px;
  height: 46px;
}

.learn-entry--comfortable .learn-entry__title {
  font-size: 16px;
}
</style>
