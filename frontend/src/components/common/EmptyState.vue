<template>
  <div class="empty-state-view" :class="`empty-state-view--${variant}`" role="status">
    <div class="empty-state-view__icon" aria-hidden="true">
      <el-icon><component :is="iconComponent" /></el-icon>
    </div>
    <h2 class="empty-state-view__title">{{ resolvedTitle }}</h2>
    <p v-if="description" class="empty-state-view__description">{{ description }}</p>
    <div v-if="actionLabel || $slots.actions" class="empty-state-view__actions">
      <slot name="actions">
        <el-button :type="variant === 'error' ? 'primary' : undefined" @click="$emit('action')">
          {{ actionLabel }}
        </el-button>
      </slot>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { Connection, FolderOpened, Lock, Search, Setting } from '@element-plus/icons-vue'

type EmptyStateVariant = 'empty' | 'search' | 'error' | 'forbidden' | 'unconfigured'

const props = withDefaults(
  defineProps<{
    variant?: EmptyStateVariant
    title?: string
    description?: string
    actionLabel?: string
  }>(),
  {
    variant: 'empty',
    title: undefined,
    description: undefined,
    actionLabel: undefined,
  },
)

defineEmits<{
  action: []
}>()

const defaults: Record<EmptyStateVariant, { title: string; icon: typeof FolderOpened }> = {
  empty: { title: '暂无内容', icon: FolderOpened },
  search: { title: '没有匹配结果', icon: Search },
  error: { title: '内容加载失败', icon: Connection },
  forbidden: { title: '暂无访问权限', icon: Lock },
  unconfigured: { title: '功能尚未配置', icon: Setting },
}

const resolvedTitle = computed(() => props.title || defaults[props.variant].title)
const iconComponent = computed(() => defaults[props.variant].icon)
</script>

<style scoped>
.empty-state-view {
  display: flex;
  min-height: 220px;
  padding: var(--spacing-8) var(--spacing-5);
  align-items: center;
  justify-content: center;
  flex-direction: column;
  text-align: center;
}

.empty-state-view__icon {
  display: grid;
  width: 52px;
  height: 52px;
  margin-bottom: var(--spacing-3);
  place-items: center;
  border: 1px solid var(--border-light);
  border-radius: var(--radius-full);
  background: var(--bg-muted);
  color: var(--text-tertiary);
  font-size: 24px;
}

.empty-state-view--error .empty-state-view__icon {
  border-color: color-mix(in srgb, var(--color-danger) 24%, var(--border-light));
  background: color-mix(in srgb, var(--color-danger) 7%, var(--bg-primary));
  color: var(--color-danger);
}

.empty-state-view__title {
  margin: 0;
  color: var(--text-primary);
  font-family: var(--font-family-sans);
  font-size: 16px;
  font-weight: 600;
  line-height: 24px;
}

.empty-state-view__description {
  max-width: 440px;
  margin: var(--spacing-2) 0 0;
  color: var(--text-secondary);
  font-size: 14px;
}

.empty-state-view__actions {
  display: flex;
  margin-top: var(--spacing-4);
  justify-content: center;
  gap: var(--spacing-2);
}

@media (max-width: 768px) {
  .empty-state-view {
    min-height: 168px;
    padding: 24px 16px;
    border: 1px dashed var(--border-base);
    border-radius: var(--mobile-card-radius, 18px);
    background: color-mix(in srgb, var(--bg-primary) 82%, transparent);
  }

  .empty-state-view__icon {
    width: var(--mobile-icon-size, 40px);
    height: var(--mobile-icon-size, 40px);
    font-size: 20px;
  }

  .empty-state-view__description {
    font-size: 12px;
  }
}
</style>
