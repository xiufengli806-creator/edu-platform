<template>
  <!-- 双列紧凑磁贴：图标芯片 + 标题 + 一行短描述，角标/标签挂在右上 -->
  <div class="tile-grid" :class="[`tile-grid--${density}`, `tile-grid--${layout}`]">
    <button
      v-for="(item, idx) in items"
      :key="item.title"
      type="button"
      class="tile"
      :style="{ '--tc': item.color || 'var(--color-primary)', animationDelay: `${idx * stagger}ms` }"
      :aria-label="item.desc ? `${item.title}，${item.desc}` : item.title"
      @click="pick(item)"
    >
      <span
        v-if="item.corner"
        class="tile-corner"
        aria-hidden="true"
        :style="cornerStyle(item.corner)"
      ></span>
      <span class="tile-chip">
        <el-icon v-if="item.icon"><component :is="item.icon" /></el-icon>
        <span v-else class="tile-emoji">{{ item.emoji }}</span>
      </span>
      <span class="tile-body">
        <span class="tile-title">{{ item.title }}</span>
        <span v-if="item.desc" class="tile-desc">{{ item.desc }}</span>
      </span>
      <span v-if="item.badge" class="tile-badge">{{ item.badge > 99 ? '99+' : item.badge }}</span>
      <span v-else-if="item.tag" class="tile-tag">{{ item.tag }}</span>
    </button>
  </div>
</template>

<script setup lang="ts">
import { useRouter } from 'vue-router'
import type { LearnTileItem } from './learnTile'
import { getPattern, type PatternName } from './subjectPatterns'

withDefaults(defineProps<{
  items: LearnTileItem[]
  /** 入场错峰间隔（ms），置 0 关闭动画 */
  stagger?: number
  /** 密度：compact 保持原有紧凑外观；comfortable 加大内边距与行高 */
  density?: 'compact' | 'comfortable'
  /** 排版：row 用于常规横向磁贴；stacked 用于窄屏双列入口 */
  layout?: 'row' | 'stacked' | 'list'
}>(), { stagger: 45, density: 'compact', layout: 'row' })

const emit = defineEmits<{ select: [item: LearnTileItem] }>()

const router = useRouter()

function pick(item: LearnTileItem) {
  if (item.path) router.push(item.path)
  emit('select', item)
}

/** 右下角主题插画角标：低透明、取色于磁贴主题色 --tc */
function cornerStyle(name: PatternName) {
  const def = getPattern(name)
  if (!def) return { display: 'none' }
  const style: Record<string, string> = {
    backgroundColor: 'var(--tc)',
    maskImage: def.url,
    webkitMaskImage: def.url,
    maskRepeat: 'no-repeat',
    webkitMaskRepeat: 'no-repeat',
    maskPosition: 'right bottom',
    webkitMaskPosition: 'right bottom',
    maskSize: `${def.size * 0.5}px`,
    webkitMaskSize: `${def.size * 0.5}px`,
  }
  return style
}
</script>

<style scoped>
.tile-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}

.tile {
  position: relative;
  display: flex;
  align-items: center;
  gap: 10px;
  min-height: 78px;
  padding: 13px 12px 13px 15px;
  border-radius: var(--radius-lg);
  border: 1px solid var(--border-light);
  background:
    linear-gradient(90deg, color-mix(in srgb, var(--tc) 5%, var(--bg-primary)), var(--bg-primary) 48%),
    var(--bg-primary);
  cursor: pointer;
  text-align: left;
  font: inherit;
  color: inherit;
  opacity: 0;
  animation: tile-in 0.35s ease-out forwards;
  transition: transform var(--transition-fast), border-color var(--transition-fast), box-shadow var(--transition-fast), background var(--transition-fast);
}

.tile::before {
  position: absolute;
  top: 15px;
  bottom: 15px;
  left: 0;
  width: 3px;
  border-radius: 0 4px 4px 0;
  background: var(--tc);
  opacity: 0.72;
  content: '';
}

@keyframes tile-in {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}

/* 右下角主题插画角标（mask 上色，低透明不抢内容） */
.tile-corner {
  position: absolute;
  inset: 0;
  z-index: 0;
  opacity: 0.08;
  pointer-events: none;
}

/* 磁贴内容位于角标之上 */
.tile-chip,
.tile-body {
  position: relative;
  z-index: 1;
}

/* 密度变体：compact 为默认外观；comfortable 加大内边距/芯片/行高 */
.tile-grid--comfortable {
  gap: 12px;
}

.tile-grid--comfortable .tile {
  padding: 17px 15px 17px 18px;
  min-height: 98px;
}

.tile-grid--comfortable .tile-chip {
  width: 48px;
  height: 48px;
}

.tile-grid--comfortable .tile-title {
  font-size: 15px;
}

