<template>
  <div class="mobile-tree-filter">
    <el-select :model-value="board" aria-label="选择板块" @update:model-value="$emit('update:board', String($event))">
      <el-option v-for="item in boards" :key="item.code" :label="item.name" :value="item.code" />
    </el-select>
    <el-select :model-value="category" aria-label="选择分类" @update:model-value="$emit('update:category', String($event))">
      <el-option v-for="item in categories" :key="item.code" :label="item.name" :value="item.code" />
    </el-select>
  </div>
</template>
<script setup lang="ts">
defineProps<{ boards: { code: string; name: string }[]; categories: { code: string; name: string }[]; board?: string; category?: string }>()
defineEmits<{ 'update:board': [code: string]; 'update:category': [code: string] }>()
</script>
<style scoped>
.mobile-tree-filter { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin: 12px 0; }
.mobile-tree-filter :deep(.el-select) { min-width: 0; }
</style>
