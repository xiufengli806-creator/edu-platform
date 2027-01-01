import request from '@/utils/request'

// ============ 语音服务（后端代理：DashScope ASR/TTS + Qwen 翻译，NLS/MT 降级） ============

export type VoiceType = 'zh_child' | 'en_word'

export interface VoiceOption {
  id: string
  name: string
  desc: string
}

// 语音可用性（合成/识别/翻译独立降级）
export async function getSpeechStatus() {
  const response = await request.get('/api/v1/speech/status')
  return response.data as {
    configured: boolean
    tts: boolean
    asr: boolean
    translate?: boolean
    reasons?: string[]
    en_voices: VoiceOption[]
    zh_voices: VoiceOption[]
  }
}

// 文本转语音，返回可直接播放的音频 Blob URL。rate: 1.0=标准速, 0.75=3/4速（慢速跟读）
export async function fetchTTS(text: string, voiceType: VoiceType, voice = '', rate = 1.0): Promise<string> {
  const response = await request.post(
    '/api/v1/speech/tts',
    { text, voice_type: voiceType, voice, rate },
    { responseType: 'blob', timeout: 30000 }
  )
  return URL.createObjectURL(response.data as Blob)
}

// 语音识别：上传 16k 单声道 WAV，按语言选择对应 ASR 模型（zh-cn=中文 / en-us=英文）
export async function fetchASR(wav: Blob, language: 'zh-cn' | 'en-us' = 'zh-cn'): Promise<{ success: boolean; text: string }> {
  const form = new FormData()
  form.append('audio', wav, 'speech.wav')
  form.append('language', language)
  const response = await request.post('/api/v1/speech/asr', form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    timeout: 30000,
  })
  return response.data as { success: boolean; text: string }
}
