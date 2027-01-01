<template>
  <main class="atlas-page">
    <header class="atlas-header">
      <div>
        <span class="eyebrow">LEARNING ATLAS / 知识地图样板</span>
        <h1>看见知识，如何生长。</h1>
        <p>从一个知识点，读懂一条学习主线。</p>
      </div>
      <router-link to="/student/knowledge-atlas" class="back-link"
        >打开小学真实目录 ↗</router-link
      >
    </header>
    <section class="atlas-toolbar" aria-label="图谱筛选">
      <div class="subject-switch">
        <button
          v-for="s in subjects"
          :key="s.key"
          :aria-pressed="subject === s.key"
          @click="changeSubject(s.key)"
        >
          {{ s.name }}<span>{{ s.en }}</span>
        </button>
      </div>
      <label
        >查看范围<select v-model="stage" @change="syncSelection">
          <option value="all">小初高全景</option>
          <option value="primary">小学</option>
          <option value="junior">初中</option>
          <option value="senior">高中</option>
        </select></label
      >
      <label
        >定位年段<select v-model="bandFilter" @change="syncSelection">
          <option :value="-1">全部年段</option>
          <option v-for="b in stageBands" :key="b" :value="b">
            {{ bands[b] }}
          </option>
        </select></label
      >
    </section>
    <div class="atlas-body">
      <section class="map-panel" aria-label="知识主线地图">
        <div class="map-heading">
          <div>
            <span class="eyebrow">{{ current.name }} · 主线探索</span>
            <h2>{{ current.focus }}</h2>
          </div>
          <span class="sample-badge">内容与关系均为样板</span>
        </div>
        <p class="map-help">
          横向看成长阶段，纵向看主线与支撑。点击节点查看目标；点击年段展开该阶段。
        </p>
        <div class="map-scroll">
          <div
            class="map-grid"
            :style="{
              gridTemplateColumns: `128px repeat(${visibleBands.length}, minmax(158px, 1fr))`,
            }"
          >
            <div class="axis-label">学习主线 / 年段 →</div>
            <button
              v-for="b in visibleBands"
              :key="`band-${b}`"
              class="band-heading"
              @click="focusBand(b)"
            >
              <small>{{ b < 3 ? "小学" : b < 5 ? "初中" : "高中" }}</small
              >{{ bands[b] }}<span>展开 ↓</span>
            </button>
            <template v-for="(lane, laneIndex) in current.lanes" :key="lane">
              <div
                class="lane-heading"
                :class="{ 'support-row': laneIndex > 0 }"
              >
                <span>0{{ laneIndex + 1 }}</span
                >{{ lane }}
              </div>
              <div
                v-for="b in visibleBands"
                :key="`${laneIndex}-${b}`"
                class="node-cell"
                :class="{ 'support-row': laneIndex > 0 }"
              >
                <button
                  v-for="node in current.nodes.filter(
                    (n) => n.band === b && n.lane === laneIndex,
                  )"
                  :key="node.id"
                  class="map-node"
                  :class="{
                    selected: selected.id === node.id,
                    supporting: laneIndex > 0,
                  }"
                  :aria-pressed="selected.id === node.id"
                  @click="selectNode(node)"
                >
                  <small class="mobile-band">{{ bands[b] }}</small
                  ><small>{{ laneIndex === 0 ? "主线递进" : "能力支撑" }}</small
                  ><strong>{{ node.title }}</strong
                  ><span>查看学习目标 ↗</span></button
                ><span
                  v-if="b !== visibleBands[visibleBands.length - 1]"
                  class="progress-arrow"
                  aria-hidden="true"
                  >→</span
                >
              </div>
            </template>
          </div>
        </div>
        <div class="map-foot">
          <button
            v-if="bandFilter >= 0"
            class="reset-map"
            @click="bandFilter = -1"
          >
            ← 返回当前范围全景</button
          ><span>→ 同一主线的发展方向，非逐条先修认证</span
          ><span>不显示虚构的学习进度</span>
        </div>
        <section v-if="bandFilter >= 0" class="band-summary">
          <span class="eyebrow">{{ bands[bandFilter] }} · 阶段展开</span>
          <h3>这一阶段，重点学什么？</h3>
          <button
            v-for="n in current.nodes.filter((n) => n.band === bandFilter)"
            :key="n.id"
            @click="selectNode(n)"
          >
            <strong>{{ n.title }}</strong
            ><span>{{ n.goal }}</span
            ><b>↗</b>
          </button>
          <p>
            当前按年段展示能力递进；逐年、上下册与单元目录将在教材映射核对后接入。
          </p>
        </section>
      </section>
      <aside
        ref="detailPanel"
        class="detail-panel"
        tabindex="-1"
        aria-label="知识点详情"
        aria-live="polite"
      >
        <span class="eyebrow"
          >{{ bands[selected.band] }} / {{ current.lanes[selected.lane] }}</span
        >
        <h2>{{ selected.title }}</h2>
        <span class="detail-tag">{{
          subject === "ZH" ? "能力递进示意" : "主题发展示意"
        }}</span>
        <h3>这一阶段，学到什么程度</h3>
        <p>{{ selected.goal }}</p>
        <div class="example">
          <span>用一个例子理解</span>
          <p>{{ selected.example }}</p>
        </div>
        <h3>容易忽略的地方</h3>
        <p>{{ selected.caution }}</p>
        <div class="context-links">
          <button v-if="previous" @click="navigateNode(previous)">
            <small>← 回看前一阶段</small
            ><strong>{{ previous.title }}</strong></button
          ><button v-if="next" @click="navigateNode(next)">
            <small>继续看下一阶段 →</small><strong>{{ next.title }}</strong>
          </button>
        </div>
        <h3>
          {{ selected.lane === 0 ? "同阶段的支撑能力" : "同阶段的主线目标" }}
        </h3>
        <button
          v-for="n in supportNodes"
          :key="n.id"
          class="support-link"
          @click="selectNode(n)"
        >
          {{ n.title }} <span>↗</span>
        </button>
        <p class="detail-note">
          本页用于评审图谱形式。节点尚未绑定线上知识点，讲解与练习入口将在映射核验后接入。
        </p>
      </aside>
    </div>
    <footer class="source-note">
      <strong>资料与边界</strong>
      <p>{{ current.source }}</p>
      <p>
        本样板仅展示两条主线及相关支撑能力，不代表全学科覆盖；年段位置不等同于特定教材的教学顺序。
      </p>
    </footer>
  </main>
