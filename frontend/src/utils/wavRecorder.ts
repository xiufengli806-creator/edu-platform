/**
 * 浏览器录音工具：麦克风采集 -> 重采样 16kHz 单声道 -> WAV 编码
 * 统一输出 WAV 规避各浏览器 MediaRecorder 格式差异（阿里云 ASR 要求 16k WAV/PCM）
 */

/** 录音不可用的原因，用于给出准确提示而非笼统报错 */
export type RecorderBlockReason = 'insecure_context' | 'unsupported' | null

/**
 * 录音能力预检（在请求权限之前调用）
 *
 * 浏览器只在安全上下文（HTTPS / localhost）下暴露 navigator.mediaDevices，
 * 因此 HTTP 部署的网页端必然拿不到麦克风；Capacitor 原生 App 内为
 * capacitor:// 协议，属安全上下文，不受此限制。
 */
export function checkRecorderSupport(): RecorderBlockReason {
  if (typeof navigator === 'undefined') return 'unsupported'
  if (!navigator.mediaDevices?.getUserMedia) {
    // 非安全上下文是最常见原因（http 页面），单独区分便于文案提示
    return window.isSecureContext === false ? 'insecure_context' : 'unsupported'
  }
  return null
}

export class WavRecorder {
  private ctx: AudioContext | null = null
  private stream: MediaStream | null = null
  private processor: ScriptProcessorNode | null = null
  private source: MediaStreamAudioSourceNode | null = null
  private chunks: Float32Array[] = []
  private sampleRate = 44100

  /** 请求麦克风并开始录音；无权限/无设备时抛错，由调用方降级 */
  async start(): Promise<void> {
    const blocked = checkRecorderSupport()
    if (blocked) {
      throw new Error(
        blocked === 'insecure_context'
          ? '当前为 HTTP 访问，浏览器禁止使用麦克风（需 HTTPS 或使用 App）'
          : '当前环境不支持录音'
      )
    }
    try {
      this.stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch (err: any) {
      // 区分权限拒绝 vs 其他错误
      if (err?.name === 'NotAllowedError' || err?.name === 'PermissionDeniedError') {
        throw new Error('麦克风权限被拒绝，请在系统设置中允许麦克风权限后重试')
      }
      if (err?.name === 'NotFoundError' || err?.name === 'DevicesNotFoundError') {
        throw new Error('未检测到麦克风设备')
      }
      throw new Error('无法启动录音：' + (err?.message || '未知错误'))
    }
    this.ctx = new AudioContext()
    this.sampleRate = this.ctx.sampleRate
    this.source = this.ctx.createMediaStreamSource(this.stream)
    this.processor = this.ctx.createScriptProcessor(4096, 1, 1)
    this.chunks = []
    this.processor.onaudioprocess = (e) => {
      this.chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)))
    }
    this.source.connect(this.processor)
    this.processor.connect(this.ctx.destination)
  }

  /** 停止录音，返回 16k 单声道 WAV Blob */
  async stop(): Promise<Blob> {
    const pcm = this.mergeChunks()
    this.cleanup()
    const resampled = resampleTo16k(pcm, this.sampleRate)
    return encodeWav(resampled, 16000)
  }

  cancel(): void {
    this.cleanup()
  }

  private mergeChunks(): Float32Array {
    const total = this.chunks.reduce((sum, c) => sum + c.length, 0)
    const merged = new Float32Array(total)
    let offset = 0
    for (const c of this.chunks) {
      merged.set(c, offset)
      offset += c.length
    }
    this.chunks = []
    return merged
  }

  private cleanup(): void {
    this.processor?.disconnect()
    this.source?.disconnect()
    this.stream?.getTracks().forEach(t => t.stop())
    this.ctx?.close().catch(() => undefined)
    this.processor = null
    this.source = null
    this.stream = null
    this.ctx = null
  }
}

/** 线性插值重采样到 16kHz */
function resampleTo16k(input: Float32Array, fromRate: number): Float32Array {
  if (fromRate === 16000) return input
  const ratio = fromRate / 16000
  const outLength = Math.floor(input.length / ratio)
  const output = new Float32Array(outLength)
  for (let i = 0; i < outLength; i++) {
    const pos = i * ratio
    const left = Math.floor(pos)
    const right = Math.min(left + 1, input.length - 1)
    const frac = pos - left
    output[i] = input[left] * (1 - frac) + input[right] * frac
  }
  return output
}

/** Float32 PCM -> 16bit WAV */
function encodeWav(samples: Float32Array, sampleRate: number): Blob {
  const buffer = new ArrayBuffer(44 + samples.length * 2)
  const view = new DataView(buffer)

  const writeString = (offset: number, str: string) => {
    for (let i = 0; i < str.length; i++) view.setUint8(offset + i, str.charCodeAt(i))
  }

  writeString(0, 'RIFF')
  view.setUint32(4, 36 + samples.length * 2, true)
  writeString(8, 'WAVE')
  writeString(12, 'fmt ')
  view.setUint32(16, 16, true)
  view.setUint16(20, 1, true) // PCM
  view.setUint16(22, 1, true) // 单声道
  view.setUint32(24, sampleRate, true)
  view.setUint32(28, sampleRate * 2, true)
  view.setUint16(32, 2, true)
  view.setUint16(34, 16, true)
  writeString(36, 'data')
  view.setUint32(40, samples.length * 2, true)

  let offset = 44
  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]))
    view.setInt16(offset, s < 0 ? s * 0x8000 : s * 0x7fff, true)
    offset += 2
  }

  return new Blob([buffer], { type: 'audio/wav' })
}
