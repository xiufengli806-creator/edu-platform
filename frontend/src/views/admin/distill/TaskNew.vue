<template>
  <div class="distill-task-new">
    <PageHeader title="新建蒸馏任务" description="从B站视频蒸馏结构化知识内容">
      <template #actions>
        <el-button @click="router.push('/admin/distill/tasks')">返回</el-button>
      </template>
    </PageHeader>

    <PanelCard>
      <el-form :model="form" :rules="rules" ref="formRef" label-width="120px" class="task-form">
        <!-- 任务名称 -->
        <el-form-item label="任务名称" prop="title">
          <el-input v-model="form.title" placeholder="例如：雪梨老师小学英语语法合集" maxlength="100" show-word-limit />
        </el-form-item>

        <!-- 视频来源 -->
        <el-form-item label="视频来源" prop="source_type">
          <el-radio-group v-model="form.source_type">
            <el-radio-button value="single">单个视频</el-radio-button>
            <el-radio-button value="batch">多个视频</el-radio-button>
            <el-radio-button value="collection">B站合集</el-radio-button>
          </el-radio-group>
        </el-form-item>

        <!-- 视频链接输入 -->
        <el-form-item label="视频链接" prop="source_urls">
          <div class="url-input-area">
            <el-input
              v-model="urlInput"
              type="textarea"
              :rows="form.source_type === 'batch' ? 5 : 2"
              :placeholder="getUrlPlaceholder()"
              @blur="parseUrls"
            />
            <div class="url-hint">
              <span v-if="form.source_type === 'single'">输入一个B站视频链接</span>
              <span v-else-if="form.source_type === 'batch'">每行一个B站视频链接</span>
              <span v-else>输入B站合集链接，自动解析所有分P视频</span>
            </div>
          </div>
        </el-form-item>

        <!-- 解析到的视频列表（合集模式） -->
        <el-form-item v-if="parsedVideos.length > 0" label="解析结果">
          <div class="parsed-videos">
            <div class="video-count-info">共解析到 {{ parsedVideos.length }} 个视频</div>
            <el-checkbox-group v-model="selectedVideos">
              <div v-for="(video, idx) in parsedVideos" :key="idx" class="video-item">
                <el-checkbox :value="video.url" :label="video.title">
                  <span class="video-index">P{{ idx + 1 }}</span>
                  {{ video.title }}
                  <span class="video-duration">({{ formatDuration(video.duration) }})</span>
                </el-checkbox>
              </div>
            </el-checkbox-group>
          </div>
        </el-form-item>

        <!-- 目标模块 -->
        <el-form-item label="目标模块" prop="target_module">
          <el-select v-model="form.target_module" placeholder="选择内容写入的目标模块">
            <el-option label="语法知识点 (grammar_topics.sections)" value="grammar" />
            <el-option label="知识讲解 (knowledge_explanations)" value="explanation" />
            <el-option label="阅读材料" value="reading" />
            <el-option label="词汇内容" value="vocab" />
          </el-select>
          <div class="module-hint">{{ getModuleHint(form.target_module) }}</div>
        </el-form-item>

        <!-- 知识点映射（可选） -->
        <el-form-item label="知识点映射">
          <el-select v-model="mappingMode" placeholder="选择映射方式">
            <el-option label="自动匹配（按标题关键词）" value="auto" />
            <el-option label="手动配置" value="manual" />
          </el-select>
          <div class="mapping-hint" v-if="mappingMode === 'auto'">
            系统将根据视频标题自动匹配对应的知识点编码
          </div>
        </el-form-item>

        <!-- AI 蒸馏提示词 -->
        <el-form-item label="蒸馏提示词">
          <el-radio-group v-model="promptMode">
            <el-radio value="default">使用默认模板</el-radio>
            <el-radio value="custom">自定义</el-radio>
          </el-radio-group>
          <el-input
            v-if="promptMode === 'custom'"
            v-model="form.distill_prompt"
            type="textarea"
            :rows="6"
            placeholder="输入自定义的 AI 蒸馏提示词，使用 {transcript} 作为转写文稿占位符"
            class="prompt-input"
          />
          <div class="prompt-hint" v-if="promptMode === 'default'">
            将根据目标模块自动选择合适的提示词模板
          </div>
        </el-form-item>

        <!-- 提交按钮 -->
        <el-form-item>
          <el-button type="primary" @click="handleSubmit" :loading="submitting" size="large">
            开始蒸馏
          </el-button>
          <el-button @click="router.push('/admin/distill/tasks')" size="large">取消</el-button>
        </el-form-item>
      </el-form>
    </PanelCard>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import type { FormInstance, FormRules } from 'element-plus'
import { distillApi } from '@/api/distill'
import PageHeader from '@/components/common/PageHeader.vue'
import PanelCard from '@/components/common/PanelCard.vue'

const router = useRouter()
const formRef = ref<FormInstance>()

const form = reactive({
  title: '',
  source_type: 'single',
  source_urls: [] as string[],
  target_module: 'grammar',
  target_mapping: {} as Record<string, any>,
  distill_prompt: '',
})

const rules: FormRules = {
  title: [{ required: true, message: '请输入任务名称', trigger: 'blur' }],
  source_type: [{ required: true, message: '请选择视频来源', trigger: 'change' }],
  target_module: [{ required: true, message: '请选择目标模块', trigger: 'change' }],
}

