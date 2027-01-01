import type { Component } from 'vue'
import type { PatternName } from './subjectPatterns'

/**
 * 学习乐园入口磁贴的条目定义
 * 与 LearnTileGrid.vue 配套使用：各乐园首页只声明数据，渲染统一交给组件
 */
export interface LearnTileItem {
  title: string
  /** 一行短描述，超出宽度自动省略 */
  desc?: string
  /** 填了则组件内部直接跳转；不填则由父级监听 select 事件自行处理 */
  path?: string
  /** 主题色，可传 hex 也可传 CSS 变量（如 var(--color-success)，能跟随深浅色主题） */
  color?: string
  /** 矢量图标与 emoji 二选一 */
  icon?: Component
  emoji?: string
  /** 未读数角标（红色气泡，>99 显示 99+） */
  badge?: number
  /** 文字小标签（如「连续3天」），与 badge 互斥，badge 优先 */
  tag?: string
  /** 主题插画角标：右下角低透明纹样（缺省不渲染，不影响旧调用） */
  corner?: PatternName
}
