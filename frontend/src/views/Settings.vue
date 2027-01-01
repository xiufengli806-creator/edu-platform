<template>
  <div class="settings-page">
    <PageHeader title="设置" description="音效、发声人与版本更新" />

    <PanelCard title="升学配置" style="margin-bottom: 16px">
      <div class="setting-items">
        <div class="setting-item">
          <div class="setting-info">
            <span class="setting-label">升学考区</span>
            <span class="setting-desc">辽源主 / 南京辅等；影响推荐与知识地图瞄准</span>
          </div>
          <el-button type="primary" size="small" @click="$router.push({ name: 'StudentExamRegion' })">
            去配置
          </el-button>
        </div>
        <div class="setting-item">
          <div class="setting-info">
            <span class="setting-label">学习闭环</span>
            <span class="setting-desc">定卡点、选练法、短复测与下一步</span>
          </div>
          <el-button size="small" @click="$router.push({ name: 'StudentLearningLoops' })">
            打开
          </el-button>
        </div>
      </div>
    </PanelCard>

    <MobileSectionSwitcher :items="[{ key: 'sound', label: '音效' }, { key: 'feedback', label: '反馈' }, { key: 'voice', label: '发声人' }, { key: 'about', label: '版本' }]">
    <template #sound>
    <PanelCard title="音效设置">
      <div class="setting-items">
        <div class="setting-item">
          <div class="setting-info">
            <span class="setting-label">音效总开关</span>
            <span class="setting-desc">关闭后所有音效静音</span>
          </div>
          <el-switch
            :model-value="appSettings.settings.soundEnabled"
            @update:model-value="val => appSettings.update({ soundEnabled: Boolean(val) })"
          />
        </div>
        <template v-if="appSettings.settings.soundEnabled">
          <div class="setting-item sub-item">
            <div class="setting-info">
              <span class="setting-label">按键音</span>
              <span class="setting-desc">点击按钮时的提示音</span>
            </div>
            <el-switch
              :model-value="appSettings.settings.clickSound"
              @update:model-value="val => appSettings.update({ clickSound: Boolean(val) })"
            />
          </div>
          <div class="setting-item sub-item">
            <div class="setting-info">
              <span class="setting-label">答题音效</span>
              <span class="setting-desc">答对/答错时的提示音</span>
            </div>
            <el-switch
              :model-value="appSettings.settings.quizSound"
              @update:model-value="val => appSettings.update({ quizSound: Boolean(val) })"
            />
          </div>
          <div class="setting-item sub-item">
            <div class="setting-info">
              <span class="setting-label">录音提示音</span>
              <span class="setting-desc">录音开始/结束的提示音</span>
            </div>
            <el-switch
              :model-value="appSettings.settings.recordSound"
              @update:model-value="val => appSettings.update({ recordSound: Boolean(val) })"
            />
          </div>
        </template>
      </div>
    </PanelCard>

    </template>
    <template #feedback>
    <PanelCard title="答题反馈">
      <div class="setting-items">
        <div class="setting-item">
          <div class="setting-info">
            <span class="setting-label">答题特效</span>
            <span class="setting-desc">闯关答对/答错时的即时动画（不受上方音效开关影响）</span>
          </div>
        </div>
        <div class="voice-picker-row">
          <button
            v-for="opt in FX_LEVEL_OPTIONS"
            :key="opt.value"
            class="voice-chip"
            type="button"
            :aria-pressed="appSettings.settings.answerFx === opt.value"
            :class="{ active: appSettings.settings.answerFx === opt.value }"
            @click="appSettings.update({ answerFx: opt.value }); previewFx(opt.value)"
          >
            <span class="voice-name">{{ opt.label }}</span>
            <span class="voice-desc">{{ opt.desc }}</span>
          </button>
        </div>
      </div>
    </PanelCard>

    </template>
    <template #voice>
    <PanelCard title="发声人设置">
      <div class="setting-items">
        <div class="setting-item">
          <div class="setting-info">
            <span class="setting-label">中文发声人</span>
            <span class="setting-desc">识字学习、跟读闯关等中文朗读音色</span>
          </div>
        </div>
        <div v-if="zhVoices.length" class="voice-picker-row">
          <button
            v-for="v in zhVoices"
            :key="v.id"
            class="voice-chip"
            type="button"
            :aria-pressed="appSettings.settings.zhVoice === v.id"
            :class="{ active: appSettings.settings.zhVoice === v.id }"
            @click="appSettings.update({ zhVoice: appSettings.settings.zhVoice === v.id ? '' : v.id })"
          >
            <span class="voice-name">{{ v.name }}</span>
            <span class="voice-desc">{{ v.desc }}</span>
          </button>
        </div>
        <div v-else class="voice-loading">加载中...</div>

        <div class="setting-item">
          <div class="setting-info">
            <span class="setting-label">英文单词发声人</span>
            <span class="setting-desc">背单词时朗读单词的音色</span>
          </div>
        </div>
        <div v-if="enVoices.length" class="voice-picker-row">
          <button
            v-for="v in enVoices"
            :key="v.id"
            class="voice-chip"
            type="button"
            :aria-pressed="appSettings.settings.enVoice === v.id"
            :class="{ active: appSettings.settings.enVoice === v.id }"
            @click="appSettings.update({ enVoice: appSettings.settings.enVoice === v.id ? '' : v.id })"
          >
            <span class="voice-name">{{ v.name }}</span>
            <span class="voice-desc">{{ v.desc }}</span>
          </button>
        </div>
        <div v-else class="voice-loading">加载中...</div>
      </div>
    </PanelCard>

    </template>
    <template #about>
    <PanelCard title="版本与更新">
      <div class="setting-items">
        <div class="setting-item">
          <div class="setting-info">
            <span class="setting-label">自动检查更新</span>
            <span class="setting-desc">启动 App 时自动检测新版本</span>
          </div>
          <el-switch
            :model-value="appSettings.settings.autoUpdate"
            @update:model-value="val => appSettings.update({ autoUpdate: Boolean(val) })"
          />
        </div>
        <div class="setting-item">
          <div class="setting-info">
            <span class="setting-label">当前版本</span>
            <span class="setting-version">v{{ currentVersion }}</span>
          </div>
          <el-button type="primary" size="small" :loading="checking" @click="handleCheckUpdate">
            检查更新
          </el-button>
        </div>
        <div v-if="updateResult" class="update-result">
          <span v-if="updateResult.hasUpdate" class="update-warn">
            发现新版本 v{{ updateResult.latestVersion }}
          </span>
          <span v-else class="update-ok">已是最新版本</span>
        </div>
        <div v-if="changelog" class="changelog-section">
          <div class="changelog-title">版本更新内容</div>
          <div class="changelog-content" v-html="formattedChangelog"></div>
        </div>
      </div>
    </PanelCard>

    <PanelCard title="关于">
      <div class="setting-items">
        <div class="setting-item">
          <div class="setting-info">
            <span class="setting-label">应用名称</span>
          </div>
          <span class="setting-value">墨纸学堂</span>
        </div>
      </div>
    </PanelCard>
    </template>
    </MobileSectionSwitcher>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAppSettingsStore } from '@/store/appSettings'
