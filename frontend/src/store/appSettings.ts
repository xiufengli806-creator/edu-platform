/**
 * App 设置 Store
 * 
 * 管理全局设置项（音效、自动更新等），使用 localStorage 持久化
 */
import { reactive } from 'vue'
import { defineStore } from 'pinia'
import { setSoundSettings } from '@/utils/soundEffects'

const APP_SETTINGS_KEY = 'edu-app-settings'

export interface AppSettings {
  /** 音效总开关 */
  soundEnabled: boolean
  /** 按键音 */
  clickSound: boolean
  /** 按键音风格 */
  clickSoundStyle: 'bubble' | 'wood' | 'piano' | 'none'
  /** 答题对错音 */
  quizSound: boolean
  /** 录音提示音 */
  recordSound: boolean
  /** 答题视觉特效档位 */
  answerFx: 'off' | 'light' | 'full'
  /** 自动检查更新 */
  autoUpdate: boolean
  /** 英文单词发声人 */
  enVoice: string
  /** 中文发声人 */
  zhVoice: string
}

const DEFAULT_SETTINGS: AppSettings = {
  soundEnabled: true,
  clickSound: true,
  clickSoundStyle: 'bubble',
  quizSound: true,
  recordSound: true,
  answerFx: 'full',
  autoUpdate: true,
  enVoice: '',
  zhVoice: '',
}

export const useAppSettingsStore = defineStore('appSettings', () => {
  const settings = reactive<AppSettings>({ ...DEFAULT_SETTINGS })

  function load() {
    try {
      const raw = localStorage.getItem(APP_SETTINGS_KEY)
      if (raw) {
        const parsed = JSON.parse(raw)
        Object.assign(settings, { ...DEFAULT_SETTINGS, ...parsed })
      }
    } catch {
      Object.assign(settings, { ...DEFAULT_SETTINGS })
    }
    // 同步音效设置到 soundEffects 模块
    syncSoundSettings()
  }

  function save() {
    localStorage.setItem(APP_SETTINGS_KEY, JSON.stringify(settings))
    syncSoundSettings()
  }

  function update(partial: Partial<AppSettings>) {
    Object.assign(settings, partial)
    save()
  }

  function syncSoundSettings() {
    // 走 setSoundSettings 而非直接写 localStorage：
    // soundEffects 模块缓存了配置，直写会导致切换后当次会话不生效
    setSoundSettings({
      enabled: settings.soundEnabled,
      clickSound: settings.clickSound,
      clickSoundStyle: settings.clickSoundStyle,
      quizSound: settings.quizSound,
      recordSound: settings.recordSound,
      answerFx: settings.answerFx,
    })
  }

  function reset() {
    Object.assign(settings, { ...DEFAULT_SETTINGS })
    save()
  }

  return { settings, load, save, update, reset }
})
