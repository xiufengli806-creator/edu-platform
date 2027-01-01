import type { CapacitorConfig } from '@capacitor/cli'

const config: CapacitorConfig = {
  appId: 'com.edu.aiplatform',
  appName: 'AI学习平台',
  webDir: 'dist',
  android: {
    allowMixedContent: true,
  },
  server: {
    // 使用本地打包文件加载，后端 API 通过 VITE_API_BASE_URL 配置。
    cleartext: true,
    // 关键修复：WebView 方案改为 http。
    // 默认 https 时 origin=https://localhost，而视频是 http://60.205.216.41/...，
    // 安卓原生播放器按“混合内容”直接拒绝（MediaError=SRC_NOT_SUPPORTED(4)），
    // 且 allowMixedContent 只作用于 WebView 自身资源加载、管不到原生播放器。
    // 改为 http 后 origin=http://localhost，视频不再是混合内容，可正常拉流。
    // Android 上 localhost 属可信源，http://localhost 仍是安全上下文，麦克风不受影响。
    androidScheme: 'http',
    // 关键：把服务器主机加入 allowNavigation。
    // 否则 Capacitor 的 WebViewClient 会把 <video>/<img> 发出的
    // http://60.205.216.41/uploads/... 请求当成“非同源本地资源”，
    // 走 handleLocalRequest 在打包资源里查找→找不到→加载失败，
    // 请求根本不会发往服务器（axios 走原生 CapacitorHttp 不受影响，故 API 正常）。
    // 列入后 shouldInterceptRequest 判定为放行，媒体请求才会真正打到 nginx。
    allowNavigation: ['60.205.216.41', '10.0.2.2', 'localhost', '10.11.28.198'],
  },
  plugins: {
    SplashScreen: {
      launchShowDuration: 1500,
      launchAutoHide: true,
      backgroundColor: '#1a1a2e',
      showSpinner: false,
    },
    StatusBar: {
      style: 'DARK',
      backgroundColor: '#ffffff',
    },
  },
}

export default config
