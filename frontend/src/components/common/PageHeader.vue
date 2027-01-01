<template>
  <header class="page-header" :class="{ 'page-header--compact': compact }">
    <div class="page-header__text">
      <p v-if="eyebrow" class="page-header__eyebrow">{{ eyebrow }}</p>
      <h1 class="page-header__title" tabindex="-1">{{ title }}</h1>
      <p v-if="description" class="page-header__desc">{{ description }}</p>
    </div>
    <div v-if="$slots.actions" class="page-header__actions">
      <slot name="actions" />
    </div>
  </header>
</template>

<script setup lang="ts">
import { useContentTitle } from '@/composables/useContentTitle'

defineProps<{
  title: string
  description?: string
  eyebrow?: string
  /** 紧凑模式仅用于小型弹层或嵌入页 */
  compact?: boolean
}>()

// 页面自带主标题 → 桌面端全局顶栏标题让位，保证一页只有一个视觉主标题
useContentTitle()
</script>

<style scoped>
.page-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--spacing-4);
  margin-bottom: var(--spacing-5);
  padding-bottom: var(--spacing-4);
  border-bottom: 1px solid var(--border-light);
}

.page-header--compact {
  margin-bottom: var(--spacing-4);
  padding-bottom: var(--spacing-3);
}

.page-header__text {
  min-width: 0;
  flex: 1;
}

.page-header__eyebrow {
  margin: 0 0 var(--spacing-1);
  font-family: var(--font-family-sans);
  font-size: var(--font-size-xs);
  font-weight: 500;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: var(--color-primary);
}

.page-header__title {
  margin: 0;
  font-size: var(--font-size-2xl);
  color: var(--text-primary);
}

.page-header__title:focus {
  outline: none;
}

.page-header__desc {
  margin: var(--spacing-2) 0 0;
  font-family: var(--font-family-sans);
  font-size: var(--font-size-sm);
  color: var(--text-secondary);
  max-width: 42rem;
}

.page-header__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--spacing-2);
  flex-shrink: 0;
  padding-top: 4px;
}

@media (max-width: 768px) {
  .page-header {
    flex-direction: column;
    gap: var(--spacing-3);
    margin-bottom: var(--spacing-4);
    padding-bottom: var(--spacing-3);
  }

  .page-header__title {
    font-size: var(--font-size-xl);
  }

  .page-header__actions {
    width: 100%;
    padding-top: 0;
  }

  .page-header__actions :deep(.el-button) {
    flex: 1;
    min-width: 0;
    margin-left: 0;
  }
}
</style>