import { fxCorrect, fxWrong, setAnswerFxLevel, type AnswerFxLevel } from '@/utils/answerFx'
import { getCurrentVersion, manualCheckUpdate, downloadAndInstallApk } from '@/utils/appUpdate'
import { renderChangelogHtml } from '@/utils/changelog'
import { getSpeechStatus } from '@/api/speech'
import type { VoiceOption } from '@/api/speech'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
import MobileSectionSwitcher from '@/components/common/MobileSectionSwitcher.vue'

const appSettings = useAppSettingsStore()

const FX_LEVEL_OPTIONS: { value: AnswerFxLevel; label: string; desc: string }[] = [
  { value: 'full', label: '✨ 全量', desc: '迸星 · 彩纸 · 鼓励' },
  { value: 'light', label: '🌿 精简', desc: '只保留抖动与标记' },
  { value: 'off', label: '⚪ 关闭', desc: '只留音效' },
]

/** 选档位时当场给一下对/错反馈，所见即所得 */
function previewFx(level: AnswerFxLevel) {
  setAnswerFxLevel(level)
  fxCorrect()
  setTimeout(() => fxWrong(), 700)
}
const enVoices = ref<VoiceOption[]>([])
const zhVoices = ref<VoiceOption[]>([])

onMounted(async () => {
  try {
    const status = await getSpeechStatus()
    enVoices.value = status.en_voices || []
    zhVoices.value = status.zh_voices || []
  } catch { /* ignore */ }
})