/* 移动首页：图标与文案上下排，释放完整文字宽度，避免描述被挤成碎行。 */
.tile-grid--stacked {
  gap: 10px;
}

.tile-grid--stacked .tile {
  align-items: flex-start;
  flex-direction: column;
  gap: 12px;
  min-height: 124px;
  padding: 14px;
  border-color: color-mix(in srgb, var(--tc) 13%, var(--border-light));
  background: var(--bg-primary);
  box-shadow: 0 10px 24px -24px rgb(21 32 43 / 0.58);
}

.tile-grid--stacked .tile::before {
  display: none;
}

.tile-grid--stacked .tile-chip {
  width: 40px;
  height: 40px;
  border: 0;
  border-radius: 12px;
}

.tile-grid--stacked .tile-body {
  width: 100%;
  gap: 4px;
}

.tile-grid--stacked .tile-title {
  width: 100%;
  font-size: 14px;
  line-height: 20px;
}

.tile-grid--stacked .tile-desc {
  width: 100%;
  color: var(--text-tertiary);
  font-size: 11px;
  line-height: 17px;
  white-space: nowrap;
  text-overflow: ellipsis;
  display: block;
}

.tile-grid--stacked .tile-corner {
  opacity: 0.045;
}

/* 辅助入口：单列轻量列表，避免与主任务卡争夺注意力。 */
.tile-grid--list {
  grid-template-columns: 1fr;
  gap: 0;
  overflow: hidden;
  padding: 2px 14px;
  border: 1px solid var(--border-light);
  border-radius: var(--mobile-card-radius, 18px);
  background: var(--bg-primary);
}

.tile-grid--list .tile {
  min-height: 62px;
  padding: 10px 0;
  border: 0;
  border-bottom: 1px solid var(--border-light);
  border-radius: 0;
  background: transparent;
  box-shadow: none;
}

.tile-grid--list .tile:last-child {
  border-bottom: 0;
}

.tile-grid--list .tile::before,
.tile-grid--list .tile-corner {
  display: none;
}

.tile-grid--list .tile-chip {
  width: var(--mobile-icon-size, 40px);
  height: var(--mobile-icon-size, 40px);
  border: 0;
  border-radius: 12px;
}

.tile-grid--list .tile-desc {
  display: block;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}

.tile:hover {
  transform: translateY(-2px);
  border-color: color-mix(in srgb, var(--tc) 40%, var(--border-light));
  box-shadow: 0 6px 16px color-mix(in srgb, var(--tc) 14%, transparent);
}

.tile:active {
  transform: scale(0.985);
}

.tile:focus-visible {
  z-index: 2;
  outline: 3px solid color-mix(in srgb, var(--tc) 34%, transparent);
  outline-offset: 2px;
}

/* 图标芯片：本色淡底 + 本色描边，emoji 与矢量图标都和谐 */
.tile-chip {
  flex-shrink: 0;
  width: 42px;
  height: 42px;
  border-radius: 14px 14px 14px 5px;
  display: flex;
  align-items: center;
  justify-content: center;
  background: color-mix(in srgb, var(--tc) 11%, var(--bg-primary));
  border: 1px solid color-mix(in srgb, var(--tc) 26%, transparent);
  color: var(--tc);
}

.tile-chip .el-icon {
  font-size: 21px;
}

.tile-emoji {
  font-size: 21px;
  line-height: 1;
}

.tile-body {
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.tile-title {
  font-size: 14px;
  font-weight: 650;
  color: var(--text-primary);
  line-height: 1.3;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.tile-desc {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.35;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

/* 未读数角标：应用通知式红点气泡 */
.tile-badge {
  position: absolute;
  top: 8px;
  right: 8px;
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 9px;
  background: #ef4444;
  color: #fff;
  font-size: 11px;
  font-weight: 700;
  line-height: 18px;
  text-align: center;
  box-shadow: 0 2px 6px rgba(239, 68, 68, 0.4);
}

/* 状态小标签：绿色描边胶囊，用于连续打卡等正向信息 */
.tile-tag {
  position: absolute;
  top: 8px;
  right: 8px;
  max-width: calc(100% - 16px);
  padding: 1px 7px;
  border-radius: 9px;
  background: color-mix(in srgb, var(--color-success) 14%, var(--bg-primary));
  border: 1px solid color-mix(in srgb, var(--color-success) 34%, transparent);
  color: var(--color-success);
  font-size: 10px;
  font-weight: 700;
  line-height: 16px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

@media (max-width: 360px) {
  .tile { padding: 10px 8px; gap: 8px; }
  .tile-chip { width: 38px; height: 38px; }

  .tile-grid--stacked .tile {
    min-height: 116px;
    padding: 12px;
    gap: 10px;
  }
}
</style>
