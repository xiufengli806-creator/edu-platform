<template>
  <div class="overview" :class="{ mobile: isNarrow }">
    <div class="overview-body">
      <section class="map-panel" aria-label="知识主线全景">
        <div class="map-heading">
          <div>
            <span class="eyebrow">{{ subjectData.name }} · 小初高主线全景</span>
            <h2>{{ subjectData.focus }}</h2>
          </div>
          <span class="sample-badge">阶段目标摘要 · 非细知识点清单</span>
        </div>
        <p class="map-help">
          横向看成长年段，纵向看五条主线。点格查看阶段目标，再进入该范围真实目录。
        </p>

        <!-- Desktop matrix -->
        <div v-if="!isNarrow" class="map-scroll">
          <div
            class="map-grid"
            :style="{
              gridTemplateColumns: `132px repeat(${visibleBands.length}, minmax(140px, 1fr))`,
            }"
          >
            <div class="axis-label">学习主线 / 年段 →</div>
            <button
              v-for="band in visibleBands"
              :key="`band-${band.id}`"
              class="band-heading"
              type="button"
              @click="emitOpenBand(band.id)"
            >
              <small>{{ band.stageLabel }}</small>
              {{ band.shortLabel }}
              <span>进入目录 ↓</span>
            </button>
            <template
              v-for="(strand, strandIndex) in subjectData.strands"
              :key="strand.id"
            >
              <div class="lane-heading">
                <span>0{{ strandIndex + 1 }}</span>
                {{ strand.name }}
              </div>
              <div
                v-for="band in visibleBands"
                :key="`${strand.id}-${band.id}`"
                class="node-cell"
              >
                <button
                  v-if="cellAt(strand.id, band.id)"
                  type="button"
                  class="map-node"
                  :class="{
                    selected:
                      selectedStrandId === strand.id &&
                      selectedBandId === band.id,
                  }"
                  :aria-pressed="
                    selectedStrandId === strand.id &&
                    selectedBandId === band.id
                  "
                  @click="selectCell(strand.id, band.id)"
                >
                  <small>阶段目标</small>
                  <strong>{{ cellAt(strand.id, band.id)!.title }}</strong>
                  <span>查看说明 ↗</span>
                </button>
              </div>
            </template>
          </div>
        </div>

        <!-- Mobile: vertical strand accordion + band strip -->
        <div v-else class="mobile-map">
          <div class="band-strip" role="tablist" aria-label="年段">
            <button
              v-for="band in visibleBands"
              :key="band.id"
              type="button"
              role="tab"
              :aria-selected="mobileBandId === band.id"
              @click="mobileBandId = band.id"
            >
              {{ band.shortLabel }}
            </button>
          </div>
          <details
            v-for="(strand, strandIndex) in subjectData.strands"
            :key="strand.id"
            class="strand-block"
            :open="openStrandId === strand.id"
            @toggle="onStrandToggle(strand.id, $event)"
          >
            <summary>
              <span class="idx">0{{ strandIndex + 1 }}</span>
              <strong>{{ strand.name }}</strong>
              <small>{{ strand.description }}</small>
            </summary>
            <button
              v-if="cellAt(strand.id, mobileBandId)"
              type="button"
              class="map-node"
              :class="{
                selected:
                  selectedStrandId === strand.id &&
                  selectedBandId === mobileBandId,
              }"
              @click="selectCell(strand.id, mobileBandId)"
            >
              <small>{{ bandLabel(mobileBandId) }} · 阶段目标</small>
              <strong>{{ cellAt(strand.id, mobileBandId)!.title }}</strong>
              <span>{{ cellAt(strand.id, mobileBandId)!.goal }}</span>
            </button>
            <button
              type="button"
              class="open-band-link"
              @click="emitOpenBand(mobileBandId, strand.id)"
            >
              进入「{{ bandLabel(mobileBandId) }} · {{ strand.name }}」目录 →
            </button>
          </details>
        </div>

        <div class="map-foot">
          <span>→ 同一主线的发展方向示意，非逐条先修认证</span>
          <span>全景格为阶段目标聚合，不堆全部细知识点</span>
        </div>
      </section>

      <aside
        ref="detailPanel"
        class="detail-panel"
        tabindex="-1"
        aria-label="阶段目标说明"
        aria-live="polite"
      >
        <template v-if="selectedCell && selectedBand && selectedStrand">
          <span class="eyebrow"
            >{{ selectedBand.label }} / {{ selectedStrand.name }}</span
          >
          <h2>{{ selectedCell.title }}</h2>
          <span class="detail-tag">阶段目标摘要</span>
          <h3>这一阶段，学到什么程度</h3>
          <p>{{ selectedCell.goal }}</p>
          <div v-if="selectedCell.example" class="example">
            <span>用一个例子理解</span>
            <p>{{ selectedCell.example }}</p>
          </div>
          <template v-if="selectedCell.caution">
            <h3>容易忽略的地方</h3>
            <p>{{ selectedCell.caution }}</p>
          </template>
          <div class="detail-actions">
            <button type="button" class="primary-cta" @click="emitOpenSelected">
              进入这一阶段目录 →
            </button>
            <button
              v-if="previousCell"
              type="button"
              class="nav-link"
              @click="selectCell(selectedStrandId, previousCell.bandId)"
            >
              <small>← 回看前一年段</small>
              <strong>{{ previousCell.title }}</strong>
            </button>
            <button
              v-if="nextCell"
              type="button"
              class="nav-link"
              @click="selectCell(selectedStrandId, nextCell.bandId)"
            >
              <small>继续看下一年段 →</small>
              <strong>{{ nextCell.title }}</strong>
            </button>
          </div>
          <p class="detail-note">{{ subjectData.disclaimer }}</p>
        </template>
        <template v-else>
          <p class="empty-hint">点左侧主线格，这里展开阶段目标；再进入真实目录。</p>
          <p class="detail-note">{{ subjectData.disclaimer }}</p>
        </template>
      </aside>
    </div>
    <footer class="source-note">
      <strong>资料与边界</strong>
      <p>{{ subjectData.source }}</p>
    </footer>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from "vue";