const currentVersion = getCurrentVersion().versionName
const checking = ref(false)
const updateResult = ref<{
  hasUpdate: boolean
  latestVersion?: string
  changelog?: string
  apkUrl?: string
  apkSize?: number
  isForceUpdate?: boolean
} | null>(null)

const changelog = computed(() => updateResult.value?.changelog || '')
const formattedChangelog = computed(() => renderChangelogHtml(changelog.value))

async function handleCheckUpdate() {
  checking.value = true
  try {
    const result = await manualCheckUpdate()
    updateResult.value = result
    if (result.hasUpdate) {
      showUpdateDialog(result)
    }
  } catch (e) {
    ElMessage.error('检查更新失败')
  } finally {
    checking.value = false
  }
}

function showUpdateDialog(result: NonNullable<typeof updateResult.value>) {
  const sizeMB = result.apkSize ? `${(result.apkSize / 1024 / 1024).toFixed(1)}MB` : ''
  // 历史数据 version_name 可能自带 v 前缀，归一化后再展示，避免双 v
  const stripV = (s?: string) => String(s || '').replace(/^v/i, '')
  const pill = (txt: string) =>
    `<span style="background:rgba(255,255,255,.22);color:#fff;font-size:11px;font-weight:700;padding:2px 9px;border-radius:999px">${txt}</span>`

  const content = `
    <div style="text-align:left">
      <div style="border-radius:14px;overflow:hidden;border:1px solid rgba(249,115,22,.28);box-shadow:0 10px 26px rgba(249,115,22,.14)">
        <div style="background:linear-gradient(135deg,#f59e0b 0%,#f97316 60%,#ef4444 135%);padding:15px 16px 13px;display:flex;align-items:center;gap:12px">
          <span style="font-size:30px;line-height:1;filter:drop-shadow(0 2px 4px rgba(0,0,0,.2))">🚀</span>
          <div style="flex:1;min-width:0">
            <div style="color:#fff;font-size:16px;font-weight:800;letter-spacing:.5px">新版本来啦！</div>
            <div style="margin-top:5px;display:flex;align-items:center;gap:6px;flex-wrap:wrap">
              ${pill(`v${stripV(currentVersion)} → v${stripV(result.latestVersion)}`)}
              ${sizeMB ? pill(`📦 ${sizeMB}`) : ''}
            </div>
          </div>
        </div>
        <div style="padding:13px 14px 3px;background:var(--bg-primary,#fff);max-height:250px;overflow-y:auto">
          ${renderChangelogHtml(result.changelog || '')}
        </div>
      </div>
      ${result.isForceUpdate ? '<div style="color:var(--el-color-danger,#dc2626);font-size:12.5px;margin-top:10px;font-weight:700;text-align:center">⚠️ 此版本为强制更新，更新后才能继续使用</div>' : ''}
    </div>
  `

  ElMessageBox({
    title: '发现新版本',
    message: content,
    dangerouslyUseHTMLString: true,
    showCancelButton: !result.isForceUpdate,
    confirmButtonText: '立即更新',
    cancelButtonText: '稍后再说',
    confirmButtonClass: 'el-button--primary',
    closeOnClickModal: !result.isForceUpdate,
  }).then(() => {
    downloadAndInstallApk(result.apkUrl || '')
  }).catch(() => {})
}
</script>

