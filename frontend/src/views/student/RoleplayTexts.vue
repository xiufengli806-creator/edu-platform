<template>
  <div class="roleplay-texts" v-loading="loading">
    <div class="page-header">
      <h2 class="page-title">🎭 课文角色扮演</h2>
      <p class="page-desc">选一篇课文，扮演里面的角色，和小狐狸老师一起演对话！</p>
    </div>

    <el-empty v-if="!loading && texts.length === 0" description="还没有可以扮演的课文" />

    <div class="text-grid">
      <div
        v-for="text in texts"
        :key="text.id"
        class="text-card"
        @click="openSetup(text)"
      >
        <div class="text-unit">{{ text.unit }}</div>
        <div class="text-title">{{ text.title }}</div>
        <div class="text-meta">
          <span>👥 {{ text.role_count }} 个角色</span>
          <span>💬 {{ text.line_count }} 句</span>
        </div>
        <div v-if="text.last_score !== null" class="text-score">
          上次得分：{{ Math.round((text.last_score ?? 0) * 100) }} 分
          <span class="stars">{{ starsOf(text.last_score ?? 0) }}</span>
        </div>
        <div v-else class="text-score fresh">还没演过，来试试！</div>
      </div>
    </div>

    <!-- 选角色 + 难度 -->
    <el-dialog v-model="setupVisible" :title="selectedText?.title" width="min(92vw, 440px)" align-center>
      <div class="setup-section">
        <div class="setup-label">你想演谁？（其他角色由小狐狸老师配音）</div>
        <div class="role-options">
          <div
            v-for="role in playableRoles"
            :key="role.id"
            class="role-option"
            :class="{ active: chosenRole === role.id }"
            @click="chosenRole = role.id"
          >
            <div class="role-avatar">{{ role.name.charAt(0).toUpperCase() }}</div>
            <div class="role-name">{{ role.name }}</div>
          </div>
        </div>
      </div>
      <div class="setup-section">
        <div class="setup-label">难度</div>
        <el-radio-group v-model="chosenDifficulty">
          <el-radio-button value="read">照读<span class="diff-tip">看英文</span></el-radio-button>
          <el-radio-button value="hint">半脱稿<span class="diff-tip">只看中文</span></el-radio-button>
          <el-radio-button value="blind">脱稿<span class="diff-tip">无提示</span></el-radio-button>
        </el-radio-group>
      </div>
      <template #footer>
        <el-button size="large" round @click="setupVisible = false">再想想</el-button>
        <el-button type="primary" size="large" round :disabled="!chosenRole" @click="begin">
          开演！
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { getRoleplayTexts } from '@/api/roleplay'
import type { RoleplayText, RoleplayDifficulty } from '@/api/roleplay'

const router = useRouter()

const loading = ref(false)
const texts = ref<RoleplayText[]>([])

const setupVisible = ref(false)
const selectedText = ref<RoleplayText | null>(null)
const chosenRole = ref('')
const chosenDifficulty = ref<RoleplayDifficulty>('read')

const playableRoles = computed(() => selectedText.value?.roles ?? [])

function starsOf(score: number): string {
  if (score >= 0.8) return '⭐⭐⭐'
  if (score >= 0.5) return '⭐⭐'
  return '⭐'
}

function openSetup(text: RoleplayText) {
  selectedText.value = text
  chosenRole.value = text.roles[0]?.id ?? ''
  chosenDifficulty.value = 'read'
  setupVisible.value = true
}

function begin() {
  if (!selectedText.value || !chosenRole.value) return
  router.push({
    path: '/student/english/roleplay/play',
    query: {
      text_id: selectedText.value.id,
      role_id: chosenRole.value,
      difficulty: chosenDifficulty.value,
    },
  })
}

onMounted(async () => {
  loading.value = true
  try {
    const result = await getRoleplayTexts()
    texts.value = result.texts
  } catch (error) {
    console.error('Failed to load roleplay texts:', error)
    ElMessage.error('课文加载失败，请稍后再试')
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.roleplay-texts {
  max-width: 860px;
  margin: 0 auto;
  padding: 16px;
}

.page-header {
  margin-bottom: 16px;
}

.page-title {
  margin: 8px 0 4px;
  font-size: 24px;
}

.page-desc {
  margin: 0;
  color: #909399;
  font-size: 14px;
}

.text-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(240px, 1fr));
  gap: 14px;
}

.text-card {
  background: linear-gradient(135deg, #fff7ec, #ffffff);
  border: 2px solid #ffd9a0;
  border-radius: 16px;
  padding: 16px;
  cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s;
}

.text-card:hover {
  transform: translateY(-3px);
  box-shadow: 0 6px 16px rgba(245, 166, 35, 0.25);
}

.text-unit {
  display: inline-block;
  background: #f5a623;
  color: white;
  font-size: 12px;
  font-weight: 600;
  border-radius: 8px;
  padding: 2px 8px;
  margin-bottom: 8px;
}

.text-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}

.text-meta {
  display: flex;
  gap: 12px;
  font-size: 13px;
  color: #909399;
  margin-bottom: 8px;
}

.text-score {
  font-size: 13px;
  color: #e6a23c;
}

.text-score.fresh {
  color: #67c23a;
}

.setup-section {
  margin-bottom: 18px;
}

.setup-label {
  font-size: 14px;
  color: #606266;
  margin-bottom: 10px;
}

.role-options {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}

.role-option {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  padding: 10px 18px;
  border: 2px solid #e4e7ed;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.2s;
}

.role-option.active {
  border-color: #f5a623;
  background: #fff7ec;
}

.role-avatar {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: linear-gradient(135deg, #f5a623, #ff7e5f);
  color: white;
  font-size: 20px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
}

.role-name {
  font-size: 14px;
  font-weight: 600;
}

.diff-tip {
  display: block;
  font-size: 11px;
  opacity: 0.75;
}

@media (max-width: 640px) {
  .text-grid {
    grid-template-columns: 1fr;
  }
}
</style>
