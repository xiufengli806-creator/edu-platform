<template>
  <div class="digital-teacher" :class="mood">
    <!-- 话术气泡 -->
    <transition name="bubble">
      <div v-if="bubble" class="speech-bubble">{{ bubble }}</div>
    </transition>

    <!-- 小狐狸老师立绘 + 情绪装饰层。
         立绘为固定笑脸：AI 出图无法保证多张表情立绘的头身比例一致（实测头顶/领口
         可漂移 60px，切换会明显抖动），故表情不走换图，改由身体动作 + 装饰 + 气泡话术表达 -->
    <div class="teacher-figure" :class="{ bouncing: mood === 'speaking' }">
      <img :src="foxTeacher" class="teacher-img" alt="英语小老师" draggable="false" />

      <!-- 思考气泡点 -->
      <svg v-if="mood === 'thinking'" class="teacher-decor" viewBox="0 0 200 200">
        <g fill="#b0b8c4">
          <circle cx="170" cy="46" r="5">
            <animate attributeName="opacity" values="0.3;1;0.3" dur="1.4s" repeatCount="indefinite" />
          </circle>
          <circle cx="184" cy="30" r="7">
            <animate attributeName="opacity" values="0.3;1;0.3" dur="1.4s" begin="0.3s" repeatCount="indefinite" />
          </circle>
        </g>
      </svg>

      <!-- 夸奖星星：脸部表情固定后，答对的正反馈主要靠这层装饰 -->
      <svg v-if="mood === 'happy' || mood === 'encourage'" class="teacher-decor" viewBox="0 0 200 200">
        <g fill="#ffd23e">
          <path d="M 174 34 l 3 7 7 1 -5 5 1 7 -6 -3 -6 3 1 -7 -5 -5 7 -1 z">
            <animate attributeName="opacity" values="0;1;0" dur="1.2s" repeatCount="indefinite" />
          </path>
          <path d="M 20 28 l 2.4 5.6 5.6 0.8 -4 4 0.8 5.6 -4.8 -2.4 -4.8 2.4 0.8 -5.6 -4 -4 5.6 -0.8 z">
            <animate attributeName="opacity" values="0;1;0" dur="1.2s" begin="0.5s" repeatCount="indefinite" />
          </path>
        </g>
      </svg>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount } from 'vue'
import { fetchTTS } from '@/api/speech'
import type { VoiceType } from '@/api/speech'
import foxTeacher from '@/assets/digital-human/fox-teacher-bust.png'

export type TeacherMood = 'idle' | 'speaking' | 'happy' | 'encourage' | 'thinking'

const props = withDefaults(defineProps<{
  mood?: TeacherMood
  bubble?: string
  speechEnabled?: boolean
}>(), {
  mood: 'idle',
  bubble: '',
  speechEnabled: false,
})

const emit = defineEmits<{
  (e: 'update:mood', mood: TeacherMood): void
  (e: 'speak-end'): void
}>()

let audio: HTMLAudioElement | null = null

/**
 * 数字人开口：语音可用时播放 TTS，否则空转片刻让文字气泡可读
 * 说话期间由 speaking 态的上下跳动动画表示正在讲话（立绘无口型）
 * 返回 Promise，播放（或降级演示）结束后 resolve
 */
async function speak(text: string, voiceType: VoiceType = 'zh_child'): Promise<void> {
  emit('update:mood', 'speaking')
  try {
    if (props.speechEnabled) {
      const url = await fetchTTS(text, voiceType)
      await new Promise<void>((resolve) => {
        audio = new Audio(url)
        audio.onended = () => { URL.revokeObjectURL(url); resolve() }
        audio.onerror = () => { URL.revokeObjectURL(url); resolve() }
        audio.play().catch(() => resolve())
      })
    } else {
      // 未配置语音：停留片刻，让文字气泡可读
      await new Promise(resolve => setTimeout(resolve, Math.min(600 + text.length * 120, 3000)))
    }
  } finally {
    emit('update:mood', 'idle')
    emit('speak-end')
  }
}

function stop() {
  if (audio) { audio.pause(); audio = null }
}

onBeforeUnmount(stop)

defineExpose({ speak, stop })
</script>

<style scoped>
.digital-teacher {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.teacher-figure {
  position: relative;
  width: 120px;
  height: 120px;
  transition: transform 0.3s;
}

.teacher-img {
  width: 100%;
  height: 100%;
  object-fit: contain;
  user-select: none;
  -webkit-user-drag: none;
}

/* 情绪装饰层：覆盖在立绘之上，坐标系与立绘等宽高 */
.teacher-decor {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}

.teacher-figure.bouncing {
  animation: bounce 0.6s ease-in-out infinite;
}

@keyframes bounce {
  0%, 100% { transform: translateY(0); }
  50% { transform: translateY(-4px); }
}

.digital-teacher.happy .teacher-figure,
.digital-teacher.encourage .teacher-figure {
  animation: wiggle 0.5s ease-in-out 2;
}

@keyframes wiggle {
  0%, 100% { transform: rotate(0); }
  25% { transform: rotate(-4deg); }
  75% { transform: rotate(4deg); }
}

/* 话术气泡 */
.speech-bubble {
  position: relative;
  max-width: 300px;
  background: white;
  border: 2px solid #f5a623;
  border-radius: 14px;
  padding: 10px 14px;
  font-size: 14px;
  line-height: 1.5;
  color: #5b3a1e;
  margin-bottom: 10px;
  box-shadow: 0 2px 8px rgba(245, 166, 35, 0.2);
}

.speech-bubble::after {
  content: '';
  position: absolute;
  bottom: -8px;
  left: 50%;
  transform: translateX(-50%);
  border-left: 8px solid transparent;
  border-right: 8px solid transparent;
  border-top: 8px solid #f5a623;
}

.bubble-enter-active, .bubble-leave-active {
  transition: all 0.25s ease;
}

.bubble-enter-from, .bubble-leave-to {
  opacity: 0;
  transform: translateY(6px);
}
</style>
