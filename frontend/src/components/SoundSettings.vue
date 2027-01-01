<template>
  <div class="sound-settings">
    <div class="setting-title">🔊 音效设置</div>

    <div class="setting-row">
      <div class="setting-label">
        <span class="setting-icon">{{ settings.enabled ? '🔔' : '🔕' }}</span>
        <span>音效总开关</span>
      </div>
      <el-switch v-model="settings.enabled" @change="save" />
    </div>

    <template v-if="settings.enabled">
      <div class="setting-row">
        <div class="setting-label">
          <span class="setting-icon">👆</span>
          <span>按键音</span>
        </div>
        <el-switch v-model="settings.clickSound" @change="save" />
      </div>

      <div v-if="settings.clickSound" class="setting-row style-row">
        <div class="style-options">
          <div
            v-for="opt in clickSoundOptions"
            :key="opt.value"
            class="style-option"
            :class="{ selected: settings.clickSoundStyle === opt.value }"
            @click="settings.clickSoundStyle = opt.value; save()"
          >
            <span class="style-label">{{ opt.label }}</span>
          </div>
        </div>
      </div>

      <div class="setting-row">
        <div class="setting-label">
          <span class="setting-icon">🎵</span>
          <span>答题对错音</span>
        </div>
        <el-switch v-model="settings.quizSound" @change="save" />
      </div>

      <div class="setting-row">
        <div class="setting-label">
          <span class="setting-icon">🎤</span>
          <span>录音提示音</span>
        </div>
        <el-switch v-model="settings.recordSound" @change="save" />
      </div>

      <div class="test-row">
        <el-button size="small" round @click="testSounds">试听效果</el-button>
      </div>
    </template>

    <!-- 答题特效与音效开关无关，始终可调 -->
    <div class="setting-row style-row" style="display: block">
      <div class="setting-label" style="margin-bottom: 8px">
        <span class="setting-icon">✨</span>
        <span>答题特效</span>
      </div>
      <div class="style-options">
        <div
          v-for="opt in fxLevelOptions"
          :key="opt.value"
          class="style-option"
          :class="{ selected: settings.answerFx === opt.value }"
          @click="settings.answerFx = opt.value; save(); previewFx()"
        >
          <span class="style-label">{{ opt.label }}</span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { reactive, onMounted } from 'vue'
import { getSoundSettings, setSoundSettings, playClickSound, playCorrectSound, playWrongSound, CLICK_SOUND_OPTIONS } from '@/utils/soundEffects'
import type { ClickSoundStyle, AnswerFxLevel } from '@/utils/soundEffects'
import { fxCorrect, fxWrong } from '@/utils/answerFx'

const clickSoundOptions = CLICK_SOUND_OPTIONS

const FX_LEVEL_OPTIONS: { value: AnswerFxLevel; label: string; desc: string }[] = [
  { value: 'full', label: '✨ 全量', desc: '迸星·彩纸·鼓励' },
  { value: 'light', label: '🌿 精简', desc: '只留抖动与标记' },
  { value: 'off', label: '⚪ 关闭', desc: '只留音效' },
]
const fxLevelOptions = FX_LEVEL_OPTIONS

const settings = reactive({
  enabled: true,
  clickSound: true,
  clickSoundStyle: 'bubble' as ClickSoundStyle,
  quizSound: true,
  recordSound: true,
  answerFx: 'full' as AnswerFxLevel,
})

onMounted(() => {
  const saved = getSoundSettings()
  Object.assign(settings, saved)
})

function save() {
  setSoundSettings(settings)
}

function testSounds() {
  playClickSound()
  setTimeout(() => playCorrectSound(), 300)
  setTimeout(() => playWrongSound(), 800)
  previewFx()
}

/** 当场试一下对/错特效 */
function previewFx() {
  fxCorrect()
  setTimeout(() => fxWrong(), 700)
}
</script>

<style scoped>
.sound-settings {
  background: #f9f9fb;
  border-radius: 12px;
  padding: 16px;
}

.setting-title {
  font-size: 15px;
  font-weight: 600;
  color: #333;
  margin-bottom: 12px;
}

.setting-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 0;
  border-bottom: 1px solid #eee;
}

.setting-row:last-of-type {
  border-bottom: none;
}

.setting-label {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
  color: #333;
}

.setting-icon {
  font-size: 16px;
}

.test-row {
  text-align: center;
  padding-top: 12px;
}

.style-row {
  padding: 8px 0 4px;
}

.style-options {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.style-option {
  padding: 6px 14px;
  border-radius: 20px;
  background: #f0f0f0;
  cursor: pointer;
  transition: all 0.2s;
  border: 2px solid transparent;
  font-size: 13px;
}

.style-option:hover {
  background: #e8f4fd;
}

.style-option.selected {
  background: #ecf5ff;
  border-color: var(--color-primary);
  color: var(--color-primary);
  font-weight: 600;
}

.style-label {
  pointer-events: none;
}
</style>
