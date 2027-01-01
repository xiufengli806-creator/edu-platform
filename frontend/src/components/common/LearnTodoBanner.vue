<template>
  <!-- 待办横幅：三个乐园页统一的「可行动提示」条，tone 驱动配色；done 态不可点、无按钮。
       交互语义二选一（P0-4）：有 action 按钮时只保留按钮可点；无按钮时整条作为按钮 -->
  <div
    class="todo-banner"
    :class="[`tone-${tone}`, { 'is-done': done, 'has-action': !done && !!action }]"
    :role="wholeClickable ? 'button' : undefined"
    :tabindex="wholeClickable ? 0 : undefined"
    @click="onContainerClick"
    @keydown.enter.prevent="onContainerClick"
    @keydown.space.prevent="onContainerClick"
  >
    <span class="todo-icon" aria-hidden="true">
      <el-icon v-if="icon"><component :is="icon" /></el-icon>
      <span v-else-if="emoji" class="todo-emoji">{{ emoji }}</span>
    </span>
    <span class="todo-text">
      <slot><span v-html="text"></span></slot>
    </span>
    <el-button
      v-if="!done && action"
      :type="buttonType"
      round
      size="small"
      @click="onClick"
    >{{ action }}</el-button>
    <span v-else-if="!done && !action" class="todo-arrow" aria-hidden="true">›</span>
  </div>
</template>

<script setup lang="ts">
import { computed, type Component } from 'vue'

type TodoTone = 'warning' | 'danger' | 'success' | 'info'

const props = withDefaults(
  defineProps<{
    tone?: TodoTone
    icon?: Component
    emoji?: string
    /** 文案，允许内联 <b> 高亮（内容由调用方控制） */
    text?: string
    /** 右侧按钮文案；为空则整条可点（箭头提示） */
    action?: string
    /** 完成态：不可点、不显示按钮 */
    done?: boolean
  }>(),
  {
    tone: 'warning',
    icon: undefined,
    emoji: undefined,
    text: '',
    action: undefined,
    done: false,
  },
)

const emit = defineEmits<{ click: [] }>()

const clickable = computed(() => !props.done)
// 带 action 时容器不再充当按钮，避免「button 嵌 button」
const wholeClickable = computed(() => clickable.value && !props.action)

const buttonType = computed(() => {
  if (props.tone === 'danger') return 'danger'
  if (props.tone === 'success') return 'success'
  if (props.tone === 'info') return 'primary'
  return 'warning'
})

function onContainerClick() {
  if (!wholeClickable.value) return
  emit('click')
}

function onClick() {
  if (!clickable.value) return
  emit('click')
}
</script>

<style scoped>
.todo-banner {
  position: relative;
  overflow: hidden;
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 52px;
  padding: 12px 16px 12px 18px;
  border-radius: var(--radius-lg);
  border: 1px solid transparent;
  background: var(--bg-primary);
  transition: transform var(--transition-fast);
  -webkit-tap-highlight-color: transparent;
}

.todo-banner::before {
  position: absolute;
  top: 12px;
  bottom: 12px;
  left: 0;
  width: 3px;
  border-radius: 0 4px 4px 0;
  background: currentColor;
  opacity: 0.58;
  content: '';
}

.todo-banner:not(.is-done) {
  cursor: pointer;
}

.todo-banner:not(.is-done):hover {
  transform: translateY(-1px);
}

.todo-banner:not(.is-done):active {
  transform: scale(0.99);
}

/* 有独立按钮时整条不再响应点击手势，去掉可点错觉 */
.todo-banner.has-action {
  cursor: default;
}

.todo-banner.has-action:hover {
  transform: none;
}

.todo-banner.has-action:active {
  transform: none;
}

.todo-icon {
  display: flex;
  align-items: center;
  font-size: 20px;
  color: var(--text-secondary);
  flex-shrink: 0;
}

.todo-emoji {
  line-height: 1;
}

.todo-text {
  flex: 1;
  min-width: 0;
  font-size: 14px;
  color: var(--text-secondary);
}

.todo-text :deep(b) {
  color: var(--text-primary);
  font-weight: 700;
}

.todo-arrow {
  font-size: 18px;
  color: var(--text-tertiary);
  flex-shrink: 0;
}

/* tone 配色 */
.tone-warning {
  color: var(--color-warning);
  background: color-mix(in srgb, var(--color-warning) 12%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--color-warning) 28%, var(--border-light));
}

.tone-danger {
  color: var(--color-danger);
  background: color-mix(in srgb, var(--color-danger) 10%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--color-danger) 24%, var(--border-light));
}

.tone-success {
  color: var(--color-success);
  background: color-mix(in srgb, var(--color-success) 12%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--color-success) 28%, var(--border-light));
}

.tone-info {
  color: var(--subject-base, var(--color-primary));
  background: color-mix(in srgb, var(--subject-base, var(--color-primary)) 10%, var(--bg-primary));
  border-color: color-mix(in srgb, var(--subject-base, var(--color-primary)) 24%, var(--border-light));
}

.is-done {
  cursor: default;
}
</style>