import {
  atlasOverviewBySubject,
  atlasOverviewBands,
  bandsForStage,
  findOverviewCell,
  type AtlasStage,
  type AtlasSubjectId,
} from "@/data/mathAtlasOverview";

const props = withDefaults(
  defineProps<{
    subject: AtlasSubjectId;
    /** 学段筛选：收窄全景列；正式页用 primary|junior|senior */
    stageFilter: AtlasStage;
    selectedStrandId?: string;
    selectedBandId?: string;
  }>(),
  {
    selectedStrandId: "",
    selectedBandId: "",
  },
);

const emit = defineEmits<{
  select: [payload: { strandId: string; bandId: string }];
  openCatalog: [
    payload: { strandId?: string; bandId: string; stage: AtlasStage; grade: number },
  ];
}>();

const subjectData = computed(() => atlasOverviewBySubject[props.subject]);
const visibleBands = computed(() => bandsForStage(props.stageFilter));

const selectedStrandId = ref(props.selectedStrandId);
const selectedBandId = ref(props.selectedBandId);
const detailPanel = ref<HTMLElement | null>(null);
const isNarrow = ref(false);
const openStrandId = ref("");
const mobileBandId = ref(visibleBands.value[0]?.id || "g1-2");

function syncNarrow() {
  isNarrow.value = window.matchMedia("(max-width: 700px)").matches;
}

