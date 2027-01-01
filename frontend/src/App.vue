<template>
  <router-view />
</template>

<script setup lang="ts">
import { onMounted } from 'vue'
import { useAuthStore } from '@/store/auth'
import { useAppSettingsStore } from '@/store/appSettings'
import { isNativeApp } from '@/composables/useDevice'
import { useBackButton } from '@/composables/useBackButton'
import { initAutoUpdate } from '@/utils/appUpdate'
import { initGlobalClickSound } from '@/utils/soundEffects'
import { useUiMode } from '@/composables/useUiMode'

const authStore = useAuthStore()
const appSettingsStore = useAppSettingsStore()
useUiMode()

// 初始化设置
appSettingsStore.load()

// Android 系统返回键全局接管（仅原生 App 环境生效）
useBackButton()

// 原生 App 环境：初始化状态栏样式（动态导入避免 Web 端加载原生插件）
async function initNativePlugins() {
  if (!isNativeApp()) return
  try {
    const { StatusBar, Style } = await import('@capacitor/status-bar')
    await StatusBar.setStyle({ style: Style.Light })
    await StatusBar.setBackgroundColor({ color: '#ffffff' })
  } catch (e) {
    console.warn('StatusBar plugin init failed:', e)
  }
}

onMounted(() => {
  authStore.initAuth()
  initNativePlugins()
  // 启动时检查版本更新（壳 APK 和 Capacitor 环境均支持）
  initAutoUpdate()
  // 全局按键音效：所有按钮自动播放按键音
  initGlobalClickSound()
})
</script>

<style>
/* Global tokens & base styles live in styles/global.css */
</style>
