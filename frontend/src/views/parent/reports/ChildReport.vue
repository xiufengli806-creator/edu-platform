<template>
  <div class="page-container">
    <PageHeader
      title="孩子学习报告"
      description="报告请从「绑定学生」进入查看"
    />
    <PanelCard>
      <el-empty description="报告请从「绑定学生」进入查看">
        <el-button type="primary" @click="$router.push('/parent/bind')">
          前往绑定学生
        </el-button>
      </el-empty>
    </PanelCard>
  </div>
</template>

<script setup lang="ts">
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'
</script>

<style scoped>
.page-container {
  padding: var(--spacing-5, 20px);
}
</style>
