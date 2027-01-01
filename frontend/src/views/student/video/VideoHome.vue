<template>
  <div class="video-home" v-loading="loading">
    <LearnHubHeader title="视频跟读" description="选一集动画，按句播放，跟着读，把英语说出来">
      <template #icon>
        <el-icon><VideoCamera /></el-icon>
      </template>
    </LearnHubHeader>

    <div class="course-grid" v-if="courses.length">
      <div
        v-for="c in courses"
        :key="c.id"
        class="course-card"
        @click="openCourse(c)"
      >
        <div class="cover">
          <img v-if="c.cover_url" :src="absUrl(c.cover_url)" :alt="c.title" loading="lazy" />
          <div v-else class="cover-ph">{{ c.title.slice(0, 2) }}</div>
          <span class="badge" :class="c.status">{{ c.status === 'completed' ? '已完结' : '更新中' }}</span>
        </div>
        <div class="info">
          <div class="title">{{ c.title }}</div>
          <div class="meta">
            <span>{{ c.season_count && c.season_count > 1 ? `${c.season_count} 季 · ` : '' }}{{ c.episode_count }} 集</span>
            <span v-if="c.done_count" class="done">已学完 {{ c.done_count }}</span>
            <span v-else-if="c.learning_count" class="learning">学习中 {{ c.learning_count }}</span>
          </div>
          <el-progress
            v-if="c.episode_count"
            class="bar"
            :percentage="Math.round((c.done_count / c.episode_count) * 100)"
            :stroke-width="6"
            :show-text="false"
            color="#67c23a"
          />
        </div>
      </div>
    </div>

    <el-empty v-else-if="!loading" description="还没有视频内容，请先用入库脚本添加剧集" />
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { VideoCamera } from '@element-plus/icons-vue'
import LearnHubHeader from '@/components/common/LearnHubHeader.vue'
import { getVideoCourses, absUrl, type VideoCourseItem } from '@/api/video'

const router = useRouter()
const loading = ref(false)
const courses = ref<VideoCourseItem[]>([])

async function load() {
  loading.value = true
  try {
    const res = await getVideoCourses()
    courses.value = res.courses
  } finally {
    loading.value = false
  }
}

function openCourse(c: VideoCourseItem) {
  router.push(`/student/videos/course/${c.id}`)
}

onMounted(load)
</script>

<style scoped>
.video-home { max-width: 900px; margin: 0 auto; padding: 8px 16px 60px; }
.course-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 16px;
  margin-top: 8px;
}
@media (min-width: 720px) { .course-grid { grid-template-columns: repeat(3, 1fr); } }
.course-card {
  background: var(--bg-primary, #fff);
  border: 1px solid var(--border-light, #eee);
  border-radius: 14px;
  overflow: hidden;
  cursor: pointer;
  transition: transform .15s, box-shadow .15s;
}
.course-card:hover { transform: translateY(-2px); box-shadow: 0 6px 18px rgba(0,0,0,.08); }
.cover { position: relative; aspect-ratio: 16/10; background: #f0f2f5; }
.cover img { width: 100%; height: 100%; object-fit: cover; display: block; }
.cover-ph { width: 100%; height: 100%; display: flex; align-items: center; justify-content: center; font-size: 34px; font-weight: 800; color: #c0c4cc; }
.badge { position: absolute; top: 8px; right: 8px; font-size: 11px; padding: 2px 8px; border-radius: 10px; color: #fff; }
.badge.updating { background: #e6a23c; }
.badge.completed { background: #67c23a; }
.info { padding: 10px 12px 12px; }
.title { font-size: 15px; font-weight: 600; color: var(--text-primary, #303133); line-height: 1.3; }
.meta { display: flex; gap: 10px; font-size: 12px; color: var(--text-tertiary, #909399); margin: 6px 0 8px; }
.meta .done { color: #67c23a; }
.meta .learning { color: #e6a23c; }
.bar { margin-top: 2px; }
</style>
