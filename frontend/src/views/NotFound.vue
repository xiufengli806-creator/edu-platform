<template>
  <div class="not-found">
    <div class="nf-card">
      <div class="nf-code">404</div>
      <h2 class="nf-title">这个页面找不到啦</h2>
      <p class="nf-desc">
        地址 <code>{{ attemptedPath }}</code> 没有对应的页面，可能是链接写错或页面已下线。
      </p>
      <div class="nf-actions">
        <el-button @click="goBack">返回上一页</el-button>
        <el-button type="primary" @click="goHome">回到首页</el-button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

const route = useRoute()
const router = useRouter()

// matched 为空说明没有任何路由接住这个地址，直接把原始路径摊出来便于排查
const attemptedPath = computed(() => route.fullPath)

function goBack() {
  if (window.history.length > 1) router.back()
  else router.replace('/portal')
}

function goHome() {
  router.replace('/portal')
}
</script>

<style scoped>
.not-found {
  min-height: 60vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
}

.nf-card {
  max-width: 460px;
  width: 100%;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.06);
  padding: 32px 24px;
  text-align: center;
}

.nf-code {
  font-size: 56px;
  font-weight: 700;
  color: #dcdfe6;
  line-height: 1;
}

.nf-title {
  margin: 12px 0 8px;
  font-size: 18px;
  color: #303133;
}

.nf-desc {
  margin: 0 0 20px;
  font-size: 13px;
  color: #909399;
  word-break: break-all;
}

.nf-desc code {
  background: #f5f7fa;
  padding: 2px 6px;
  border-radius: 4px;
}

.nf-actions {
  display: flex;
  gap: 12px;
  justify-content: center;
}
</style>