const urlInput = ref('')
const parsedVideos = ref<Array<{ url: string; title: string; duration: number }>>([])
const selectedVideos = ref<string[]>([])
const mappingMode = ref('auto')
const promptMode = ref('default')
const submitting = ref(false)

const getUrlPlaceholder = () => {
  switch (form.source_type) {
    case 'single':
      return 'https://www.bilibili.com/video/BVxxxxxxx'
    case 'batch':
      return '每行一个视频链接，例如：\nhttps://www.bilibili.com/video/BVxxx1\nhttps://www.bilibili.com/video/BVxxx2'
    case 'collection':
      return 'https://www.bilibili.com/video/BVxxxxxxx（合集链接）'
    default:
      return ''
  }
}

const getModuleHint = (module: string) => {
  const hints: Record<string, string> = {
    grammar: '提取语法规则、口诀、例句、常见错误，写入语法知识点讲解',
    explanation: '提取知识点总结、拓展内容、常见错误，写入知识讲解',
    reading: '提取阅读材料内容，生成阅读理解文章',
    vocab: '提取词汇列表、例句、释义，写入词汇内容',
  }
  return hints[module] || ''
}

const parseUrls = async () => {
  const input = urlInput.value.trim()
  if (!input) {
    form.source_urls = []
    parsedVideos.value = []
    return
  }

  if (form.source_type === 'collection') {
    // 合集模式：解析合集链接
    try {
      const res = await distillApi.parseVideo(input)
      const videoInfo = res.data
      if (videoInfo.pages && videoInfo.pages.length > 0) {
        parsedVideos.value = videoInfo.pages.map((p, idx) => ({
          url: `${input}?p=${idx + 1}`,
          title: p.title || `P${idx + 1}`,
          duration: p.duration,
        }))
        selectedVideos.value = parsedVideos.value.map(v => v.url)
        form.source_urls = selectedVideos.value
        if (!form.title) {
          form.title = videoInfo.title
        }
      } else {
        // 单视频
        parsedVideos.value = [{
          url: input,
          title: videoInfo.title || '未命名视频',
          duration: videoInfo.duration || 0,
        }]
        selectedVideos.value = [input]
        form.source_urls = [input]
        if (!form.title) {
          form.title = videoInfo.title
        }
      }
    } catch (error) {
      // 解析失败，直接使用URL
      parsedVideos.value = [{
        url: input,
        title: '未知视频',
        duration: 0,
      }]
      selectedVideos.value = [input]
      form.source_urls = [input]
    }
  } else if (form.source_type === 'batch') {
    // 多个视频：按行分割
    const urls = input.split('\n').map(s => s.trim()).filter(s => s)
    form.source_urls = urls
    parsedVideos.value = urls.map((url, idx) => ({
      url,
      title: `视频 ${idx + 1}`,
      duration: 0,
    }))
    selectedVideos.value = urls
  } else {
    // 单个视频
    form.source_urls = [input]
    parsedVideos.value = []
  }
}

const formatDuration = (seconds: number) => {
  if (!seconds) return ''
  const min = Math.floor(seconds / 60)
  const sec = seconds % 60
  return `${min}:${sec.toString().padStart(2, '0')}`
}

const handleSubmit = async () => {
  const valid = await formRef.value?.validate()
  if (!valid) return

  // 检查视频链接
  if (form.source_type === 'collection' && selectedVideos.value.length === 0) {
    ElMessage.warning('请至少选择一个视频')
    return
  }
  if (form.source_type !== 'collection' && form.source_urls.length === 0) {
    ElMessage.warning('请输入视频链接')
    return
  }

  submitting.value = true
  try {
    const data = {
      title: form.title,
      source_type: form.source_type,
      source_urls: form.source_type === 'collection' ? selectedVideos.value : form.source_urls,
      target_module: form.target_module,
      target_mapping: mappingMode.value === 'manual' ? form.target_mapping : undefined,
      distill_prompt: promptMode.value === 'custom' ? form.distill_prompt : undefined,
    }
    await distillApi.createTask(data)
    ElMessage.success('任务已创建，开始蒸馏')
    router.push('/admin/distill/tasks')
  } catch (error: any) {
    ElMessage.error(error.response?.data?.detail || '创建任务失败')
  } finally {
    submitting.value = false
  }
}
</script>

<style scoped>
.task-form {
  max-width: 700px;
  margin: 0 auto;
}

.url-input-area {
  width: 100%;
}

.url-hint {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}

.parsed-videos {
  width: 100%;
  padding: 16px;
  background: #f5f7fa;
  border-radius: 8px;
}

.video-count-info {
  font-weight: 500;
  margin-bottom: 12px;
  color: #303133;
}

.video-item {
  padding: 4px 0;
}

.video-index {
  display: inline-block;
  min-width: 30px;
  color: #909399;
  font-size: 12px;
}

.video-duration {
  color: #909399;
  font-size: 12px;
}

.module-hint {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}

.mapping-hint {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}

.prompt-input {
  margin-top: 12px;
}

.prompt-hint {
  margin-top: 8px;
  font-size: 12px;
  color: #909399;
}
</style>
