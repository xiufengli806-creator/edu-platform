<template>
  <div class="knowledge-graph-wrap">
    <!-- 图例 -->
    <div class="graph-legend" :class="{ 'legend-simple': simple }">
      <template v-if="mode === 'student' && simple">
        <span class="legend-item"><i class="dot" style="background:#67c23a"></i>我会啦 🌟</span>
        <span class="legend-item"><i class="dot" style="background:#f56c6c"></i>要小心 ❗</span>
        <span class="legend-item"><i class="dot" style="background:#e6a23c"></i>再练练 💪</span>
        <span class="legend-item"><i class="dot" style="background:#d3d6dc"></i>还没学</span>
      </template>
      <template v-else-if="mode === 'student'">
        <span class="legend-item"><i class="dot" style="background:#67c23a"></i>真会</span>
        <span class="legend-item"><i class="dot" style="background:#f56c6c"></i>假会</span>
        <span class="legend-item"><i class="dot" style="background:#e6a23c"></i>模糊</span>
        <span class="legend-item"><i class="dot" style="background:#909399"></i>空白</span>
        <span class="legend-item"><i class="dot" style="background:#d3d6dc"></i>未测</span>
      </template>
      <template v-else>
        <span class="legend-item"><i class="dot" style="background:#f56c6c"></i>严重薄弱</span>
        <span class="legend-item"><i class="dot" style="background:#e6a23c"></i>轻度薄弱</span>
        <span class="legend-item"><i class="dot" style="background:#67c23a"></i>正常</span>
      </template>
      <template v-if="!simple">
        <span class="legend-divider">|</span>
        <span class="legend-item"><i class="line solid"></i>前置关系</span>
        <span class="legend-item"><i class="line dashed"></i>共现关系</span>
      </template>
      <template v-else>
        <span class="legend-divider">|</span>
        <span class="legend-item"><i class="line solid"></i>先学它 → 再学我</span>
      </template>
    </div>

    <!-- 图谱容器 -->
    <div ref="chartRef" class="graph-container" v-loading="loading"></div>

    <el-empty v-if="!loading && nodes.length === 0" description="该范围暂无知识点数据" :image-size="80" />
  </div>
</template>

