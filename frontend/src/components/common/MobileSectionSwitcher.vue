<template>
  <div class="mobile-section-switcher">
    <div v-if="isMobile" class="section-switcher" role="tablist" aria-label="内容分类">
      <button v-for="item in items" :id="`${id}-${item.key}-tab`" :key="item.key" type="button" role="tab"
        :aria-selected="active === item.key" :aria-controls="`${id}-${item.key}-panel`"
        :tabindex="active === item.key ? 0 : -1" :class="{ active: active === item.key }"
        @click="active = item.key" @keydown="onKey($event, item.key)">{{ item.label }}</button>
    </div>
    <div v-for="item in items" v-show="!isMobile || active === item.key" :id="`${id}-${item.key}-panel`" :key="item.key"
      :role="isMobile ? 'tabpanel' : undefined" :aria-labelledby="isMobile ? `${id}-${item.key}-tab` : undefined" class="section-panel">
      <slot :name="item.key" />
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, useId } from 'vue'
import { useDevice } from '@/composables/useDevice'

const props = defineProps<{ items: { key: string; label: string }[]; initial?: string }>()
const { isMobile } = useDevice()
const id = useId()
const active = ref(props.initial || props.items[0]?.key)
function onKey(event: KeyboardEvent, key: string) {
  if (!['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) return
  event.preventDefault()
  const index = props.items.findIndex(item => item.key === key)
  const next = event.key === 'Home' ? 0 : event.key === 'End' ? props.items.length - 1
    : (index + (event.key === 'ArrowRight' ? 1 : -1) + props.items.length) % props.items.length
  active.value = props.items[next].key
  const buttons = (event.currentTarget as HTMLElement).parentElement?.querySelectorAll('button')
  buttons?.[next]?.focus()
}
</script>

<style scoped>
.mobile-section-switcher { min-width: 0; display: grid; gap: 14px; }
.section-panel { min-width: 0; }
.section-switcher { display: flex; padding: 4px; gap: 4px; border-radius: 12px; background: #e8e3dc; border: 1px solid #dcd5cc; }
.section-switcher button { flex: 1; min-width: 0; min-height: 44px; padding: 8px 4px; border: 0; border-radius: 9px; background: transparent; color: var(--text-secondary); font: inherit; font-size: 13px; cursor: pointer; }
.section-switcher button.active { background: #fff; color: var(--subject-base, var(--color-primary)); font-weight: 600; box-shadow: var(--shadow-sm); }
.section-switcher button:focus-visible { outline: 2px solid var(--color-primary); outline-offset: -2px; }
</style>
