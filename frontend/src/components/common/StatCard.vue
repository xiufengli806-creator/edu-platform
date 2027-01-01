<template>
  <div class="stat-card" :class="`stat-card--${tone}`">
    <div v-if="$slots.icon" class="stat-card__icon" aria-hidden="true">
      <slot name="icon" />
    </div>
    <div class="stat-card__body">
      <h3 class="stat-card__title">{{ title }}</h3>
      <p class="stat-card__value">{{ value }}</p>
      <span v-if="desc" class="stat-card__desc">{{ desc }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    title: string
    value: string | number
    desc?: string
    tone?: 'primary' | 'accent' | 'success' | 'warning' | 'info' | 'ink'
  }>(),
  { tone: 'primary' },
)
</script>

<style scoped>
.stat-card {
  position: relative;
  overflow: hidden;
  display: flex;
  gap: var(--spacing-4);
  padding: var(--spacing-5);
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg);
  box-shadow: 0 12px 30px -28px rgb(21 32 43 / 0.55);
}

.stat-card::after {
  position: absolute;
  right: -20px;
  bottom: -30px;
  width: 88px;
  height: 88px;
  border: 1px solid currentColor;
  border-radius: 50%;
  opacity: 0.07;
  content: '';
}

.stat-card__icon {
  width: 48px;
  height: 48px;
  border-radius: 14px 14px 14px 5px;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  color: var(--text-inverse);
  box-shadow: 0 10px 20px -15px currentColor;
}

.stat-card__icon :deep(svg) {
  width: 22px;
  height: 22px;
}

.stat-card--primary .stat-card__icon { background: var(--color-primary); }
.stat-card--accent .stat-card__icon { background: var(--color-accent); }
.stat-card--success .stat-card__icon { background: var(--color-success); }
.stat-card--warning .stat-card__icon { background: var(--color-warning); }
.stat-card--info .stat-card__icon { background: var(--color-info); }
.stat-card--ink .stat-card__icon { background: var(--bg-sidebar); }

.stat-card__title {
  margin: 0 0 2px;
  font-family: var(--font-family-sans);
  font-size: var(--font-size-xs);
  font-weight: 600;
  color: var(--text-secondary);
  letter-spacing: 0.04em;
}

.stat-card__value {
  margin: 0 0 2px;
  font-family: var(--font-family-display);
  font-size: var(--font-size-2xl);
  font-weight: 700;
  color: var(--text-primary);
  line-height: 1.2;
}

.stat-card__desc {
  font-size: var(--font-size-xs);
  color: var(--text-tertiary);
}

@media (max-width: 768px) {
  .stat-card {
    padding: var(--spacing-3);
    gap: var(--spacing-3);
  }

  .stat-card__icon {
    width: 40px;
    height: 40px;
  }

  .stat-card__value {
    font-size: var(--font-size-xl);
  }
}
</style>