<script setup lang="ts">
import { ref, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
import * as echarts from 'echarts'
import type { GraphNode, GraphEdge } from '@/api/knowledgeGraph'

const props = withDefaults(
  defineProps<{
    nodes: GraphNode[]
    edges: GraphEdge[]
    categories?: string[]
    mode?: 'student' | 'teacher'
    loading?: boolean
    /** 低年级简化模式：儿童文案、隐藏共现边、大节点大字体（2C-2） */
    simple?: boolean
  }>(),
  {
    categories: () => [],
    mode: 'student',
    loading: false,
    simple: false,
  }
)

const emit = defineEmits<{
  (e: 'node-click', node: GraphNode): void
}>()

const chartRef = ref<HTMLElement | null>(null)
let chart: echarts.ECharts | null = null

// 学生视图掌握状态颜色
const masteryColors: Record<string, string> = {
  mastered: '#67c23a',
  false_mastery: '#f56c6c',
  fuzzy: '#e6a23c',
  blank: '#909399',
  untested: '#d3d6dc',
}

// 教师视图薄弱度颜色
const weakColors: Record<string, string> = {
  severe: '#f56c6c',
  mild: '#e6a23c',
  none: '#67c23a',
}

const masteryLabels: Record<string, string> = {
  mastered: '真会',
  false_mastery: '假会',
  fuzzy: '模糊',
  blank: '空白',
  untested: '未测',
}

// 低年级简化模式的儿童化文案（空白/未测合并为"还没学"，不给孩子负面标签）
const simpleLabels: Record<string, string> = {
  mastered: '我会啦 🌟',
  false_mastery: '要小心 ❗',
  fuzzy: '再练练 💪',
  blank: '还没学',
  untested: '还没学',
}

const weakLabels: Record<string, string> = {
  severe: '严重薄弱',
  mild: '轻度薄弱',
  none: '正常',
}

function nodeColor(node: GraphNode): string {
  if (props.mode === 'teacher') {
    return weakColors[node.weak_level || 'none'] || '#67c23a'
  }
  if (props.simple && (node.mastery_status === 'blank' || !node.mastery_status)) {
    return masteryColors.untested // 简化模式：空白与未测同色（"还没学"）
  }
  return masteryColors[node.mastery_status || 'untested'] || '#d3d6dc'
}

function buildOption(): echarts.EChartsOption {
  const nodeCount = props.nodes.length
  // 节点大小随数量自适应；简化模式整体放大一档，低年级孩子看得清、点得准
  const symbolSize = props.simple
    ? (nodeCount > 60 ? 30 : nodeCount > 30 ? 40 : 52)
    : (nodeCount > 60 ? 22 : nodeCount > 30 ? 30 : 40)
  const labelSize = props.simple
    ? (nodeCount > 60 ? 12 : 14)
    : (nodeCount > 60 ? 10 : 12)

  const graphNodes = props.nodes.map((n) => ({
    id: n.id,
    name: n.name,
    category: n.category || '其他',
    symbolSize,
    itemStyle: { color: nodeColor(n) },
    label: {
      show: true,
      fontSize: labelSize,
      overflow: 'truncate' as const,
      width: props.simple ? 110 : 90,
    },
    // 附加原始数据
    _raw: n,
  }))

  // 简化模式只保留前置关系边，隐藏共现虚线边，减少视觉噪声
  const visibleEdges = props.simple
    ? props.edges.filter((e) => e.edge_type === 'prerequisite')
    : props.edges

  const graphEdges = visibleEdges.map((e) => {
    if (e.edge_type === 'prerequisite') {
      return {
        source: e.source,
        target: e.target,
        lineStyle: { type: 'solid' as const, color: '#5b8ff9', width: 1.6, curveness: 0.1 },
        symbol: ['none', 'arrow'] as [string, string],
        symbolSize: [0, 8] as [number, number],
      }
    }
    return {
      source: e.source,
      target: e.target,
      lineStyle: {
        type: 'dashed' as const,
        color: '#bbb',
        width: Math.min(1 + e.weight * 0.5, 4),
        curveness: 0.2,
      },
      symbol: ['none', 'none'] as [string, string],
    }
  })

  const categoryList = (props.categories.length > 0
    ? props.categories
    : Array.from(new Set(props.nodes.map((n) => n.category || '其他')))
  ).map((c) => ({ name: c }))

  return {
    tooltip: {
      trigger: 'item',
      formatter: (params: any) => {
        if (params.dataType === 'node') {
          const raw: GraphNode | undefined = params.data._raw
          if (!raw) return params.name
          const lines = [`<b>${raw.name}</b>`]
          if (props.simple && props.mode === 'student') {
            // 儿童文案：只告诉孩子状态，不堆术语
            const st = raw.mastery_status || 'untested'
            lines.push(raw.decayed ? '好久没练了，该复习啦 ⏰' : (simpleLabels[st] || st))
            return lines.join('<br/>')
          }
          if (raw.level) lines.push(`级别: ${raw.level}`)
          if (raw.unit) lines.push(`单元: ${raw.unit}`)
          if (props.mode === 'student' && raw.mastery_status) {
            const label = masteryLabels[raw.mastery_status] || raw.mastery_status
            lines.push(`掌握状态: ${label}${raw.decayed ? '（该复习了）' : ''}`)
          }
          if (props.mode === 'teacher' && raw.weak_level) {
            lines.push(`班级情况: ${weakLabels[raw.weak_level] || raw.weak_level}`)
          }
          return lines.join('<br/>')
        }
        return ''
      },
    },
    legend: { show: false },
    animationDuration: 800,
    series: [
      {
        type: 'graph',
        layout: 'force',
        roam: true,
        draggable: true,
        data: graphNodes,
        links: graphEdges,
        categories: categoryList,
        force: {
          repulsion: nodeCount > 60 ? 180 : 320,
          edgeLength: nodeCount > 60 ? 60 : 120,
          gravity: 0.12,
          layoutAnimation: true,
        },
        emphasis: {
          focus: 'adjacency',
          lineStyle: { width: 3 },
        },
        lineStyle: { opacity: 0.8 },
        scaleLimit: { min: 0.3, max: 3 },
      },
    ],
  }
}

function renderChart() {
  if (!chartRef.value) return
  if (!chart) {
    chart = echarts.init(chartRef.value)
    chart.on('click', (params: any) => {
      if (params.dataType === 'node' && params.data?._raw) {
        emit('node-click', params.data._raw as GraphNode)
      }
    })
  }
  chart.setOption(buildOption(), true)
}

function handleResize() {
  chart?.resize()
}

watch(
  () => [props.nodes, props.edges, props.mode, props.simple],
  async () => {
    await nextTick()
    renderChart()
  },
  { deep: true }
)

onMounted(async () => {
  await nextTick()
  renderChart()
  window.addEventListener('resize', handleResize)
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', handleResize)
  chart?.dispose()
  chart = null
})
</script>

<style scoped>
.knowledge-graph-wrap {
  position: relative;
  width: 100%;
}

.graph-legend {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  padding: 8px 12px;
  background: #fafafa;
  border-radius: 8px;
  margin-bottom: 8px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

/* 简化模式图例：字体更大更温暖 */
.graph-legend.legend-simple {
  font-size: 14px;
  background: #fff7ec;
}

.legend-item {
  display: inline-flex;
  align-items: center;
  gap: 4px;
}

.legend-divider {
  color: #dcdfe6;
}

.dot {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 50%;
}

.line {
  display: inline-block;
  width: 22px;
  height: 0;
}

.line.solid {
  border-top: 2px solid #5b8ff9;
}

.line.dashed {
  border-top: 2px dashed #bbb;
}

.graph-container {
  width: 100%;
  height: 620px;
  background: #fff;
  border-radius: 10px;
  border: 1px solid var(--el-border-color-lighter);
}
</style>