</template>

<script setup lang="ts">
import { computed, ref, nextTick } from "vue";
import { atlas, bands, type AtlasNode } from "@/data/knowledgeAtlas";
const subjects = [
  { key: "MA" as const, name: "数学", en: "MATHEMATICS" },
  { key: "ZH" as const, name: "语文", en: "CHINESE" },
];
const subject = ref<"MA" | "ZH">("MA");
const stage = ref("all");
const bandFilter = ref(-1);
const selectedId = ref("0-2");
const detailPanel = ref<HTMLElement | null>(null);
function selectNode(node: AtlasNode) {
  selectedId.value = node.id;
  if (window.matchMedia("(max-width: 900px)").matches)
    nextTick(() => {
      detailPanel.value?.scrollIntoView({ behavior: "smooth", block: "start" });
      detailPanel.value?.focus({ preventScroll: true });
    });
}
const current = computed(() => atlas[subject.value]);
const stageBands = computed(() =>
  stage.value === "primary"
    ? [0, 1, 2]
    : stage.value === "junior"
      ? [3, 4]
      : stage.value === "senior"
        ? [5]
        : [0, 1, 2, 3, 4, 5],
);
const visibleBands = computed(() =>
  bandFilter.value < 0 ? stageBands.value : [bandFilter.value],
);
const selected = computed(
  () =>
    current.value.nodes.find((n) => n.id === selectedId.value) ||
    current.value.nodes[0],
);
const previous = computed(() =>
  current.value.nodes.find(
    (n) => n.lane === selected.value.lane && n.band === selected.value.band - 1,
  ),
);
const next = computed(() =>
  current.value.nodes.find(
    (n) => n.lane === selected.value.lane && n.band === selected.value.band + 1,
  ),
);
const supportNodes = computed(() =>
  current.value.nodes.filter(
    (n) =>
      n.band === selected.value.band &&
      (selected.value.lane === 0 ? n.lane > 0 : n.lane === 0),
  ),
);
function changeSubject(key: "MA" | "ZH") {
  subject.value = key;
}
function syncSelection() {
  if (!stageBands.value.includes(bandFilter.value)) bandFilter.value = -1;
  if (!visibleBands.value.includes(selected.value.band))
    selectedId.value = `0-${visibleBands.value[0]}`;
}
function focusBand(band: number) {
  bandFilter.value = band;
  syncSelection();
}
function navigateNode(node: AtlasNode) {
  if (!visibleBands.value.includes(node.band)) {
    stage.value = "all";
    bandFilter.value = -1;
  }
  selectNode(node);
}
</script>

