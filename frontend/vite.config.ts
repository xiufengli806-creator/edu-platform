import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import legacy from '@vitejs/plugin-legacy'
import { resolve } from 'path'
import AutoImport from 'unplugin-auto-import/vite'
import Components from 'unplugin-vue-components/vite'
import { ElementPlusResolver } from 'unplugin-vue-components/resolvers'

const buildDate = new Date()
const appBuildDate = [
  buildDate.getFullYear(),
  String(buildDate.getMonth() + 1).padStart(2, '0'),
  String(buildDate.getDate()).padStart(2, '0'),
  String(buildDate.getHours()).padStart(2, '0'),
  String(buildDate.getMinutes()).padStart(2, '0'),
].join('')

export default defineConfig({
  base: '/',  // 确保资源使用绝对路径，避免嵌套路由下动态导入 404
  // 旧内核兼容：目标 Chrome 74（学习机 WebView 版本）
  // 仅作用于生产构建。不要设顶层 esbuild.target=es2017：
  // 会把 import.meta.hot 错误改写成空对象，开发环境白屏。
  build: {
    target: 'es2017',
  },
  plugins: [
    vue(),
    // 旧内核兼容（品牌学习机等 Android WebView 版本低，无法解析 ES Module/新语法）
    // ⚠️ @vitejs/plugin-legacy 在当前 babel 组合下崩溃（Scope.push declarations null），
    // 待解决后启用；当前白屏修复走 capacitor androidScheme=http 方案
    // legacy({ targets: ['chrome >= 49'], modernPolyfills: false }),
    AutoImport({
      imports: ['vue', 'vue-router', 'pinia'],
      resolvers: [ElementPlusResolver()],
      dts: 'src/auto-imports.d.ts',
    }),
    Components({
      resolvers: [ElementPlusResolver()],
      dts: 'src/components.d.ts',
    }),
  ],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src'),
    },
  },
  define: {
    // 与服务端发布脚本的本地时间版本号保持一致，避免 UTC 时差导致新包无法被识别。
    __APP_BUILD_DATE__: JSON.stringify(appBuildDate),
  },
  server: {
    host: '0.0.0.0', // 对局域网开放，手机同 Wi-Fi 可访问开发机预览移动端
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
      '/uploads': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