onMounted(() => {
  syncNarrow();
  window.addEventListener("resize", syncNarrow);
  if (!selectedStrandId.value && subjectData.value.strands[0]) {
    selectedStrandId.value = subjectData.value.strands[0].id;
  }
  if (
    !selectedBandId.value ||
    !visibleBands.value.some((b) => b.id === selectedBandId.value)
  ) {
    selectedBandId.value = visibleBands.value[0]?.id || "";
  }
  openStrandId.value = selectedStrandId.value;
  mobileBandId.value = selectedBandId.value || visibleBands.value[0]?.id || "g1-2";
});

onUnmounted(() => {
  window.removeEventListener("resize", syncNarrow);
});

watch(
  () => [props.subject, props.stageFilter] as const,
  () => {
    if (!visibleBands.value.some((b) => b.id === selectedBandId.value)) {
      selectedBandId.value = visibleBands.value[0]?.id || "";
    }
    mobileBandId.value = selectedBandId.value || visibleBands.value[0]?.id || "g1-2";
    if (!subjectData.value.strands.some((s) => s.id === selectedStrandId.value)) {
      selectedStrandId.value = subjectData.value.strands[0]?.id || "";
      openStrandId.value = selectedStrandId.value;
    }
  },
);

watch(
  () => [props.selectedStrandId, props.selectedBandId] as const,
  ([strand, band]) => {
    if (strand) selectedStrandId.value = strand;
    if (band) selectedBandId.value = band;
  },
);

function cellAt(strandId: string, bandId: string) {
  return findOverviewCell(props.subject, strandId, bandId);
}

function bandLabel(bandId: string) {
  return atlasOverviewBands.find((b) => b.id === bandId)?.shortLabel || bandId;
}

const selectedCell = computed(() =>
  selectedStrandId.value && selectedBandId.value
    ? cellAt(selectedStrandId.value, selectedBandId.value)
    : undefined,
);
const selectedBand = computed(() =>
  atlasOverviewBands.find((b) => b.id === selectedBandId.value),
);
const selectedStrand = computed(() =>
  subjectData.value.strands.find((s) => s.id === selectedStrandId.value),
);

const bandIndex = computed(() =>
  atlasOverviewBands.findIndex((b) => b.id === selectedBandId.value),
);
const previousCell = computed(() => {
  if (!selectedStrandId.value || bandIndex.value <= 0) return undefined;
  const prev = atlasOverviewBands[bandIndex.value - 1];
  if (!visibleBands.value.some((b) => b.id === prev.id)) return undefined;
  return cellAt(selectedStrandId.value, prev.id);
});
const nextCell = computed(() => {
  if (!selectedStrandId.value || bandIndex.value < 0) return undefined;
  const next = atlasOverviewBands[bandIndex.value + 1];
  if (!next || !visibleBands.value.some((b) => b.id === next.id))
    return undefined;
  return cellAt(selectedStrandId.value, next.id);
});

