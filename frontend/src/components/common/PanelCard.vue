<template>
  <section
    class="panel-card"
    :class="{ 'panel-card--flush': flush, 'panel-card--flat': flat }"
    :aria-label="title || ariaLabel"
  >
    <header v-if="title || $slots.header || $slots.extra" class="panel-card__header">
      <div class="panel-card__title-wrap">
        <h2 v-if="title" class="panel-card__title">{{ title }}</h2>
        <slot name="header" />
      </div>
      <div v-if="$slots.extra" class="panel-card__extra">
        <slot name="extra" />
      </div>
    </header>
    <div class="panel-card__body" :class="{ 'panel-card__body--padded': !flush }">
      <slot />
    </div>
  </section>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    title?: string
    /** 无内边距，适合直接放 el-table */
    flush?: boolean
    /** 去除阴影，适合列表与表格容器 */
    flat?: boolean
    ariaLabel?: string
  }>(),
  { flush: false, flat: false, ariaLabel: undefined },
)
</script>

<style scoped>
.panel-card {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-xl);
  box-shadow: var(--shadow-sm);
  margin-bottom: var(--spacing-4);
}

.panel-card--flat {
  box-shadow: none;
}

.panel-card__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--spacing-3);
  padding: var(--spacing-4) var(--spacing-5);
  border-bottom: 1px solid var(--border-light);
}

.panel-card__title {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  color: var(--text-primary);
}

.panel-card__extra {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-2);
  align-items: center;
}

.panel-card__body--padded {
  padding: var(--spacing-4) var(--spacing-5);
}

.panel-card--flush .panel-card__body {
  padding: 0;
}

@media (max-width: 768px) {
  .panel-card {
    margin-bottom: var(--mobile-section-gap, 14px);
    border-radius: var(--mobile-card-radius, 18px);
    box-shadow: 0 12px 28px -28px rgb(21 32 43 / 0.58);
  }

  .panel-card__header,
  .panel-card__body--padded {
    padding: 14px;
  }
}
</style>
