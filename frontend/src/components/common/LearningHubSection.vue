<template>
  <section
    class="learning-hub-section"
    :class="[`learning-hub-section--${tone}`, { 'learning-hub-section--surface': surface }]"
  >
    <header class="learning-hub-section__header">
      <div>
        <p v-if="eyebrow" class="learning-hub-section__eyebrow">{{ eyebrow }}</p>
        <h2 class="learning-hub-section__title">{{ title }}</h2>
      </div>
      <p v-if="hint" class="learning-hub-section__hint">{{ hint }}</p>
    </header>
    <slot />
  </section>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    title: string
    eyebrow?: string
    hint?: string
    tone?: 'primary' | 'quiet'
    /** 卡片底：统计/进度这类内容直接放在页面暖底上会显得「没有背景」，开启后套一层卡片 */
    surface?: boolean
  }>(),
  {
    eyebrow: undefined,
    hint: undefined,
    tone: 'primary',
    surface: false,
  },
)
</script>

<style scoped>
.learning-hub-section {
  min-width: 0;
}

/* 概览面板的卡片底：与站内其它卡片同一口径（白底 + 细描边 + 圆角 + 轻阴影） */
.learning-hub-section--surface {
  padding: 14px;
  border: 1px solid var(--border-light);
  border-radius: var(--mobile-card-radius, var(--radius-lg));
  background: var(--bg-primary);
  box-shadow: var(--shadow-sm);
}

.learning-hub-section--surface .learning-hub-section__header {
  padding: 0;
}

/* 面板本身已是卡片，内部的统计条不再重复描边，避免出现「框中框」 */
.learning-hub-section--surface :deep(.stat-strip) {
  border: 0;
  border-radius: 0;
  background: transparent;
}

.learning-hub-section__header {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
  padding: 0 3px;
}

.learning-hub-section__eyebrow {
  margin: 0 0 2px;
  color: var(--subject-base, var(--color-primary));
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.16em;
  line-height: 14px;
}

.learning-hub-section__title {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  color: var(--text-primary);
  font-family: var(--font-family-display);
  font-size: 16px;
  font-weight: 700;
  line-height: 24px;
}

.learning-hub-section__title::before {
  width: 3px;
  height: 14px;
  border-radius: var(--radius-full);
  background: var(--subject-base, var(--color-primary));
  content: '';
}

.learning-hub-section--quiet .learning-hub-section__title::before {
  background: var(--border-dark);
}

.learning-hub-section__hint {
  overflow: hidden;
  margin: 0 0 2px;
  color: var(--text-tertiary);
  font-size: 11px;
  line-height: 18px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@media (max-width: 390px) {
  .learning-hub-section__header {
    margin-bottom: 9px;
  }

  .learning-hub-section__hint {
    max-width: 46%;
  }
}
</style>