<style scoped>
.atlas-page {
  --ink: #203b39;
  --accent: #146c60;
  --paper: #f7f8f3;
  --line: #dce3dc;
  background: var(--paper);
  color: var(--ink);
  min-height: 100vh;
  padding: 42px clamp(18px, 4vw, 64px);
  font-family: "PingFang SC", "Microsoft YaHei", sans-serif;
}
.atlas-page * {
  box-sizing: border-box;
}
.atlas-page button,
.atlas-page select {
  font: inherit;
}
.atlas-page button {
  cursor: pointer;
}
.atlas-page button:focus-visible,
.atlas-page select:focus-visible,
.back-link:focus-visible {
  outline: 3px solid #bb7941;
  outline-offset: 4px;
}
.atlas-header {
  display: flex;
  justify-content: space-between;
  gap: 24px;
  align-items: center;
  margin-bottom: 32px;
}
.eyebrow {
  font-size: 11px;
  letter-spacing: 1.5px;
  color: #60746a;
}
.atlas-header h1 {
  font-family: "Songti SC", "STSong", serif;
  font-size: 36px;
  font-weight: 600;
  letter-spacing: 2px;
  margin: 16px 0 10px;
}
.atlas-header p {
  color: #64736c;
  font-size: 14px;
}
.back-link {
  color: var(--accent);
  font-size: 13px;
  text-decoration: none;
}
.atlas-toolbar {
  display: flex;
  gap: 24px;
  align-items: center;
  flex-wrap: wrap;
  border-top: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
  padding: 18px 0;
  margin-bottom: 28px;
}
.subject-switch {
  display: flex;
  gap: 8px;
  margin-right: auto;
}
.subject-switch button {
  border: 1px solid var(--line);
  background: transparent;
  color: var(--ink);
  padding: 11px 18px;
  border-radius: 5px;
  font-size: 16px;
}
.subject-switch button[aria-pressed="true"] {
  background: var(--ink);
  color: white;
  border-color: var(--ink);
}
.subject-switch span {
  font-size: 9px;
  display: block;
  letter-spacing: 1px;
  margin-top: 5px;
}
.atlas-toolbar label {
  font-size: 12px;
  color: #63716b;
  display: flex;
  gap: 10px;
  align-items: center;
}
.atlas-toolbar select {
  border: 1px solid var(--line);
  padding: 10px;
  border-radius: 4px;
  background: #fff;
  color: var(--ink);
  max-width: 170px;
}
.atlas-body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 310px;
  gap: 24px;
  align-items: start;
}
.map-panel {
  min-width: 0;
  background: #fff;
  border: 1px solid var(--line);
  border-radius: 8px;
  overflow: hidden;
}
.map-heading {
  padding: 24px 24px 0;
  display: flex;
  gap: 14px;
  justify-content: space-between;
  align-items: start;
}
.map-heading h2 {
  font-family: "Songti SC", "STSong", serif;
  font-size: 23px;
  font-weight: 600;
  margin: 12px 0;
}
.sample-badge {
  font-size: 10px;
  color: #795b32;
  background: #f7efdf;
  padding: 6px 8px;
  white-space: nowrap;
  border-radius: 3px;
}
.map-help {
  font-size: 12px;
  color: #748078;
  padding: 0 24px;
  margin-bottom: 24px;
  line-height: 1.8;
}
.map-scroll {
  overflow: auto;
  padding: 0 24px 24px;
}
.map-grid {
  display: grid;
  min-width: max-content;
  row-gap: 18px;
}
.axis-label {
  font-size: 11px;
  color: #78857b;
  align-self: center;
  padding-right: 12px;
}
.band-heading {
  background: transparent;
  border: 0;
  border-bottom: 1px solid var(--line);
  text-align: left;
  padding: 0 14px 14px;
  color: var(--ink);
  font-size: 13px;
}
.band-heading small {
  display: block;
  font-size: 10px;
  color: #849085;
  margin-bottom: 6px;
}
.band-heading span {
  display: block;
  font-size: 10px;
  color: var(--accent);
  margin-top: 8px;
}
.lane-heading {
  font-size: 12px;
  align-self: center;
  padding-right: 18px;
  line-height: 1.7;
}
.lane-heading span {
  display: block;
  color: #9ca99e;
  font-size: 11px;
  margin-bottom: 8px;
}
.node-cell {
  position: relative;
  padding: 8px 20px 8px 0;
  display: flex;
}
.map-node {
  width: 100%;
  min-height: 138px;
  border: 1px solid #d3e2dc;
  background: #f4f8f5;
  border-radius: 5px;
  text-align: left;
  padding: 16px;
  color: var(--ink);
  transition:
    background 0.18s,
    border-color 0.18s;
}
.map-node small {
  font-size: 10px;
  color: #72877a;
  display: block;
}
.map-node strong {
  font-size: 14px;
  line-height: 1.65;
  display: block;
  margin: 12px 0;
}
.map-node > span {
  font-size: 10px;
  color: #72877a;
}
.map-node.supporting {
  background: #fcfcf9;
  border-color: #e3e6de;
}
.map-node.selected {
  background: #e3f0e9;
  border: 2px solid var(--accent);
  padding: 15px;
}
.map-node:hover {
  border-color: var(--accent);
}
.progress-arrow {
  position: absolute;
  right: 4px;
  top: 45%;
  color: #9aafa1;
  font-size: 16px;
}
.map-foot {
  border-top: 1px solid var(--line);
  padding: 15px 24px;
  display: flex;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  font-size: 10px;
  color: #748078;
}
.detail-panel {
  background: #fff;
  border: 1px solid var(--line);
  border-top: 3px solid var(--accent);
  border-radius: 5px;
  padding: 23px;
  position: sticky;
  top: 20px;
}
.detail-panel > .eyebrow {
  font-size: 10px;
  line-height: 1.7;
  letter-spacing: 0.5px;
}
.detail-panel h2 {
  font-family: "Songti SC", "STSong", serif;
  font-size: 25px;
  margin: 12px 0;
}
.detail-tag {
  display: inline-block;
  font-size: 10px;
  color: var(--accent);
  background: #eaf2ec;
  padding: 5px 8px;
}
.detail-panel h3 {
  font-size: 12px;
  margin: 26px 0 10px;
}
.detail-panel p {
  font-size: 13px;
  line-height: 1.9;
  color: #596d62;
  margin: 0;
}
.example {
  border-left: 2px solid #bf8c52;
  background: #faf6ee;
  padding: 14px;
  margin-top: 20px;
}
.example > span {
  color: #8b673b;
  font-size: 10px;
}
.example p {
  margin-top: 8px;
}
.context-links {
  border-top: 1px solid var(--line);
  border-bottom: 1px solid var(--line);
  margin-top: 24px;
  padding: 14px 0;
  display: grid;
  gap: 10px;
}
.context-links button {
  border: 0;
  background: transparent;
  text-align: left;
  padding: 7px 0;
  color: var(--accent);
}
.context-links small {
  font-size: 10px;
  display: block;
  color: #7c8c7e;
  margin-bottom: 7px;
}
.context-links strong {
  font-size: 13px;
}
.support-link {
  display: flex;
  justify-content: space-between;
  width: 100%;
  padding: 10px 0;
  color: var(--accent);
  background: transparent;
  border: 0;
  border-bottom: 1px solid #edf0e9;
  text-align: left;
  font-size: 12px !important;
}
.detail-panel .detail-note {
  font-size: 10px;
  color: #899388;
  margin-top: 22px;
}
.source-note {
  margin-top: 24px;
  color: #7b877b;
  font-size: 11px;
  line-height: 1.8;
}
.source-note strong {
  color: #5d6d61;
}
.source-note p {
  margin: 5px 0;
}
.band-summary {
  padding: 24px;
  border-top: 1px solid var(--line);
}
.band-summary h3 {
  font-size: 18px;
  margin: 12px 0 20px;
}
.band-summary button {
  display: grid;
  grid-template-columns: 150px 1fr 20px;
  gap: 18px;
  text-align: left;
  width: 100%;
  background: transparent;
  border: 0;
  border-top: 1px solid var(--line);
  padding: 18px 0;
  color: var(--ink);
  font-size: 12px;
  line-height: 1.8;
}
.band-summary button span {
  color: #6f7f72;
}
.band-summary p {
  font-size: 11px;
  color: #7b877b;
  line-height: 1.8;
}
@media (min-width: 1800px) {
  .atlas-body {
    grid-template-columns: minmax(0, 1fr) 350px;
  }
}
@media (max-width: 900px) {
  .atlas-body {
    grid-template-columns: 1fr;
  }
  .detail-panel {
    position: static;
  }
  .atlas-header h1 {
    font-size: 29px;
  }
  .map-heading {
    flex-direction: column;
  }
  .atlas-toolbar {
    gap: 16px;
  }
  .subject-switch {
    width: 100%;
  }
  .atlas-toolbar label {
    flex: 1;
    min-width: 130px;
    flex-wrap: wrap;
  }
  .atlas-toolbar select {
    width: 100%;
  }
  .map-grid {
    row-gap: 10px;
  }
  .atlas-header {
    align-items: start;
  }
  .back-link {
    font-size: 11px;
    max-width: 80px;
    line-height: 1.8;
  }
  .band-summary button {
    grid-template-columns: 1fr 20px;
    gap: 5px;
  }
  .band-summary button span {
    grid-column: 1;
    grid-row: 2;
  }
  .band-summary button b {
    grid-column: 2;
    grid-row: 1;
  }
}

.reset-map {
  border: 0;
  background: transparent;
  color: var(--accent);
  padding: 0;
  font-size: 11px;
}
.mobile-band {
  display: none !important;
}
@media (max-width: 600px) {
  .map-grid {
    display: flex;
    flex-direction: column;
    min-width: 0;
  }
  .map-grid .axis-label,
  .map-grid .band-heading,
  .map-grid .support-row {
    display: none;
  }
  .node-cell {
    padding: 0 0 20px;
  }
  .map-node {
    min-height: 115px;
  }
  .map-node .mobile-band {
    display: block !important;
    color: var(--accent);
    margin-bottom: 10px;
  }
  .progress-arrow {
    right: 50%;
    top: auto;
    bottom: 0;
    transform: rotate(90deg);
  }
  .lane-heading {
    align-self: start;
    padding: 12px 0;
  }
  .lane-heading span {
    display: inline;
    margin-right: 8px;
  }
  .map-scroll {
    padding: 0 18px 18px;
  }
  .map-heading {
    padding: 18px 18px 0;
  }
  .map-help {
    padding: 0 18px;
  }
  .detail-panel {
    scroll-margin-top: 16px;
  }
  .source-note {
    overflow-wrap: anywhere;
  }
}
</style>
