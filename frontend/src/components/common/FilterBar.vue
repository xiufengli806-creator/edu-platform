<template>
  <section class="filter-bar" role="search" :aria-label="ariaLabel">
    <div class="filter-bar__fields">
      <slot />
    </div>
    <div class="filter-bar__actions">
      <slot name="actions">
        <el-button v-if="showReset" :disabled="loading" @click="$emit('reset')">
          {{ resetLabel }}
        </el-button>
        <el-button type="primary" :loading="loading" @click="$emit('search')">
          {{ searchLabel }}
        </el-button>
      </slot>
    </div>
  </section>
</template>

<script setup lang="ts">
withDefaults(
  defineProps<{
    ariaLabel?: string
    searchLabel?: string
    resetLabel?: string
    showReset?: boolean
    loading?: boolean
  }>(),
  {
    ariaLabel: '列表筛选',
    searchLabel: '查询',
    resetLabel: '重置',
    showReset: true,
    loading: false,
  },
)

defineEmits<{
  search: []
  reset: []
}>()
</script>

<style scoped>
.filter-bar {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: var(--spacing-4);
  width: 100%;
}

.filter-bar__fields {
  min-width: 0;
  flex: 1;
}

.filter-bar__fields :deep(.el-form) {
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: var(--spacing-3);
}

.filter-bar__fields :deep(.el-form-item) {
  margin: 0;
}

.filter-bar__fields :deep(.el-form-item__label) {
  padding-bottom: 4px;
  color: var(--text-secondary);
  line-height: 20px;
}

.filter-bar__actions {
  display: flex;
  flex-shrink: 0;
  gap: var(--spacing-2);
}

@media (max-width: 768px) {
  .filter-bar,
  .filter-bar__fields :deep(.el-form) {
    align-items: stretch;
    flex-direction: column;
  }

  .filter-bar__fields :deep(.el-form-item),
  .filter-bar__fields :deep(.el-form-item__content),
  .filter-bar__fields :deep(.el-select),
  .filter-bar__fields :deep(.el-input) {
    width: 100%;
  }

  .filter-bar__actions > :deep(*) {
    flex: 1;
  }
}
</style>
