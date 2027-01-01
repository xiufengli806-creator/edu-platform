<template>
  <section>
    <button type="button" :disabled="busy" @click="download">
      {{ revision ? '下载修改稿附件' : '下载初稿附件' }}
    </button>
    <label v-if="editable && !uploaded">
      {{ revision ? '上传修改稿附件' : '上传初稿附件' }}
      <input type="file" accept=".pdf,.png,.jpg,.jpeg" :disabled="busy" @change="upload" />
    </label>
    <p v-if="message" role="status">{{ message }}</p>
  </section>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { getSubmissionArtifact, uploadSubmissionArtifact } from '@/api/submissions'

const props = defineProps<{ submissionId: string; revision?: boolean; editable?: boolean }>()
const busy = ref(false)
const uploaded = ref(false)
const message = ref('')

async function upload(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  busy.value = true
  message.value = ''
  try {
    await uploadSubmissionArtifact(props.submissionId, file, props.revision)
    uploaded.value = true
    message.value = '作品附件已上传。'
  } catch {
    message.value = '上传失败。请使用 10 MB 以内的 PDF、PNG 或 JPEG。每稿可上传一个附件。'
  } finally {
    busy.value = false
    input.value = ''
  }
}

async function download() {
  busy.value = true
  message.value = ''
  try {
    const blob = await getSubmissionArtifact(props.submissionId, props.revision)
    const extension = blob.type === 'application/pdf' ? 'pdf' : blob.type === 'image/png' ? 'png' : 'jpg'
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `${props.revision ? '修改稿' : '初稿'}.${extension}`
    link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  } catch {
    message.value = '暂时无法下载附件，请确认这一稿已上传文件。'
  } finally {
    busy.value = false
  }
}
</script>
