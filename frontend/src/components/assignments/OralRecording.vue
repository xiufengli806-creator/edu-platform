<template>
  <section>
    <p>{{ revision ? '再次练习录音' : '初次表现录音' }}</p>
    <button type="button" :disabled="busy" @click="load">读取录音</button>
    <template v-if="editable && !recordingUrl">
      <button v-if="!recording" type="button" :disabled="busy" @click="start">开始录音</button>
      <button v-else type="button" :disabled="busy" @click="finish">结束并上传</button>
      <label>
        上传 WAV
        <input type="file" accept=".wav,audio/wav" :disabled="busy || recording" @change="chooseFile" />
      </label>
    </template>
    <audio v-if="recordingUrl" :src="recordingUrl" controls preload="metadata" />
    <p v-if="message" role="status">{{ message }}</p>
  </section>
</template>

<script setup lang="ts">
import { onUnmounted, ref } from 'vue'
import { getOralRecording, uploadOralRecording } from '@/api/submissions'
import { WavRecorder } from '@/utils/wavRecorder'

const props = defineProps<{ submissionId: string; revision?: boolean; editable?: boolean }>()
const recorder = new WavRecorder()
const recordingUrl = ref('')
const recording = ref(false)
const busy = ref(false)
const message = ref('')
let timeout: ReturnType<typeof setTimeout> | undefined
let disposed = false

function display(blob: Blob) {
  if (disposed) return
  if (recordingUrl.value) URL.revokeObjectURL(recordingUrl.value)
  recordingUrl.value = URL.createObjectURL(blob)
}

async function load() {
  busy.value = true
  message.value = ''
  try {
    display(await getOralRecording(props.submissionId, props.revision))
  } catch {
    message.value = '暂时无法读取录音。请确认这一稿已上传录音。'
  } finally {
    busy.value = false
  }
}

async function upload(blob: Blob) {
  await uploadOralRecording(props.submissionId, blob, props.revision)
  display(blob)
  message.value = '录音已上传。'
}

async function start() {
  busy.value = true
  message.value = ''
  try {
    await recorder.start()
    if (disposed) {
      recorder.cancel()
      return
    }
    recording.value = true
    timeout = setTimeout(() => void finish(), 175_000)
  } catch {
    message.value = '无法使用麦克风，可以上传 WAV 文件。'
  } finally {
    busy.value = false
  }
}

async function finish() {
  if (!recording.value) return
  clearTimeout(timeout)
  busy.value = true
  recording.value = false
  try {
    await upload(await recorder.stop())
  } catch {
    message.value = '录音未上传。若此前已上传，请点击读取录音。'
  } finally {
    busy.value = false
  }
}

async function chooseFile(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  busy.value = true
  message.value = ''
  try {
    await upload(file)
  } catch {
    message.value = '上传失败。请使用不超过 3 分钟、8 MB 的 WAV 文件。'
  } finally {
    input.value = ''
    busy.value = false
  }
}

onUnmounted(() => {
  disposed = true
  clearTimeout(timeout)
  recorder.cancel()
  if (recordingUrl.value) URL.revokeObjectURL(recordingUrl.value)
})
</script>
