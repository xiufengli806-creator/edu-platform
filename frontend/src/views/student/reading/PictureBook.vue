<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { ArrowLeft, ArrowRight, Headset, VideoPause } from '@element-plus/icons-vue'

const pages = [
  ['Twilight and Spike are at the train station.', 'Twilight has a red backpack.'],
  ['Spike buys two tickets for the train.', 'They sit on a bench to wait.'],
  ['“Time to go,” says Spike.', 'Twilight looks around. “Where’s my backpack?”'],
  ['They look for the backpack on the platform.', '“Is it by the flowers?” asks Spike.'],
  ['Twilight goes back to the bench.', '“Here it is!” Her backpack is under the bench.'],
  ['On the train, Twilight finds her seat.', 'This time, her backpack stays on her lap.'],
]
const assets = `${import.meta.env.BASE_URL}picture-books/twilight`
const page = ref(0)
const audio = ref<HTMLAudioElement>()
const active = ref<number | null>(null)
const wholePage = ref(false)
const error = ref('')
const lines = computed(() => pages[page.value])
let playback = 0

function stop() {
  playback++
  audio.value?.pause()
  active.value = null
  wholePage.value = false
}

async function play(line: number, readPage = false) {
  const player = audio.value
  if (!player) return
  stop()
  const request = playback
  error.value = ''
  active.value = line
  wholePage.value = readPage
  player.src = `${assets}/${page.value + 1}-${line + 1}.mp3`
  try {
    await player.play()
  } catch {
    if (request !== playback) return
    stop()
    error.value = '音频没有播出来，请再点一次。'
  }
}

function onEnded() {
  if (wholePage.value && active.value === 0) {
    void play(1, true)
  } else {
    stop()
  }
}

function changePage(next: number) {
  if (next === page.value || next < 0 || next >= pages.length) return
  stop()
  error.value = ''
  page.value = next
}

onBeforeUnmount(stop)
</script>

<template>
  <section class="picture-reader" aria-label="绘本点读">
    <header class="reader-header">
      <router-link :to="{ name: 'ReadingHome' }" class="back">
        <ArrowLeft aria-hidden="true" /> 阅读闯关
      </router-link>
      <div class="reader-title">
        <h1>紫悦丢失的书包</h1>
        <p>点图片里的英文句子听发音</p>
      </div>
      <button type="button" class="listen" @click="active === null ? play(0, true) : stop()">
        <Headset v-if="active === null" aria-hidden="true" />
        <VideoPause v-else aria-hidden="true" />
        {{ active === null ? '听本页' : '停止' }}
      </button>
    </header>

    <div class="book-page">
      <img :src="`${assets}/${page + 1}.webp`" alt="" width="1200" height="780" />
      <button
        v-for="(line, index) in lines"
        :key="line"
        type="button"
        class="sentence"
        :class="{ playing: active === index }"
        :style="{ top: `${6.4 + index * 9.74}%` }"
        lang="en"
        :aria-label="line"
        @click="play(index)"
      />
    </div>

    <nav class="page-nav" aria-label="绘本翻页">
      <button type="button" :disabled="page === 0" @click="changePage(page - 1)">
        <ArrowLeft aria-hidden="true" /> 上一页
      </button>
      <span aria-live="polite">{{ page + 1 }} / {{ pages.length }}</span>
      <button type="button" :disabled="page === pages.length - 1" @click="changePage(page + 1)">
        下一页 <ArrowRight aria-hidden="true" />
      </button>
    </nav>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <audio ref="audio" @ended="onEnded" />
  </section>
</template>

<style scoped>
.picture-reader {
  min-height: 100dvh;
  padding: clamp(12px, 3vw, 32px);
  background: #f2ece2;
  color: #342b43;
}
.reader-header, .page-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-inline: auto;
  max-width: 1040px;
}
.reader-title { text-align: center; }
h1 { margin: 0; font-size: clamp(18px, 3vw, 29px); }
.reader-title p { margin: 5px 0 0; color: #655770; font-size: 13px; }
.back, .listen, .page-nav button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  min-height: 44px;
  padding: 8px 12px;
  border: 1px solid #c9bece;
  border-radius: 12px;
  background: #fcf7ed;
  color: inherit;
  text-decoration: none;
  font: inherit;
  font-size: 14px;
  white-space: nowrap;
  cursor: pointer;
}
.listen { background: #534366; color: #fffaf0; border-color: #534366; }
svg { width: 17px; height: 17px; }
.book-page {
  position: relative;
  width: min(100%, 1040px, max(560px, calc((100dvh - 160px) * 1.5385)));
  margin: 14px auto;
  overflow: hidden;
  border-radius: 14px;
  background: #fff5e0;
  box-shadow: 0 5px 18px #3e2b4222;
}
.book-page img { display: block; width: 100%; height: auto; }
.sentence {
  position: absolute;
  left: 4.5%;
  width: 91%;
  height: 8.8%;
  padding: 0;
  border: 0;
  border-radius: 7px;
  background: transparent;
  cursor: pointer;
}
.sentence.playing {
  background: #ffcd452f;
  box-shadow: inset 0 0 0 2px #90682f;
}
.sentence:focus-visible { outline: 3px solid #63418c; }
.page-nav { max-width: 440px; font-variant-numeric: tabular-nums; }
.page-nav button:disabled { opacity: .48; cursor: default; }
.error { text-align: center; color: #9b2533; }
@media (max-width: 480px) {
  .reader-header { flex-wrap: wrap; }
  .reader-title { order: -1; flex-basis: 100%; }
  .book-page { border-radius: 8px; }
}
</style>
