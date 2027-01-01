<template>
  <!-- hero 变体：委托 LearningHero 的场景封面（需页面根节点提供 --subject-*） -->
  <LearningHero
    v-if="variant === 'hero'"
    :title="title"
    :subtitle="subtitle"
    :description="description"
    :watermark="watermark"
    :pattern="pattern"
  >
    <template v-if="$slots.icon" #icon>
      <slot name="icon" />
    </template>
  </LearningHero>

  <!-- plain 变体：保持原有白底渐变头部（其余页面向后兼容） -->
  <header v-else class="learn-hub-header">
    <div class="learn-hub-header__icon" aria-hidden="true">
      <slot name="icon" />
    </div>
    <div class="learn-hub-header__text">
      <h1>{{ title }}</h1>
      <p v-if="description">{{ description }}</p>
    </div>
  </header>
</template>

<script setup lang="ts">
import LearningHero from './LearningHero.vue'

defineProps<{
  title: string
  description?: string
  /** 变体：plain 保持原有白底头部；hero 使用场景封面 */
  variant?: 'plain' | 'hero'
  /** 仅 hero 变体：副标题/场景名 */
  subtitle?: string
  /** 仅 hero 变体：水印字符（emoji 或单字） */
  watermark?: string
  /** 仅 hero 变体：场景纹样名 */
  pattern?: string
}>()
</script>

<style scoped>
.learn-hub-header {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 20px;
  margin-bottom: 4px;
  border-radius: var(--radius-xl);
  background:
    linear-gradient(
      135deg,
      color-mix(in srgb, var(--color-primary) 14%, var(--bg-primary)) 0%,
      var(--bg-primary) 70%
    );
  box-shadow: var(--shadow-sm);
}

.learn-hub-header__icon {
  width: 52px;
  height: 52px;
  border-radius: var(--radius-full);
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  background: var(--color-primary);
  color: var(--text-inverse);
}

.learn-hub-header__icon :deep(svg) {
  width: 24px;
  height: 24px;
}

.learn-hub-header__text h1 {
  margin: 0 0 4px;
  font-size: 1.35rem;
  color: var(--text-primary);
}

.learn-hub-header__text p {
  margin: 0;
  font-family: var(--font-family-sans);
  font-size: 13px;
  color: var(--text-secondary);
}
</style>