function selectCell(strandId: string, bandId: string) {
  selectedStrandId.value = strandId;
  selectedBandId.value = bandId;
  openStrandId.value = strandId;
  mobileBandId.value = bandId;
  emit("select", { strandId, bandId });
  nextTick(() => {
    if (window.matchMedia("(max-width: 900px)").matches) {
      detailPanel.value?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
    detailPanel.value?.focus({ preventScroll: true });
  });
}

function onStrandToggle(strandId: string, event: Event) {
  const el = event.target as HTMLDetailsElement;
  if (el.open) openStrandId.value = strandId;
}

function emitOpenBand(bandId: string, strandId?: string) {
  const band = atlasOverviewBands.find((b) => b.id === bandId);
  if (!band) return;
  emit("openCatalog", {
    bandId,
    strandId,
    stage: band.stage,
    grade: band.startGrade,
  });
}

function emitOpenSelected() {
  if (!selectedBand.value) return;
  emit("openCatalog", {
    bandId: selectedBand.value.id,
    strandId: selectedStrandId.value || undefined,
    stage: selectedBand.value.stage,
    grade: selectedBand.value.startGrade,
  });
}
</script>

<style scoped>
.overview {
  --ink: #203b39;
  --accent: #146c60;
  --line: #dce3dc;
  color: var(--ink);
}
.overview * {
  box-sizing: border-box;
}
.overview button {
  font: inherit;
  cursor: pointer;
}
.overview button:focus-visible {
  outline: 3px solid #b77d45;
  outline-offset: 3px;
}
.overview-body {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(260px, 300px);
  gap: 16px;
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
  padding: 18px 18px 0;
  display: flex;
  gap: 12px;
  justify-content: space-between;
  align-items: start;
}
.eyebrow {
  font-size: 10px;
  letter-spacing: 1.2px;
  color: #60746a;
}
.map-heading h2 {
  font-family: "Songti SC", "STSong", serif;
  font-size: 20px;
  font-weight: 600;
  margin: 8px 0 0;
  letter-spacing: 0.5px;
}
.sample-badge {
  flex-shrink: 0;
  font-size: 10px;
  color: #7a5a28;
  background: #fff8ee;
  border: 1px solid #e6d2ad;
  padding: 5px 8px;
  border-radius: 4px;
  line-height: 1.4;
  max-width: 9.5rem;
}
.map-help {
  margin: 10px 18px 14px;
  font-size: 12px;
  color: #64736c;
  line-height: 1.7;
}
.map-scroll {
  padding: 0 14px 14px;
  overflow-x: auto;
}
.map-grid {
  display: grid;
  gap: 8px 6px;
  align-items: stretch;
  min-width: 0;
}
.axis-label {
  font-size: 10px;
  color: #8a988c;
  align-self: end;
  padding-bottom: 8px;
}
.band-heading {
  border: 1px solid var(--line);
  background: #f4f7f3;
  border-radius: 5px;
  padding: 10px 8px;
  text-align: left;
  color: var(--ink);
  font-size: 13px;
  font-weight: 600;
}
.band-heading small,
.band-heading span {
  display: block;
  font-weight: 400;
  font-size: 10px;
  color: #718174;
  margin: 2px 0;
}
.band-heading span {
  color: var(--accent);
}
.lane-heading {
  font-size: 12px;
  font-weight: 600;
  padding: 10px 6px 10px 0;
  line-height: 1.45;
  color: var(--ink);
}
.lane-heading span {
  display: block;
  font-size: 9px;
  letter-spacing: 1px;
  color: #8c988c;
  font-weight: 400;
  margin-bottom: 4px;
}
.node-cell {
  min-width: 0;
}
.map-node {
  width: 100%;
  min-height: 108px;
  text-align: left;
  border: 1px solid var(--line);
  background: #fafbf7;
  border-radius: 5px;
  padding: 12px 10px;
  color: var(--ink);
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.map-node small {
  font-size: 10px;
  color: #7d897d;
}
.map-node strong {
  font-size: 13px;
  font-weight: 600;
  line-height: 1.45;
}
.map-node > span {
  margin-top: auto;
  font-size: 11px;
  color: var(--accent);
  line-height: 1.5;
}
.map-node.selected {
  background: #e3f0e9;
  border: 2px solid var(--accent);
  padding: 11px 9px;
}
.map-node:hover {
  border-color: var(--accent);
}
.map-foot {
  border-top: 1px solid var(--line);
  padding: 12px 18px;
  display: flex;
  justify-content: space-between;
  gap: 10px;
  flex-wrap: wrap;
  font-size: 10px;
  color: #748078;
}
.detail-panel {
  background: #fff;
  border: 1px solid var(--line);
  border-top: 3px solid var(--accent);
  border-radius: 5px;
  padding: 18px;
  position: sticky;
  top: 16px;
  min-width: 0;
  scroll-margin-top: 16px;
}
.detail-panel > .eyebrow {
  font-size: 10px;
  line-height: 1.6;
}
.detail-panel h2 {
  font-family: "Songti SC", "STSong", serif;
  font-size: 22px;
  margin: 10px 0;
  font-weight: 600;
}
.detail-tag {
  display: inline-block;
  font-size: 10px;
  color: var(--accent);
  background: #eaf2ec;
  padding: 4px 8px;
}
.detail-panel h3 {
  font-size: 12px;
  margin: 20px 0 8px;
}
.detail-panel p {
  font-size: 13px;
  line-height: 1.85;
  color: #596d62;
  margin: 0;
}
.example {
  border-left: 2px solid #bf8c52;
  background: #faf6ee;
  padding: 12px;
  margin-top: 16px;
}
.example > span {
  color: #8b673b;
  font-size: 10px;
}
.example p {
  margin-top: 6px;
}
.detail-actions {
  margin-top: 20px;
  display: grid;
  gap: 10px;
}
.primary-cta {
  border: 0;
  background: var(--accent);
  color: #fff;
  border-radius: 4px;
  padding: 11px 14px;
  font-size: 13px;
  text-align: left;
}
.nav-link {
  border: 0;
  background: transparent;
  text-align: left;
  padding: 6px 0;
  color: var(--accent);
  border-top: 1px solid var(--line);
}
.nav-link small {
  display: block;
  font-size: 10px;
  color: #7c8c7e;
  margin-bottom: 4px;
}
.nav-link strong {
  font-size: 13px;
  color: var(--ink);
}
.detail-note,
.empty-hint {
  font-size: 11px;
  color: #899388;
  line-height: 1.75;
  margin-top: 18px !important;
}
.empty-hint {
  color: #64736c;
  font-size: 13px;
}
.source-note {
  margin-top: 14px;
  color: #7b877b;
  font-size: 11px;
  line-height: 1.75;
}
.source-note strong {
  color: #5d6d61;
}
.source-note p {
  margin: 4px 0 0;
}
.mobile-map {
  padding: 0 14px 14px;
}
.band-strip {
  display: flex;
  gap: 6px;
  overflow-x: auto;
  padding-bottom: 10px;
  margin-bottom: 6px;
  -webkit-overflow-scrolling: touch;
}
.band-strip button {
  flex: 0 0 auto;
  border: 1px solid var(--line);
  background: #fff;
  border-radius: 999px;
  padding: 7px 12px;
  font-size: 12px;
  color: var(--ink);
}
.band-strip button[aria-selected="true"] {
  background: var(--ink);
  color: #fff;
  border-color: var(--ink);
}
.strand-block {
  border: 1px solid var(--line);
  border-radius: 6px;
  margin-bottom: 8px;
  background: #fafbf7;
}
.strand-block summary {
  cursor: pointer;
  list-style: none;
  padding: 12px 12px;
  display: grid;
  grid-template-columns: auto 1fr;
  gap: 2px 10px;
}
.strand-block summary::-webkit-details-marker {
  display: none;
}
.strand-block .idx {
  grid-row: 1 / span 2;
  font-size: 10px;
  color: #8c988c;
  letter-spacing: 1px;
  align-self: center;
}
.strand-block strong {
  font-size: 14px;
}
.strand-block summary small {
  font-size: 11px;
  color: #718174;
  line-height: 1.5;
}
.strand-block .map-node {
  margin: 0 10px 8px;
  min-height: 0;
}
.strand-block .map-node > span {
  color: #596d62;
  font-size: 12px;
}
.open-band-link {
  display: block;
  width: calc(100% - 20px);
  margin: 0 10px 12px;
  border: 0;
  background: transparent;
  color: var(--accent);
  text-align: left;
  font-size: 12px;
  padding: 4px 0;
}
@media (max-width: 900px) {
  .overview-body {
    grid-template-columns: 1fr;
  }
  .detail-panel {
    position: static;
  }
}
@media (max-width: 700px) {
  .map-heading {
    flex-direction: column;
  }
  .sample-badge {
    max-width: none;
  }
}
</style>
