/**
 * App 自动更新工具
 * 
 * 方案 C：Web 热更新（@capgo/capacitor-updater）+ APK 版本检查下载安装
 * 
 * - Web 热更新：capgo 插件自动检查并下载新的 Web 资源包，下次启动生效
 * - APK 更新：调用后端 /app-version/check 检查新版本，提示用户下载安装
 * - 版本号从项目根目录 VERSION 文件读取（构建时注入）
 * - 兼容壳 APK（无 Capacitor 环境）：版本检测正常，APK 下载用 window.open
 */
import request from '@/utils/request'

// Capacitor 动态导入（壳 APK 无 Capacitor 运行时，import 失败时降级）
let Capacitor: any = null
let Browser: any = null
let capacitorLoaded = false

async function initCapacitor() {
  if (capacitorLoaded) return
  try {
    const [capCore, capBrowser] = await Promise.all([
      import('@capacitor/core'),
      import('@capacitor/browser'),
    ])
    Capacitor = capCore.Capacitor
    Browser = capBrowser.Browser
  } catch (e) {
    // 壳 APK 环境，Capacitor 不可用
  }
  capacitorLoaded = true
}

function isNativePlatform(): boolean {
  return Capacitor?.isNativePlatform?.() ?? false
}

// 从 VERSION 文件读取版本号（vite ?raw 导入）
import versionRaw from '../../../VERSION?raw'
const CURRENT_VERSION_NAME = (versionRaw as string).trim()

// version_code 用日期构建号，每次构建自动递增
const BUILD_DATE = __APP_BUILD_DATE__
const CURRENT_VERSION_CODE = Number(BUILD_DATE)

interface UpdateInfo {
  has_update: boolean
  latest_version_code?: number
  latest_version_name?: string
  apk_url?: string
  apk_size?: number
  changelog?: string
  is_force_update?: boolean
}

/**
 * 初始化自动更新检查
 * 在 App 启动时调用（仅静默初始化 capgo，不弹窗）
 */
export async function initAutoUpdate() {
  // 先尝试加载 Capacitor（异步，不阻塞）
  await initCapacitor()

  // Capacitor 原生环境：初始化 capgo 热更新
  if (isNativePlatform()) {
    try {
      await initCapgoUpdater()
    } catch (e) {
      console.warn('[AutoUpdate] Capgo 初始化失败', e)
    }
  }

  // 所有环境（包括壳 APK）都检查 APK 版本更新
  try {
    const info = await checkApkUpdate()
    if (info?.has_update && info.is_force_update) {
      // 强制更新时弹窗提示（与设置页更新弹窗同风格）
      const { ElMessageBox } = await import('element-plus')
      const { renderChangelogHtml } = await import('./changelog')
      const stripV = (s?: string) => String(s || '').replace(/^v/i, '')
      const content = `
        <div style="text-align:left">
          <div style="border-radius:14px;overflow:hidden;border:1px solid rgba(239,68,68,.3);box-shadow:0 10px 26px rgba(239,68,68,.12)">
            <div style="background:linear-gradient(135deg,#ef4444 0%,#f97316 100%);padding:15px 16px 13px;display:flex;align-items:center;gap:12px">
              <span style="font-size:30px;line-height:1">⚠️</span>
              <div style="flex:1;min-width:0">
                <div style="color:#fff;font-size:16px;font-weight:800;letter-spacing:.5px">需要更新版本</div>
                <div style="margin-top:5px">
                  <span style="background:rgba(255,255,255,.22);color:#fff;font-size:11px;font-weight:700;padding:2px 9px;border-radius:999px">v${stripV(CURRENT_VERSION_NAME)} → v${stripV(info.latest_version_name)}</span>
                </div>
              </div>
            </div>
            <div style="padding:13px 14px 3px;background:#fff;max-height:250px;overflow-y:auto">
              ${renderChangelogHtml(info.changelog || '')}
            </div>
          </div>
          <div style="color:#dc2626;font-size:12.5px;margin-top:10px;font-weight:700;text-align:center">此版本为强制更新，更新后才能继续使用</div>
        </div>
      `
      ElMessageBox.confirm(content, '版本更新', {
        dangerouslyUseHTMLString: true,
        confirmButtonText: '立即更新',
        cancelButtonText: '稍后',
        showCancelButton: true,
      }).then(() => {
        if (info.apk_url) downloadAndInstallApk(info.apk_url)
      }).catch(() => {})
    }
  } catch (e) {
    console.warn('[AutoUpdate] 启动时检查更新失败', e)
  }
}

/**
 * 初始化 Capgo 热更新
 */
async function initCapgoUpdater() {
  try {
    const { CapacitorUpdater } = await import('@capgo/capacitor-updater')
    // 自动检查更新（静默下载）
    await CapacitorUpdater.notifyAppReady()
    console.log('[AutoUpdate] Capgo 热更新已初始化')
  } catch (e) {
    console.warn('[AutoUpdate] Capgo 初始化失败（可能未配置）', e)
  }
}

/**
 * 检查 APK 更新（仅返回信息，不弹窗）
 */
async function checkApkUpdate(): Promise<UpdateInfo | null> {
  try {
    const res = await request.get('/api/v1/app-version/check', {
      params: { current_version: CURRENT_VERSION_CODE },
    })
    const info: UpdateInfo = res.data

    if (!info.has_update) {
      console.log('[AutoUpdate] 当前已是最新版本')
      return {
        has_update: false,
        latest_version_code: CURRENT_VERSION_CODE,
        latest_version_name: CURRENT_VERSION_NAME,
        changelog: info.changelog,
      }
    }

    console.log(`[AutoUpdate] 发现新版本: v${info.latest_version_name} (${info.latest_version_code})`)
    return info
  } catch (e) {
    console.warn('[AutoUpdate] 检查 APK 更新失败', e)
    return null
  }
}

/**
 * 下载并安装 APK
 */
export async function downloadAndInstallApk(url: string) {
  if (!url) return
  const baseUrl = import.meta.env.VITE_API_BASE_URL || ''
  const fullUrl = url.startsWith('http') ? url : `${baseUrl}${url}`
  try {
    if (Browser?.open) {
      await Browser.open({ url: fullUrl })
    } else {
      // 壳 APK 环境，用 window.open 降级
      window.open(fullUrl, '_blank')
    }
  } catch (e) {
    console.warn('[AutoUpdate] 打开下载链接失败', e)
    window.open(fullUrl, '_blank')
  }
}

/**
 * 手动检查更新（设置页调用）
 */
export async function manualCheckUpdate(): Promise<{
  hasUpdate: boolean
  currentVersion: string
  latestVersion?: string
  changelog?: string
  apkUrl?: string
  apkSize?: number
  isForceUpdate?: boolean
}> {
  const info = await checkApkUpdate()
  return {
    hasUpdate: info?.has_update || false,
    currentVersion: CURRENT_VERSION_NAME,
    latestVersion: info?.latest_version_name,
    changelog: info?.changelog,
    apkUrl: info?.apk_url,
    apkSize: info?.apk_size,
    isForceUpdate: info?.is_force_update,
  }
}

/**
 * 获取当前版本信息
 */
export function getCurrentVersion() {
  return {
    versionCode: CURRENT_VERSION_CODE,
    versionName: CURRENT_VERSION_NAME,
    isNative: isNativePlatform(),
  }
}
