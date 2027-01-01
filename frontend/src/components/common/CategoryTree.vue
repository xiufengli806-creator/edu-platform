<template>
  <div class="category-tree">
    <div class="tree-header">
      <span class="title">{{ title }}</span>
      <el-button v-if="showRefresh" text size="small" aria-label="刷新分类" title="刷新分类" @click="handleRefresh">
        <el-icon><Refresh /></el-icon>
      </el-button>
    </div>
    
    <el-tree
      ref="treeRef"
      :data="treeData"
      :props="defaultProps"
      :node-key="nodeKey"
      :default-expanded-keys="expandedKeys"
      :current-node-key="currentNodeKey ?? undefined"
      highlight-current
      :expand-on-click-node="false"
      @node-click="handleNodeClick"
    >
      <template #default="{ node, data }">
        <div class="tree-node">
          <span class="node-label">
            <el-icon v-if="data.icon" class="node-icon">
              <component :is="data.icon" />
            </el-icon>
            {{ node.label }}
          </span>
          <span class="node-stats" v-if="data.stats !== undefined">
            <el-badge :value="data.stats" :max="99" class="stats-badge" />
          </span>
          <span class="node-progress" v-if="data.progress !== undefined">
            <el-progress 
              :percentage="data.progress" 
              :stroke-width="4" 
              :show-text="false"
              :color="getProgressColor(data.progress)"
            />
          </span>
        </div>
      </template>
    </el-tree>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from 'vue'
import { Refresh } from '@element-plus/icons-vue'

// 树节点类型
export interface TreeNode {
  id: string | number
  label: string
  icon?: string
  children?: TreeNode[]
  stats?: number  // 统计数量
  progress?: number  // 进度百分比
  // 额外数据
  subject?: string
  dimension?: string
  level?: string
  knowledge_point_id?: string
  [key: string]: any
}

// Props
const props = withDefaults(defineProps<{
  title?: string
  data: TreeNode[]
  nodeKey?: string
  showRefresh?: boolean
  defaultExpanded?: boolean
  modelValue?: string | null
}>(), {
  title: '分类导航',
  nodeKey: 'id',
  showRefresh: true,
  defaultExpanded: true,
  modelValue: null,
})

// Emits
const emit = defineEmits<{
  (e: 'node-click', node: TreeNode): void
  (e: 'refresh'): void
  (e: 'update:modelValue', value: string | null): void
}>()

// Refs
const treeRef = ref()
const currentNodeKey = ref<string | number | null>(null)
const expandedKeys = ref<(string | number)[]>([])

// 默认props
const defaultProps = {
  children: 'children',
  label: 'label',
}

// 计算树数据
const treeData = computed(() => props.data)

// 监听modelValue变化
watch(() => props.modelValue, (val) => {
  currentNodeKey.value = val || null
}, { immediate: true })

// 监听数据变化，自动展开前两层
watch(() => props.data, (data) => {
  if (props.defaultExpanded && data.length > 0) {
    // 展开第一层
    const keys: (string | number)[] = data.map(node => node.id)
    // 展开第二层
    for (const node of data) {
      if (node.children && node.children.length > 0) {
        keys.push(...node.children.map(child => child.id))
      }
    }
    expandedKeys.value = keys
  }
}, { immediate: true })

// 进度颜色
function getProgressColor(progress: number): string {
  if (progress >= 80) return '#67c23a'
  if (progress >= 50) return '#e6a23c'
  return '#f56c6c'
}

// 节点点击
function handleNodeClick(data: TreeNode) {
  currentNodeKey.value = data.id
  emit('node-click', data)
  emit('update:modelValue', data.id as string)
}

// 刷新
function handleRefresh() {
  emit('refresh')
}

// 设置当前节点
function setCurrentKey(key: string | number | null) {
  currentNodeKey.value = key
  treeRef.value?.setCurrentKey(key)
}

// 暴露方法
defineExpose({
  setCurrentKey,
  getCurrentNode: () => treeRef.value?.getCurrentNode(),
})
</script>

<style scoped>
.category-tree {
  height: 100%;
  background: #fff;
  border-right: 1px solid #ebeef5;
  display: flex;
  flex-direction: column;
}

.tree-header {
  padding: 12px 16px;
  border-bottom: 1px solid #ebeef5;
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.tree-header .title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.category-tree :deep(.el-tree) {
  flex: 1;
  overflow-y: auto;
  padding: 8px 0;
}

.category-tree :deep(.el-tree-node__content) {
  height: 36px;
  padding: 0 16px;
}

.category-tree :deep(.el-tree-node__content:hover) {
  background-color: #f5f7fa;
}

.category-tree :deep(.el-tree-node.is-current > .el-tree-node__content) {
  background-color: #ecf5ff;
}

.tree-node {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding-right: 8px;
}

.node-label {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
}

.node-icon {
  font-size: 14px;
  color: #909399;
}

.node-stats {
  margin-left: 8px;
}

.stats-badge :deep(.el-badge__content) {
  font-size: 10px;
}

.node-progress {
  width: 60px;
  margin-left: 8px;
}

@media (max-width: 768px) {
  .category-tree {
    border-right: none;
    border-bottom: 1px solid #ebeef5;
    max-height: 200px;
  }
}
</style>
