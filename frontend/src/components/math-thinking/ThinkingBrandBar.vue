<template>
  <header class="thinking-brand-bar">
    <button v-if="back" type="button" class="thinking-icon-button" aria-label="返回" @click="$emit('back')">
      <el-icon><ArrowLeft /></el-icon>
    </button>
    <div class="thinking-brand">
      <span class="thinking-brand__mark">思</span>
      <div>
        <strong>数学思维馆</strong>
        <small>纸上思维实验室</small>
      </div>
    </div>
    <div class="thinking-level" aria-label="一年级">
      <span>一年级</span>
      <b>1</b>
    </div>
  </header>
</template>

<script setup lang="ts">
import { ArrowLeft } from '@element-plus/icons-vue'

defineProps<{ back?: boolean }>()
defineEmits<{ back: [] }>()
</script>

<style scoped>
.thinking-brand-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 62px;
}

.thinking-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.thinking-brand__mark {
  display: grid;
  width: 36px;
  height: 36px;
  place-items: center;
  border-radius: 11px 11px 11px 4px;
  color: white;
  background: #3f4db4;
  box-shadow: 3px 3px 0 #ffca66;
  font-family: var(--font-family-display);
  font-size: 20px;
}

.thinking-brand strong,
.thinking-brand small {
  display: block;
  white-space: nowrap;
}

.thinking-brand strong {
  font-family: var(--font-family-display);
  font-size: 16px;
  letter-spacing: .04em;
}

.thinking-brand small {
  margin-top: 1px;
  color: #77798a;
  font-size: 10px;
}

.thinking-level {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: auto;
  padding: 5px 6px 5px 12px;
  border: 1px solid rgba(32, 36, 60, .08);
  border-radius: 999px;
  background: rgba(255, 255, 255, .72);
  font-size: 11px;
  font-weight: 700;
}

.thinking-level b {
  display: grid;
  width: 27px;
  height: 27px;
  place-items: center;
  border-radius: 50%;
  background: #ffca66;
  font-size: 14px;
}

.thinking-icon-button {
  display: grid;
  width: var(--touch-target);
  height: var(--touch-target);
  flex: 0 0 auto;
  place-items: center;
  padding: 0;
  border: 1px solid rgba(32, 36, 60, .08);
  border-radius: 13px;
  color: #20243c;
  background: rgba(255, 255, 255, .78);
  cursor: pointer;
}

@media (max-width: 420px) {
  .thinking-brand-bar { gap: 8px; }
  .thinking-level span { display: none; }
  .thinking-brand small { display: none; }
}
</style>
