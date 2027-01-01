<template>
  <div class="story-list">
    <LearnHubHeader title="我的故事" description="用学过的生字读故事、练阅读">
      <template #icon>
        <el-icon><Reading /></el-icon>
      </template>
    </LearnHubHeader>

    <div class="header-actions">
      <el-button type="primary" @click="$router.push('/student/story-generator')">
        <el-icon><Plus /></el-icon>
        生成新故事
      </el-button>
    </div>

    <!-- 故事列表 -->
    <div class="stories-grid" v-if="stories.length > 0">
      <div class="story-card" v-for="story in stories" :key="story.id">
        <div class="story-card-header">
          <h3>{{ story.title }}</h3>
          <el-tag :type="readStatus(story).type" size="small">
            {{ readStatus(story).text }}
          </el-tag>
        </div>

        <div class="story-card-meta">
          <span class="meta-item">
            <el-icon><Calendar /></el-icon>
            {{ formatDate(story.created_at) }}
          </span>
          <span class="meta-item">
            <el-icon><View /></el-icon>
            {{ story.read_count }}次阅读
          </span>
        </div>

        <div class="story-card-chars">
          <el-tag
            v-for="char in story.characters_used?.slice(0, 5)"
            :key="char"
            size="small"
            type="primary"
          >
            {{ char }}
          </el-tag>
          <span v-if="story.characters_used?.length > 5" class="more-chars">
            +{{ story.characters_used.length - 5 }}
          </span>
        </div>

        <div class="story-card-preview">
          {{ previewText(story.content) }}
        </div>

        <!-- 阅读进度 -->
        <div v-if="(story.reading_progress ?? 0) > 0" class="story-card-progress">
          <el-progress
            :percentage="story.reading_progress ?? 0"
            :stroke-width="4"
            :show-text="false"
            :color="story.completed_at ? 'var(--color-success)' : 'var(--color-primary)'"
          />
          <span class="progress-text">
            {{ story.completed_at ? '已读完' : `第 ${(story.current_page ?? 0) + 1}/${story.total_pages || '?'} 页` }}
          </span>
        </div>

        <div class="story-card-actions">
          <el-button type="primary" size="small" @click="openReader(story)">
            {{ continueLabel(story) }}
          </el-button>
          <el-button type="danger" size="small" @click="deleteStoryAction(story.id)">
            删除
          </el-button>
        </div>
      </div>
    </div>

    <!-- 空状态 -->
    <div class="empty-state" v-else>
      <el-empty description="还没有生成故事">
        <el-button type="primary" @click="$router.push('/student/story-generator')">
          去生成故事
        </el-button>
      </el-empty>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { Plus, Calendar, View, Reading } from '@element-plus/icons-vue'
import { getStudentStories, deleteStory } from '@/api/characters'
import type { CharacterStory } from '@/api/characters'
import { ElMessage, ElMessageBox } from 'element-plus'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'

const router = useRouter()
const stories = ref<CharacterStory[]>([])

function formatDate(dateStr: string) {
  const date = new Date(dateStr)
  return date.toLocaleDateString('zh-CN')
}

/** 阅读状态标签：未读 / 阅读中 / 已读完 */
function readStatus(story: CharacterStory): { type: 'success' | 'warning' | 'info'; text: string } {
  if (story.completed_at) return { type: 'success', text: '已读完' }
  if ((story.reading_progress ?? 0) > 0) return { type: 'warning', text: '阅读中' }
  return { type: 'info', text: '未读' }
}

function continueLabel(story: CharacterStory): string {
  if (story.completed_at) return '重读'
  if ((story.reading_progress ?? 0) > 0) return '继续阅读'
  return '开始阅读'
}

function openReader(story: CharacterStory) {
  router.push(`/student/story/${story.id}`)
}

/** 列表摘要：去掉生字的【】标注（标注仅供阅读器高亮使用） */
function previewText(content: string): string {
  const plain = (content || '').replace(/【([^】]+)】/g, '$1').replace(/\s+/g, ' ').trim()
  return plain.length > 100 ? `${plain.slice(0, 100)}...` : plain
}

async function loadStories() {
  try {
    stories.value = await getStudentStories()
  } catch (error) {
    console.error('Failed to load stories:', error)
  }
}

async function deleteStoryAction(storyId: string) {
  try {
    await ElMessageBox.confirm('确定要删除这个故事吗？', '确认删除', {
      type: 'warning'
    })

    await deleteStory(storyId)
    ElMessage.success('故事已删除')
    loadStories()
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

onMounted(() => {
  loadStories()
})
</script>

<style scoped>
.story-list {
  max-width: 1200px;
  margin: 0 auto;
  padding: var(--spacing-5, 20px);
}

.header-actions {
  display: flex;
  justify-content: flex-end;
  margin: var(--spacing-4, 16px) 0 var(--spacing-5, 20px);
}

.stories-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 20px;
}

.story-card {
  background: var(--bg-primary);
  border: 1px solid var(--border-light);
  border-radius: var(--radius-lg, 12px);
  padding: 20px;
  box-shadow: var(--shadow-sm);
  transition: border-color var(--transition-fast, 0.2s), transform var(--transition-fast, 0.2s);
}

.story-card:hover {
  transform: translateY(-2px);
  border-color: var(--border-base);
}

.story-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.story-card-header h3 {
  margin: 0;
  font-size: 16px;
  color: var(--text-primary);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  flex: 1;
}

.story-card-meta {
  display: flex;
  gap: 16px;
  margin-bottom: 12px;
  font-size: 13px;
  color: var(--text-secondary);
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 4px;
}

.story-card-chars {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-bottom: 12px;
}

.more-chars {
  font-size: 12px;
  color: var(--text-tertiary);
  padding: 4px 8px;
}

.story-card-preview {
  font-size: 14px;
  color: var(--text-secondary);
  line-height: 1.6;
  margin-bottom: 16px;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
}

.story-card-actions {
  display: flex;
  gap: 8px;
}

.story-card-progress {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.story-card-progress :deep(.el-progress) {
  flex: 1;
}

.progress-text {
  font-size: 12px;
  color: var(--text-tertiary);
  white-space: nowrap;
}

.empty-state {
  padding: 60px 0;
  text-align: center;
}

@media (max-width: 768px) {
  .stories-grid {
    grid-template-columns: 1fr;
  }

  .header-actions {
    justify-content: stretch;
  }

  .header-actions .el-button {
    width: 100%;
  }
}
</style>