<style scoped>
.settings-page {
  max-width: 640px;
  margin: 0 auto;
}

.setting-items {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.setting-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 12px 0;
  border-bottom: 1px solid var(--border-light);
  gap: 12px;
}

.setting-item:last-child {
  border-bottom: none;
}

.setting-item.sub-item {
  padding-left: 12px;
}

.setting-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
  flex: 1;
  min-width: 0;
}

.setting-label {
  font-size: 15px;
  color: var(--text-primary);
  font-weight: 500;
}

.setting-desc {
  font-size: 12px;
  color: var(--text-tertiary);
}

.setting-version {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-primary);
}

.setting-value {
  font-size: 14px;
  color: var(--text-secondary);
}

.voice-loading {
  color: var(--text-tertiary);
  font-size: 13px;
  padding: 8px 0;
}

.update-result {
  padding: 8px 0 4px;
  font-size: 13px;
}

.update-warn { color: var(--el-color-warning); }
.update-ok { color: var(--el-color-success); }

.voice-picker-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  padding: 4px 0 8px;
}

.voice-chip {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 8px 16px;
  border-radius: var(--radius-md);
  background: var(--bg-secondary);
  cursor: pointer;
  transition: border-color var(--transition-fast);
  border: 1px solid transparent;
  user-select: none;
  font: inherit;
  text-align: left;
  min-height: 48px;
}

.voice-chip:focus-visible { outline: 3px solid color-mix(in srgb, var(--color-primary) 30%, transparent); outline-offset: 2px; }

.voice-chip:hover {
  border-color: var(--border-base);
}

.voice-chip.active {
  background: color-mix(in srgb, var(--color-primary) 12%, var(--bg-primary));
  border-color: var(--color-primary);
}

.voice-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}

.voice-desc {
  font-size: 11px;
  color: var(--text-tertiary);
}

.changelog-section {
  margin-top: 12px;
  padding: 12px;
  background: var(--bg-secondary);
  border-radius: var(--radius-md);
  border-left: 3px solid var(--color-primary);
}

.changelog-title {
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary);
  margin-bottom: 8px;
}

.changelog-content {
  font-size: 12px;
  color: var(--text-secondary);
  line-height: 1.6;
}

.changelog-content :deep(h3) {
  font-size: 13px;
  color: var(--text-primary);
  margin: 8px 0 4px;
}

.changelog-content :deep(h4) {
  font-size: 12px;
  color: var(--text-secondary);
  margin: 6px 0 3px;
}

.changelog-content :deep(ul) {
  margin: 4px 0;
  padding-left: 20px;
}

.changelog-content :deep(li) {
  margin: 2px 0;
}

@media (max-width: 768px) {
  .settings-page { width: 100%; }
  .setting-item { min-height: 64px; padding: 12px 0; }
  .setting-label { font-size: 14px; font-weight: 600; }
  .setting-desc { line-height: 1.6; margin-top: 3px; }
  .setting-item :deep(.el-switch) { flex-shrink: 0; }
  .setting-item.sub-item { padding-left: 0; }
  .voice-picker-row { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .voice-chip { align-items: flex-start; padding: 12px; border-color: var(--border-light); border-radius: 12px; background: var(--bg-muted); }
  .voice-chip.active { border-color: var(--color-primary); background: color-mix(in srgb, var(--color-primary) 6%, var(--bg-primary)); }
  .voice-name { font-size: 13px; }
  .voice-desc { line-height: 1.5; }
}
</style>
