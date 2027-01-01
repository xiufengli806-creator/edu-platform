<template>
  <div class="page-container">
    <PageHeader
      title="我的作业"
      description="请从作业入口进入"
    />
    <PanelCard>
      <el-empty description="作业列表在「我的作业」入口中查看">
        <el-button type="primary" @click="$router.push('/student/assignments')">
          前往我的作业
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
