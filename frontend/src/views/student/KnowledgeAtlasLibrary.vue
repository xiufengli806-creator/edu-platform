<template>
  <main ref="libraryRoot" class="library primary-library">
    <section v-if="subject === 'EN' || !showCatalog || (search && !selected) || (stage !== 'primary' && activeEdition)" class="toolbar" aria-label="地图筛选">
      <details class="scope-picker">
        <summary>{{ stageLabel }}{{ subjectLabel }}</summary>
        <div class="scope-options">
          <button v-for="item in subjects" :key="item.id" type="button" :aria-pressed="item.id === subject"
            @click="chooseScope(item.id, stage)">{{ stageLabel }}{{ item.label }}</button>
          <button v-for="item in stageOptions.filter(option => option.id !== stage && (subject !== 'EN' || option.id !== 'primary'))" :key="item.id" type="button"
            @click="chooseScope(subject, item.id)">{{ item.label }}{{ subjectLabel }}</button>
        </div>
      </details>
      <input v-if="stage === 'primary' || activeEdition" v-model="search" class="search-input" type="search"
        :aria-label="stage === 'primary' ? '搜索知识点' : '搜索本册目录'"
        :placeholder="stage === 'primary' ? '搜索知识点' : '搜索本册目录'" />
    </section>
    <div v-if="loading" class="notice" role="status">正在读取知识目录…</div>
    <div v-else-if="error" class="notice" role="alert">
      <p>{{ error }}</p>
      <button @click="load">重新加载</button>
    </div>
    <section v-else-if="data && subject === 'EN'" class="primary-overview" aria-labelledby="english-heading">
      <h1 id="english-heading">{{ stageLabel }}英语能力目录</h1>
      <p>按能力浏览。辽源在用教材的册次与单元待核。</p>
      <section v-for="strand in data.strands" v-show="englishNodes(strand.id).length" :key="strand.id" class="primary-band">
        <h2>{{ strand.name }}</h2>
        <div v-for="node in englishNodes(strand.id)" :key="node.id" class="grade-row">
          <router-link v-if="node.explanation_id" :to="{ path: `/explanations/${node.explanation_id}`, query: { returnTo: route.fullPath } }">{{ node.name }}</router-link>
          <strong v-else>{{ node.name }}</strong>
          <span v-if="node.practice_count">{{ node.practice_count }} 道练习</span>
          <span v-else-if="node.performance_task_count">含开放练习</span>
          <audio v-if="node.code && englishAudio[node.code]" controls preload="none" :src="englishAudio[node.code]" :aria-label="node.name" />
        </div>
      </section>
    </section>
    <template v-else-if="data">
      <div v-if="showCatalog && !(stage === 'primary' && selected && !activeEdition)" class="view-switch" aria-label="目录操作">
        <button type="button" class="layer-back" @click="backToOverview">‹ {{ stageLabel }}全景</button>
        <details v-if="currentVolumeEditions.length" ref="versionPicker" class="catalog-menu" name="atlas-catalog-menu">
          <summary>{{ activeEdition ? "切换教材版本" : "教材版本" }}</summary>
          <div class="catalog-menu-body">
            <button type="button" :aria-pressed="!activeEdition" @click="chooseVolumeEdition('')">系统知识目录</button>
            <button v-for="edition in currentVolumeEditions" :key="edition.id" type="button"
              :aria-pressed="editionId === edition.id" @click="chooseVolumeEdition(edition.id)">
              {{ edition.label }}
            </button>
          </div>
        </details>
        <details class="catalog-menu" name="atlas-catalog-menu">
          <summary>教材与显示设置</summary>
          <div class="catalog-menu-body">
            <template v-if="data.curriculum_profile">
              <strong>{{ data.curriculum_profile.label }}</strong>
              <span>{{ data.curriculum_profile.publisher_label }} · {{ data.curriculum_profile.preferred_revision }}</span>
              <p v-if="isCandidateCurriculum">南京候选，待市教育局选用公示。</p>
              <p>{{ data.curriculum_profile.note }}</p>
              <router-link v-if="$router.hasRoute('StudentExamRegion')" :to="{ name: 'StudentExamRegion' }">切换升学考区</router-link>
            </template>
            <label v-if="stage === 'primary'" class="mastery-switch">
              <input v-model="showMastery" type="checkbox" /> 显示我的掌握情况
            </label>
            <p v-if="showMastery && !data.mastery_available">当前账号没有学生档案，仅展示知识目录。</p>
            <p>主线分类和教材映射正在校审，详细状态见对应条目。</p>
            <router-link to="/knowledge-atlas-preview">查看小初高主线样板</router-link>
            <details
              v-if="(stage === 'primary' || stage === 'junior') && data.standard_bridge?.topics?.length"
              class="standard-bridge"
            >
              <summary>
                {{ data.standard_bridge.label }} <span>展开看能力怎样延伸</span>
              </summary>
              <p class="hint">
                {{ data.standard_bridge.revision }} · {{ data.standard_bridge.note }}
              </p>
              <div class="bridge-topics">
                <article v-for="topic in data.standard_bridge.topics" :key="topic.id">
                  <h3>{{ topic.title }}</h3>
                  <p>{{ topic.bridge }}</p>
                  <p class="bridge-next">{{ topic.next }}</p>
                  <a
                    :href="`${data.standard_bridge.source_url}#page=${topic.pdf_page}`"
                    target="_blank"
                    rel="noopener noreferrer"
                    >核对课标 · 正文第 {{ topic.printed_page }} 页 ↗</a
                  >
                </article>
              </div>
            </details>
            <p v-if="stage === 'senior' && data.standard_bridge?.status === 'researching'" class="hint">
              {{ data.standard_bridge.note }}
            </p>
          </div>
        </details>
      </div>
      <section v-if="!showCatalog && stage === 'primary' && !showStageStrands" class="primary-overview" aria-labelledby="primary-heading">
        <h1 id="primary-heading">小学六年全景</h1>
        <section v-for="(band, index) in primaryBands" :key="band.id" class="primary-band">
          <h2>{{ band.label }} <span>{{ primaryHighlights[bookSubject].bands[index] }}</span></h2>
          <button v-for="g in band.grades" :key="g" type="button" class="grade-row" @click="openPrimaryGrade(g)">
            <strong>{{ gradeName(g) }}年级</strong>
            <span>{{ primaryHighlights[bookSubject].grades[g - 1] }}</span>
            <span class="row-arrow" aria-hidden="true">›</span>
          </button>
        </section>
      </section>
      <section v-if="stage === 'junior' && ((!showCatalog && !showStageStrands) || (showCatalog && !grade && !activeEdition))"
        class="primary-overview" aria-labelledby="junior-heading">
        <h1 id="junior-heading">初中三年全景</h1>
        <div class="primary-band">
          <button v-for="g in juniorGrades" :key="g" type="button" class="grade-row" @click="openJuniorGrade(g)">
            <strong>{{ gradeName(g) }}年级</strong>
            <span>{{ juniorHighlights[bookSubject][g - 7] }}</span>
            <span class="row-arrow" aria-hidden="true">›</span>
          </button>
        </div>
      </section>
      <section v-if="stage === 'senior' && !activeEdition && !showStageStrands" class="primary-overview" aria-labelledby="senior-heading">
        <h1 id="senior-heading">高中课程全景</h1>
        <p v-if="!seniorModules.length" class="hint">当前学科暂未收录课程模块。</p>
        <section v-for="moduleGroup in seniorModules" :key="moduleGroup.label" class="primary-band">
          <h2>{{ moduleGroup.label }}</h2>
          <button v-for="edition in moduleGroup.editions" :key="edition.id" type="button" class="grade-row"
            :disabled="edition.status !== 'directory_available'" @click="openModule(edition.id)">
            <strong>{{ edition.module || edition.label }}</strong>
            <span>{{ edition.status === 'directory_available' ? editionHighlights(edition) : '目录核验中' }}</span>
            <span v-if="edition.status === 'directory_available'" class="row-arrow" aria-hidden="true">›</span>
          </button>
        </section>
      </section>
      <button v-if="!showCatalog && !showStageStrands" type="button" class="atlas-text-button"
        @click="showStageStrands = true">按知识主线浏览 →</button>
      <button v-if="!showCatalog && showStageStrands" type="button" class="atlas-text-button"
        @click="showStageStrands = false">‹ 返回{{ stage === 'primary' ? '六年' : stageLabel }}全景</button>
      <KnowledgeAtlasOverview
        v-if="!showCatalog && showStageStrands"
        :subject="bookSubject"
        :stage-filter="stage"
        :selected-strand-id="overviewStrand"
        :selected-band-id="overviewBand"
        @select="onOverviewSelect"
        @open-catalog="openFromOverview"
      />
      <template v-if="showCatalog">
      <section v-if="stage === 'junior' && juniorGrade" class="stage-volume">
        <h1 class="catalog-title">{{ gradeName(juniorGrade) }}年级{{ subjectLabel }}</h1>
        <div class="catalog-controls">
          <div class="term-nav" aria-label="册次筛选">
            <button v-for="volume in primaryTerms" :key="volume" type="button" :aria-pressed="juniorTerm === volume"
              @click="openJuniorVolume(volume)">{{ volume }}册</button>
          </div>
        </div>
        <p v-if="!activeEdition" class="notice">{{ juniorVolumeStatus }}</p>
      </section>
      <KnowledgeAtlasEdition
        v-if="activeEdition"
        :key="activeEdition.id"
        :edition="activeEdition"
        :nodes="data.nodes"
        :edges="data.edges"
        :search="search"
        :compact="stage !== 'primary'"
        :hide-volume-heading="stage === 'junior'"
      />
      <template v-else-if="stage === 'primary'">
        <section v-if="!grade && !search.trim()" class="grade-map" aria-label="年级全景">
          <button
            v-for="g in primaryGrades"
            :key="g"
            :aria-pressed="grade === g"
            @click="openPrimaryGrade(g)"
          >
            <small>PRIMARY / 0{{ g }}</small
            ><strong>{{ gradeName(g) }}年级</strong
            ><span>{{ gradeNodes(g).length }} 个目录条目</span><i>进入 →</i>
          </button>
        </section>
        <div v-if="grade || search.trim()" class="body-grid layered-grid">
          <section v-if="!selected" class="catalog">
            <h1 class="catalog-title">{{ search.trim() ? `搜索结果 · ${visibleNodes.length} 项` : `${gradeName(grade)}年级${data.subject_name}` }}</h1>
            <div v-if="grade && !search.trim()" class="catalog-controls">
              <div class="term-nav" aria-label="册次筛选">
                <button v-for="t in primaryTerms" :key="t" type="button" :aria-pressed="term === t"
                  @click="term = t; unit = ''">{{ t }}册</button>
              </div>
              <button class="atlas-text-button" type="button" :aria-pressed="groupBy === 'strand'"
                @click="groupBy = groupBy === 'unit' ? 'strand' : 'unit'; unit = ''; strandFilter = ''">
                {{ groupBy === 'unit' ? '按知识主线' : '按教材单元' }}
              </button>
            </div>
            <p v-if="groups.length === 0" class="notice">
              {{ search.trim() ? "没有匹配的知识点。" : "这一册暂未收录知识点。" }}
            </p>
            <section v-for="(group, index) in groups" :key="group.key" class="unit-list">
              <h2>
                <button v-if="!search.trim()" type="button" class="unit-toggle"
                  :aria-expanded="activeGroup?.key === group.key" :aria-controls="`atlas-unit-${index}`"
                  @click="toggleGroup(group.key)">
                  {{ group.name }} <span aria-hidden="true">{{ activeGroup?.key === group.key ? '⌃' : '⌄' }}</span>
                </button>
                <template v-else>{{ group.name }}</template>
              </h2>
              <div v-if="search.trim() || activeGroup?.key === group.key" :id="`atlas-unit-${index}`">
                <button v-for="node in group.nodes" :key="node.id" type="button" class="knowledge-node"
                  @click="selectNode(node)">
                  <strong>{{ node.name }}</strong>
                  <small v-if="search.trim() && groupBy === 'strand'">{{ node.level }}</small>
                  <span v-if="showMastery && node.mastery_status" class="mastery-label">{{ masteryLabel(node.mastery_status) }}</span>
                  <span class="row-arrow" aria-hidden="true">›</span>
                </button>
              </div>
            </section>
          </section>
          <aside
            v-if="selected"
            ref="detailPanel"
            class="detail"
            tabindex="-1"
            aria-label="知识点详情"
            aria-live="polite"
          >
            <button class="atlas-text-button detail-back" type="button" @click="returnToCatalog()">
              ‹ {{ search.trim() ? "搜索结果" : selected.grade && selected.term ? `${gradeName(selected.grade)}年级${selected.term}册` : "知识点列表" }}
            </button>
            <template v-if="selected">
              <h1 class="catalog-title">{{ selected.name }}</h1>
              <p v-if="selected.description" class="description">{{ selected.description }}</p>
              <div v-if="selected.explanation_id" class="actions">
                <router-link :to="resourceLink()">阅读讲解</router-link>
              </div>
              <KnowledgeAtlasQuestions :key="selected.id" :point-id="selected.id" :point-name="selected.name" />
              <details class="point-meta">
                <summary>教材位置与校审说明</summary>
                <p>{{ selected.level }} · {{ selected.unit_title || selected.unit }} · {{ strandName(selected.strand) }}</p>
                <p
                  v-if="selected.content_warning"
                  class="curriculum-warning"
                  role="note"
                >
                  <strong>讲解覆盖范围</strong><br />{{
                    selected.content_warning
                  }}
                </p>
                <p v-if="selected.content_source" class="review-note">
                  正文核对依据：<a
                    :href="selected.content_source.url"
                    target="_blank"
                    rel="noopener noreferrer"
                    >{{ selected.content_source.label }} ↗</a
                  >
                  · 印刷页{{ selected.content_source.pages }} <br />{{
                    selected.content_source.edition
                  }}
                </p>
                <p
                  v-if="selected.curriculum_warning"
                  class="curriculum-warning"
                  role="note"
                >
                  <strong>{{ selected.curriculum_warning_label || "年级归属待核实" }}</strong><br />{{
                    selected.curriculum_warning
                  }}
                  <a v-if="selected.curriculum_source_url" :href="selected.curriculum_source_url" target="_blank" rel="noopener noreferrer">查看教材修订来源 ↗</a>
                </p>
                <p>{{ selected.content_review === "partial_verified" ? "部分板块已核对。" : "讲解内容待校审。" }}</p>
                <button type="button" class="atlas-text-button" @click="locateSelected(); returnToCatalog(false)">定位到单元 →</button>
              </details>
              <p v-if="selected.performance_task_count" class="review-note">
                有 {{ selected.performance_task_count }} 项表现任务，由教师通过作业布置和反馈。
                <router-link
                  v-if="showMastery && selected.performance_progress"
                  :to="{ name: 'AssignmentResult', params: { id: selected.performance_progress.submission_id } }"
                >{{ performanceStatusLabels[selected.performance_progress.status] }} ↗</router-link>
                <router-link to="/student/assignments">查看我的作业 ↗</router-link>
              </p>
              <template v-if="showMastery && selected.mastery_status"
                ><h3>我的掌握情况</h3>
                <p>{{ masteryLabel(selected.mastery_status) }}</p>
                <small class="hint"
                  >未测表示尚无有效作答记录，不能据此判断是否学过。</small
                ></template
              >
              <h3>知识联系</h3>
              <template v-if="selectedRelations.length"
                ><div
                  v-for="r in selectedRelations"
                  :key="`${r.source}-${r.target}-${r.type}`"
                  class="relation-item"
                >
                  <button class="relation-link" @click="openRelated(r)">
                    {{ relationLabel(r) }} · {{ relatedName(r) }} →
                  </button>
                  <details class="relation-evidence">
                    <summary>为什么相连</summary>
                    <p>{{ r.evidence }}</p>
                  </details>
                </div></template
              >
              <p v-else class="hint">
                该知识点的前后联系正在核验，确认后在这里展示。
              </p>
              <h3>来源对应</h3>
              <template v-if="selected.source_refs.length"
                ><p
                  v-for="ref in selected.source_refs"
                  :key="ref.content_id"
                  class="source-ref"
                >
                  {{ ref.source_file.split("/").pop()
                  }}<small
                    >{{ ref.source_path
                    }}<br />同册同单元标题匹配，待内容复核</small
                  >
                </p></template
              >
              <p v-else class="hint">已有系统条目，原始资料定位待复核。</p>
              <p class="source-ref">
                内容标识：{{ selected.code || selected.id }}
              </p></template
            >
          </aside>
        </div>
      </template>
      </template>
    </template>
  </main>
</template>
<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from "vue";
import KnowledgeAtlasEdition from "@/components/knowledge/KnowledgeAtlasEdition.vue";
import KnowledgeAtlasQuestions from "@/components/knowledge/KnowledgeAtlasQuestions.vue";
import KnowledgeAtlasOverview from "@/components/knowledge/KnowledgeAtlasOverview.vue";
import { onBeforeRouteLeave, useRoute, useRouter } from "vue-router";
import {
  getKnowledgeAtlas,
  type AtlasEdition,
  type KnowledgeAtlasNode,
  type KnowledgeAtlasResponse,
} from "@/api/knowledgeAtlas";
import {
  atlasOverviewBands,
  bandsForStage,
  type AtlasStage,
} from "@/data/mathAtlasOverview";
const route = useRoute(),
  router = useRouter();
const subjects = [
  { id: "MA" as const, label: "数学" },
  { id: "ZH" as const, label: "语文" },
  { id: "EN" as const, label: "英语" },
];
const performanceStatusLabels = {
  submitted: "已提交",
  feedback_received: "已收到反馈",
  revision_submitted: "已提交再次练习",
  revision_reviewed: "再次练习已反馈",
};
const stageOptions = [
  { id: "primary" as const, label: "小学" },
  { id: "junior" as const, label: "初中" },
  { id: "senior" as const, label: "高中" },
];
const primaryHighlights = {
  MA: {
    bands: ["数与运算 · 长度 · 图形", "多位数乘除 · 面积 · 小数", "分数 · 比和百分数 · 立体图形"],
    grades: [
      "数的认识 · 加减法 · 认识图形",
      "表内乘除 · 长度单位 · 万以内的数",
      "多位数乘除 · 长方形面积",
      "运算律 · 小数的意义 · 三角形",
      "小数乘除 · 分数加减 · 多边形面积",
      "分数乘除 · 比和百分数 · 圆",
    ],
  },
  ZH: {
    bands: ["拼音 · 识字 · 阅读", "阅读理解 · 习作 · 表达", "阅读方法 · 习作 · 古诗文"],
    grades: [
      "拼音 · 认读汉字 · 朗读",
      "识写汉字 · 复述 · 写话",
      "借助语境理解词句 · 习作",
      "把握文章内容 · 批注 · 习作",
      "概括主要内容 · 说明文 · 古诗文",
      "阅读思考 · 有条理地表达 · 古诗文",
    ],
  },
};
const primaryGrades = [1, 2, 3, 4, 5, 6];
const juniorGrades = [7, 8, 9];
const juniorHighlights = {
  MA: ["有理数 · 整式 · 一元一次方程", "三角形 · 统计图 · 一次函数", "一元二次方程 · 圆 · 二次函数"],
  ZH: ["朗读 · 记叙文 · 古诗文", "新闻 · 散文 · 说明文", "诗歌鉴赏 · 议论文 · 文言文"],
};
function queryString(key: string) {
  const value = route.query[key];
  return typeof value === "string" ? value : "";
}
function initialViewMode(): "overview" | "catalog" {
  const view = queryString("view");
  if (view === "catalog" || view === "overview") return view;
  if (
    queryString("grade") ||
    queryString("edition") ||
    queryString("kp") ||
    queryString("q")
  )
    return "catalog";
  return "overview";
}
type AtlasSubject = (typeof subjects)[number]["id"];
const subject = ref<AtlasSubject>(subjects.find(item => item.id === queryString("subject"))?.id ?? "MA");
const bookSubject = computed(() => subject.value === "ZH" ? "ZH" : "MA");
const englishAudio = Object.fromEntries([
  "J-001", "J-002", "J-003", "J-004", "J-005", "J-031", "J-032", "J-033",
  "S-001", "S-002", "S-003", "S-004", "S-028", "S-029", "S-030", "S-031",
].map((item) => {
  const [stageCode, number] = item.split("-");
  const code = `EN-${stageCode}-CUR-${number}`;
  return [code, `/atlas-listening/${code.toLowerCase()}.m4a`];
}));
function englishNodes(strand: string) {
  return (data.value?.nodes ?? []).filter(node => node.unit === strand);
}
const stage = ref<"primary" | "junior" | "senior">(
  queryString("stage") === "junior" || queryString("stage") === "senior"
    ? (queryString("stage") as "junior" | "senior")
    : subject.value === "EN" ? "junior" : "primary",
);
const stageLabel = computed(() => stageOptions.find(option => option.id === stage.value)?.label || "小学");
const subjectLabel = computed(() => subjects.find(option => option.id === subject.value)?.label || "数学");
const viewMode = ref<"overview" | "catalog">(initialViewMode());
const showStageStrands = ref(false);
const overviewStrand = ref(queryString("overviewStrand"));
const overviewBand = ref(queryString("overviewBand"));
function initialGrade() {
  const value = Number(queryString("grade")) || 0;
  if (stage.value === "junior") return value >= 7 && value <= 9 ? value : 0;
  if (stage.value === "senior") return 0;
  return Math.min(6, Math.max(0, value));
}
const grade = ref(initialGrade());
const term = ref(
  ["上", "下"].includes(queryString("term")) ? queryString("term") : stage.value === "primary" && grade.value ? "上" : "",
);
const unit = ref(queryString("unit"));
const groupBy = ref(queryString("group") === "strand" ? "strand" : "unit");
const search = ref(queryString("q"));
const strandFilter = ref(queryString("strand"));
const selectedId = ref(queryString("kp"));
const editionId = ref(queryString("edition"));
const activeEdition = computed(() =>
  data.value?.editions?.find(
    (e) => e.id === editionId.value && e.status === "directory_available",
  ),
);
const versionPicker = ref<HTMLDetailsElement | null>(null);
const currentVolumeEditions = computed(() => {
  if (stage.value !== "primary" || search.value.trim()) return [];
  const currentGrade = activeEdition.value?.grade || grade.value;
  const currentTerm = activeEdition.value?.term || term.value;
  if (!currentGrade || !currentTerm) return [];
  return (data.value?.editions || []).filter((edition) =>
    edition.grade === currentGrade && edition.term === currentTerm &&
    edition.status === "directory_available",
  );
});
function chooseVolumeEdition(id: string) {
  const previous = activeEdition.value;
  if (previous?.grade) grade.value = previous.grade;
  if (previous?.term) term.value = previous.term;
  editionId.value = id;
  if (versionPicker.value) versionPicker.value.open = false;
}
watch([grade, term, selectedId, search], () => {
  if (versionPicker.value) versionPicker.value.open = false;
});
const showMastery = ref(stage.value === "primary" && queryString("mastery") === "1");
const loading = ref(false),
  error = ref(""),
  data = ref<KnowledgeAtlasResponse | null>(null);
const detailPanel = ref<HTMLElement | null>(null);
let generation = 0;
const allStrands = computed(() => [
  ...(data.value?.strands || []),
  { id: "unclassified", name: "待分类", description: "分类待校审" },
]);
const selected = computed(() =>
  data.value?.nodes.find((n) => n.id === selectedId.value),
);
const visibleNodes = computed(() => {
  const query = search.value.trim().toLowerCase();
  return (data.value?.nodes || []).filter((n) => {
    if (query)
      return (
        `${n.name} ${n.code || ""} ${n.description || ""}`
          .toLowerCase()
          .includes(query) &&
        (!strandFilter.value || n.strand === strandFilter.value)
      );
    return (
      n.grade === grade.value &&
      (!term.value || n.term === term.value) &&
      (!unit.value || n.unit === unit.value) &&
      (!strandFilter.value ||
        n.strand === strandFilter.value ||
        groupBy.value === "unit")
    );
  });
});
const groups = computed(() => {
  const entries = new Map<string, KnowledgeAtlasNode[]>();
  for (const n of visibleNodes.value) {
    const key =
      groupBy.value === "strand"
        ? n.strand
        : `${n.level || ""} · ${n.unit || "未分单元"}${n.unit_title ? " / " + n.unit_title : ""}`;
    const nodes = entries.get(key);
    if (nodes) nodes.push(n);
    else entries.set(key, [n]);
  }
  return [...entries].map(([key, nodes]) => ({
    key,
    name: groupBy.value === "strand"
      ? strandName(key)
      : (search.value.trim() ? `${nodes[0].level || ""} · ` : "") +
        (nodes[0].unit_title || nodes[0].unit || "未分单元"),
    nodes,
  }));
});
const groupKey = ref(queryString("section"));
const activeGroup = computed(() => {
  if (groupKey.value === "closed") return undefined;
  return groups.value.find(group => group.key === groupKey.value) || groups.value[0];
});
function toggleGroup(key: string) {
  groupKey.value = activeGroup.value?.key === key ? "closed" : key;
}
watch([grade, term, unit, groupBy, search, subject, stage], () => {
  groupKey.value = "";
});
const selectedRelations = computed(
  () =>
    data.value?.edges.filter(
      (e) => e.source === selectedId.value || e.target === selectedId.value,
    ) || [],
);
function gradeNodes(g: number) {
  return data.value?.nodes.filter((n) => n.grade === g) || [];
}
const primaryBands = bandsForStage("primary");
const primaryTerms = ["上", "下"] as const;
function openPrimaryGrade(g: number) {
  viewMode.value = "catalog";
  focusGrade(g);
  term.value = gradeNodes(g).some(node => node.term === "上") ? "上" : "下";
  groupBy.value = "unit";
  groupKey.value = "";
}
const juniorGrade = computed(() => activeEdition.value?.grade || grade.value);
const juniorTerm = computed(() => activeEdition.value?.term || term.value || "上");
const seniorModules = computed(() => {
  const editions = data.value?.editions || [];
  return [
    { label: "必修", editions: editions.filter(edition => !edition.module?.startsWith("选择性必修")) },
    { label: "选择性必修", editions: editions.filter(edition => edition.module?.startsWith("选择性必修")) },
  ].filter(group => group.editions.length);
});
function editionHighlights(edition: AtlasEdition) {
  const chapterTitles = edition.entries.filter(entry => entry.kind === "chapter");
  const entries = chapterTitles.length ? chapterTitles : edition.entries;
  return entries.slice(0, 2).map(entry => entry.title.replace(/^第[一二三四五六七八九十\d]+章\s*/, "")).join(" · ");
}
function juniorEdition(g: number, volume: string) {
  return data.value?.editions.find(edition => edition.grade === g && edition.term === volume);
}
const juniorVolumeStatus = computed(() =>
  juniorEdition(juniorGrade.value, juniorTerm.value) ? "本册目录正在核验。" : "本册暂未收录教材目录。",
);
function openJuniorVolume(volume: typeof primaryTerms[number]) {
  const g = juniorGrade.value;
  focusGrade(g);
  term.value = volume;
  const edition = juniorEdition(g, volume);
  editionId.value = edition?.status === "directory_available" ? edition.id : "";
}
function openJuniorGrade(g: number) {
  viewMode.value = "catalog";
  focusGrade(g);
  editionId.value = "";
  openJuniorVolume("上");
}
const isCandidateCurriculum = computed(() => {
  const profile = data.value?.curriculum_profile as
    | (Record<string, unknown> & { note?: string; status?: string; candidate_banner?: string })
    | null
    | undefined;
  if (!profile) return false;
  if (profile.status === "candidate_provisional") return true;
  const banner = String(profile.candidate_banner || "");
  const note = String(profile.note || "");
  return (
    banner.includes("南京候选，待市教育局选用公示") ||
    note.includes("南京候选，待市教育局选用公示")
  );
});

const showCatalog = computed(
  () => viewMode.value === "catalog" || !!search.value.trim(),
);
function onOverviewSelect(payload: { strandId: string; bandId: string }) {
  overviewStrand.value = payload.strandId;
  overviewBand.value = payload.bandId;
}
async function openFromOverview(payload: {
  strandId?: string;
  bandId: string;
  stage: AtlasStage;
  grade: number;
}) {
  viewMode.value = "catalog";
  stage.value = payload.stage;
  grade.value = payload.grade;
  term.value = payload.stage === "primary" && payload.grade ? "上" : "";
  unit.value = "";
  search.value = "";
  selectedId.value = "";
  editionId.value = "";
  groupBy.value = "strand";
  strandFilter.value = payload.strandId || "";
  overviewStrand.value = payload.strandId || overviewStrand.value;
  overviewBand.value = payload.bandId;
  // grade/term watch clears groupKey on next flush — restore after
  await nextTick();
  groupKey.value = payload.strandId || "";
  if (payload.stage === "junior" && payload.grade) openJuniorGrade(payload.grade);
  showStageStrands.value = false;
}
function backToOverview() {
  viewMode.value = "overview";
  showStageStrands.value = false;
  reset();
  editionId.value = "";
  groupKey.value = "";
}
function openModule(id: string) {
  viewMode.value = "catalog";
  editionId.value = id;
}
function resourceLink() {
  return {
    path: `/explanations/${selected.value?.explanation_id}`,
    query: { returnTo: route.fullPath },
  };
}
function gradeName(g: number) {
  return "一二三四五六七八九"[g - 1] || "";
}
function strandName(id: string) {
  return allStrands.value.find((s) => s.id === id)?.name || "待分类";
}
function masteryLabel(s: string) {
  return (
    (
      {
        mastered: "已掌握",
        false_mastery: "需核实掌握",
        fuzzy: "仍需巩固",
        blank: "测评显示薄弱",
        untested: "未测",
      } as Record<string, string>
    )[s] || "状态待核实"
  );
}
function relationLabel(relation: KnowledgeAtlasResponse["edges"][number]) {
  const s = relation.type;
  const outgoing = relation.source === selectedId.value;
  if (s === "supports") return outgoing ? "可以支撑" : "支撑我的知识";
  if (s === "prerequisite") return outgoing ? "后续需要它的知识" : "需要先掌握";
  if (s === "progression") return outgoing ? "后续递进练习" : "前序方法基础";
  return (
    (
      {
        prerequisite: "必要基础",
        progression: "学习递进",
        supports: "能力支撑",
        contrast: "易混辨析",
      } as Record<string, string>
    )[s] || "相关知识"
  );
}
function relatedName(r: KnowledgeAtlasResponse["edges"][number]) {
  return (
    data.value?.nodes.find(
      (n) => n.id === (r.source === selectedId.value ? r.target : r.source),
    )?.name || ""
  );
}
function openRelated(r: KnowledgeAtlasResponse["edges"][number]) {
  const n = data.value?.nodes.find(
    (n) => n.id === (r.source === selectedId.value ? r.target : r.source),
  );
  if (n) {
    selectedId.value = n.id;
    locateSelected();
  }
}
let catalogScrollTop = 0;
function selectNode(node: KnowledgeAtlasNode) {
  catalogScrollTop = atlasScroller().scrollTop;
  selectedId.value = node.id;
  void nextTick(() => detailPanel.value?.focus({ preventScroll: true }));
}
async function returnToCatalog(restorePosition = true) {
  selectedId.value = "";
  await nextTick();
  atlasScroller().scrollTo({ top: restorePosition ? catalogScrollTop : 0, behavior: "instant" });
}
function reset() {
  grade.value = 0;
  term.value = "";
  unit.value = "";
  search.value = "";
  strandFilter.value = "";
  selectedId.value = "";
}
function focusGrade(g: number) {
  grade.value = g;
  term.value = "";
  unit.value = "";
  search.value = "";
  strandFilter.value = "";
  selectedId.value = "";
}
function chooseScope(nextSubject: AtlasSubject, nextStage: AtlasStage) {
  switchSubject(nextSubject);
  switchStage(nextSubject === "EN" && nextStage === "primary" ? "junior" : nextStage);
  const picker = libraryRoot.value?.querySelector<HTMLDetailsElement>(".scope-picker");
  if (picker) picker.open = false;
}
function switchSubject(s: AtlasSubject) {
  subject.value = s;
  showStageStrands.value = false;
  editionId.value = "";
  reset();
  viewMode.value = "overview";
  overviewStrand.value = "";
  overviewBand.value = "";
  groupKey.value = "";
}
function switchStage(next: "primary" | "junior" | "senior") {
  stage.value = next;
  showStageStrands.value = false;
  viewMode.value = "overview";
  showMastery.value = false;
  editionId.value = "";
  reset();
  groupKey.value = "";
  if (viewMode.value === "overview") {
    const bands = atlasOverviewBands.filter((b) => b.stage === next);
    if (!bands.some((b) => b.id === overviewBand.value)) {
      overviewBand.value = bands[0]?.id || "";
    }
  }
}
function locateSelected() {
  if (!selected.value) return;
  grade.value = selected.value.grade || 0;
  term.value = selected.value.term || "";
  unit.value = selected.value.unit || "";
  groupBy.value = "unit";
  search.value = "";
  strandFilter.value = "";
}
async function load() {
  const token = ++generation;
  loading.value = true;
  error.value = "";
  try {
    const result = await getKnowledgeAtlas(
      subject.value,
      stage.value === "primary" && showMastery.value,
      stage.value,
    );
    if (token !== generation) return;
    data.value = result;
    if (
      selectedId.value &&
      !result.nodes.some((n) => n.id === selectedId.value)
    )
      selectedId.value = "";
    if (
      strandFilter.value &&
      !allStrands.value.some((s) => s.id === strandFilter.value)
    )
      strandFilter.value = "";
    // Dirty ?edition= to D / unknown: clear and fall back to total catalog.
    if (editionId.value) {
      const match = result.editions?.find((e) => e.id === editionId.value);
      if (!match || match.status !== "directory_available") editionId.value = "";
    }
    if (stage.value === "junior" && grade.value && !editionId.value) {
      const volume = juniorTerm.value === "下" ? "下" : "上";
      const edition = juniorEdition(grade.value, volume);
      if (edition?.status === "directory_available") {
        term.value = volume;
        editionId.value = edition.id;
      }
    }
  } catch {
    if (token === generation) {
      data.value = null;
      error.value = "知识目录加载失败，请重试。";
    }
  } finally {
    if (token === generation) loading.value = false;
  }
}
watch([subject, showMastery, stage], load);
watch([grade, term, unit, groupBy, search, strandFilter], () => {
  if (
    data.value &&
    selectedId.value &&
    !visibleNodes.value.some((n) => n.id === selectedId.value)
  )
    selectedId.value = "";
});
watch(
  [
    subject,
    stage,
    grade,
    term,
    unit,
    groupBy,
    groupKey,
    search,
    strandFilter,
    selectedId,
    showMastery,
    editionId,
    viewMode,
    overviewStrand,
    overviewBand,
  ],
  () => {
    void router.replace({
      query: {
        subject: subject.value,
        stage: stage.value,
        view: viewMode.value,
        ...(editionId.value
          ? {
              edition: editionId.value,
              ...(editionId.value === route.query.edition && typeof route.query.entry === "string"
                ? { entry: route.query.entry }
                : {}),
              ...(editionId.value === route.query.edition && typeof route.query.chapter === "string"
                ? { chapter: route.query.chapter }
                : {}),
            }
          : {}),
        ...(grade.value ? { grade: String(grade.value) } : {}),
        ...(term.value ? { term: term.value } : {}),
        ...(unit.value ? { unit: unit.value } : {}),
        group: groupBy.value,
        ...(groupKey.value ? { section: groupKey.value } : {}),
        ...(search.value ? { q: search.value } : {}),
        ...(strandFilter.value ? { strand: strandFilter.value } : {}),
        ...(selectedId.value ? { kp: selectedId.value } : {}),
        ...(showMastery.value ? { mastery: "1" } : {}),
        ...(overviewStrand.value
          ? { overviewStrand: overviewStrand.value }
          : {}),
        ...(overviewBand.value ? { overviewBand: overviewBand.value } : {}),
      },
    });
  },
);
const libraryRoot = ref<HTMLElement | null>(null);
function atlasScroller(): HTMLElement {
  let parent = libraryRoot.value?.parentElement;
  while (parent) {
    if (/(auto|scroll)/.test(getComputedStyle(parent).overflowY)) return parent;
    parent = parent.parentElement;
  }
  return document.scrollingElement as HTMLElement;
}
watch([grade, term, selectedId, editionId], () => {
  atlasScroller().scrollTo({ top: 0, behavior: "instant" });
}, { flush: "post" });
onBeforeRouteLeave(() => {
  sessionStorage.setItem(
    `atlas-scroll:${route.fullPath}`,
    String(atlasScroller().scrollTop),
  );
});
onMounted(async () => {
  await load();
  await nextTick();
  atlasScroller().scrollTo({
    top: Number(sessionStorage.getItem(`atlas-scroll:${route.fullPath}`)) || 0,
    behavior: "instant",
  });
});
</script>
<style scoped>
.library {
  --ink: #203b39;
  --accent: #146c60;
  --line: #dce3dc;
  background: #f7f8f3;
  color: var(--ink);
  padding: 28px clamp(16px, 3vw, 42px);
  min-height: 80vh;
  font-family: "PingFang SC", "Microsoft YaHei", sans-serif;
}
.library * {
  box-sizing: border-box;
}
.library button,
.library input,
.library select {
  font: inherit;
}
.library button {
  cursor: pointer;
}
.library button:focus-visible,
.library a:focus-visible,
.library input:focus-visible,
.library select:focus-visible {
  outline: 3px solid #b77d45;
  outline-offset: 3px;
}
.library a {
  color: var(--accent);
  text-decoration: none;
}
.view-switch {
  display: flex;
  align-items: center;
  gap: 8px 12px;
  margin: 8px 0 10px;
  font-size: 13px;
  color: #5d6d61;
  flex-wrap: wrap;
}
.eyebrow {
  font-size: 10px;
  letter-spacing: 1.5px;
  color: #718174;
}
.hero h1 {
  font-family: "Songti SC", "STSong", serif;
  font-weight: 600;
  font-size: 30px;
  letter-spacing: 1px;
  margin: 14px 0;
}
.toolbar {
  border-block: 1px solid var(--line);
  padding: 8px 0;
  display: flex;
  gap: 10px;
  align-items: center;
  flex-wrap: wrap;
}
.subjects {
  display: flex;
  gap: 6px;
}
.subjects button {
  border: 1px solid var(--line);
  padding: 7px 12px;
  color: var(--ink);
  background: #fff;
  border-radius: 4px;
}
.subjects button[aria-pressed="true"] {
  background: var(--ink);
  color: #fff;
}


.mastery-switch {
  font-size: 12px;
  display: flex;
  gap: 8px;
  align-items: center;
}






.review-note {
  font-size: 11px;
  line-height: 1.8;
  color: #8a6b43;
  padding: 12px 0;
}
.breadcrumbs {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  flex-wrap: wrap;
  margin: 12px 0 20px;
}
.breadcrumbs button {
  border: 0;
  background: transparent;
  color: var(--accent);
  padding: 3px;
}
.grade-map {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 28px;
}
.grade-map button {
  text-align: left;
  background: transparent;
  border: 1px solid var(--line);
  border-radius: 5px;
  padding: 16px 12px;
  color: var(--ink);
}
.grade-map button[aria-pressed="true"] {
  background: #e4eee7;
  border-color: var(--accent);
}
.grade-map button:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.grade-map small {
  display: block;
  font-size: 8px;
  color: #8c988c;
  letter-spacing: 1px;
}
.grade-map strong {
  display: block;
  font-family: "Songti SC", "STSong", serif;
  font-size: 21px;
  margin: 12px 0;
}
.grade-map span {
  display: block;
  font-size: 10px;
  color: #718174;
}
.grade-map i {
  display: block;
  font-size: 11px;
  color: var(--accent);
  font-style: normal;
  margin-top: 14px;
}
.body-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 290px;
  gap: 22px;
  align-items: start;
}
.catalog {
  background: #fff;
  border: 1px solid var(--line);
  padding: 24px;
  border-radius: 6px;
  min-width: 0;
}
.catalog-header {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: start;
}
.catalog-header h2 {
  font-family: "Songti SC", "STSong", serif;
  font-size: 23px;
  margin: 12px 0 24px;
}
.count {
  font-size: 10px;
  color: #7d897d;
  white-space: nowrap;
}
.term-nav,
.group-tabs {
  display: flex;
  gap: 5px;
  flex-wrap: wrap;
}
.term-nav {
  margin-bottom: 18px;
}
.term-nav button,
.group-tabs button {
  border: 1px solid var(--line);
  background: #fff;
  border-radius: 4px;
  color: #748273;
  font-size: 12px;
  padding: 8px 12px;
}
.term-nav button[aria-pressed="true"],
.group-tabs button[aria-pressed="true"] {
  color: var(--accent);
  background: #eaf1eb;
  border-color: #b7d0be;
}
.view-controls {
  display: flex;
  gap: 12px;
  justify-content: space-between;
  align-items: center;
  border-top: 1px solid var(--line);
  padding: 18px 0;
  flex-wrap: wrap;
}
.view-controls label,
.strand-filter {
  font-size: 12px;
  color: #6d7d70;
  display: flex;
  gap: 10px;
  align-items: center;
}
.library select {
  padding: 7px;
  border: 1px solid var(--line);
  background: #fff;
  border-radius: 4px;
  color: var(--ink);
  max-width: 100%;
}
.hint {
  font-size: 11px !important;
  color: #7d897d !important;
  line-height: 1.9;
}
.strand-overview {
  width: 100%;
  border: 0;
  border-top: 1px solid var(--line);
  background: transparent;
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 15px;
  padding: 23px 0;
  color: var(--ink);
  text-align: left;
}
.strand-overview strong {
  font-size: 15px;
  display: block;
}
.strand-overview small {
  font-size: 11px;
  color: #7d897d;
  display: block;
  margin-top: 8px;
  line-height: 1.7;
}
.strand-overview b {
  font-size: 19px;
  font-weight: 400;
}
.strand-overview i {
  color: var(--accent);
  font-style: normal;
  margin-left: 12px;
}
.node-group {
  margin-top: 10px;
  border: 1px solid var(--line);
  border-radius: 6px;
  overflow: hidden;
}
.node-group summary {
  cursor: pointer;
  padding: 12px 14px;
  background: #f0f4ec;
  font-weight: 600;
}
.node-group summary span {
  margin-left: 8px;
  font-size: 12px;
  font-weight: 400;
}
.node-group > .node-grid,
.node-group > .edition-items {
  padding: 12px;
}
.node-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 10px;
}
.knowledge-node {
  border: 1px solid var(--line);
  background: #fafbf7;
  text-align: left;
  border-radius: 5px;
  padding: 16px;
  min-height: 115px;
  color: var(--ink);
}
.knowledge-node.selected {
  border-color: var(--accent);
  background: #e6f0e8;
}
.knowledge-node.related:not(.selected) {
  border-style: dashed;
  border-color: var(--accent);
}
.knowledge-node small {
  font-size: 10px;
  color: #859182;
}
.knowledge-node strong {
  display: block;
  font-size: 13px;
  line-height: 1.8;
  margin: 9px 0;
  overflow-wrap: anywhere;
}
.node-status {
  font-size: 10px;
  color: #6d826f;
}
.curriculum-flag {
  display: block;
  font-size: 10px;
  color: #8b632e;
  margin-top: 8px;
}
.detail .curriculum-warning {
  background: #faf2e5;
  color: #805b2e;
  padding: 12px;
  font-size: 11px;
  line-height: 1.9;
}
.mastery-label {
  display: block;
  font-size: 10px;
  color: var(--accent);
  margin-top: 8px;
}
.detail {
  background: #fff;
  border: 1px solid var(--line);
  border-top: 3px solid var(--accent);
  border-radius: 5px;
  padding: 22px;
  position: sticky;
  top: 18px;
  overflow-wrap: anywhere;
  scroll-margin-top: 20px;
}
.detail h2 {
  font-family: "Songti SC", "STSong", serif;
  font-size: 24px;
  line-height: 1.6;
  margin: 13px 0;
}
.tags {
  display: flex;
  gap: 7px;
  flex-wrap: wrap;
}
.tags span {
  font-size: 10px;
  padding: 4px 7px;
  background: #eef3ec;
  color: #6c7d68;
}
.detail h3 {
  font-size: 12px;
  margin: 24px 0 10px;
}
.detail p,
.detail li {
  font-size: 12px;
  line-height: 1.9;
  color: #5c7060;
}
.detail .description {
  margin-top: 18px;
}
.detail ol {
  padding-left: 20px;
  line-height: 2;
}
.actions {
  display: grid;
  gap: 9px;
  margin-top: 15px;
}
.actions a,
.actions button {
  border: 1px solid var(--line);
  border-radius: 4px;
  padding: 11px;
  background: transparent;
  color: var(--accent);
  font-size: 12px;
  text-align: left;
}
.actions a:first-child {
  background: var(--accent);
  color: #fff;
  border-color: var(--accent);
}
.source-ref {
  font-size: 10px !important;
  color: #879180 !important;
}
.source-ref small {
  display: block;
  font-size: 10px;
}
.relation-link {
  background: transparent;
  color: var(--accent);
  font-size: 12px;
  border: 0;
  padding: 10px 0;
  display: block;
  text-align: left;
}
.relation-item + .relation-item {
  margin-top: 12px;
  border-top: 1px solid var(--line);
}
.relation-evidence {
  color: #6d7d70;
  font-size: 12px;
  line-height: 1.8;
}
.relation-evidence summary {
  cursor: pointer;
}
.relation-evidence p {
  margin: 8px 0;
}
.notice {
  padding: 30px 12px;
  font-size: 13px;
  color: #6c7d68;
  line-height: 1.9;
}
.notice button {
  border: 1px solid var(--line);
  padding: 10px 20px;
  color: var(--accent);
  background: #fff;
  border-radius: 4px;
}
@media (max-width: 1100px) {
  .body-grid {
    grid-template-columns: minmax(0, 1fr) 260px;
  }
  .grade-map strong {
    font-size: 18px;
  }
  .catalog {
    padding: 18px;
  }
}
@media (max-width: 900px) {
  .body-grid {
    grid-template-columns: 1fr;
  }
  .detail {
    position: static;
  }
  .grade-map {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .hero h1 {
    font-size: 25px;
  }

  .toolbar {
    gap: 8px;
  }
  .mastery-switch {
    width: 100%;
  }
  .node-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .knowledge-node {
    padding: 12px;
  }
  .catalog-header {
    flex-wrap: wrap;
  }
  .count {
    margin-bottom: 16px;
  }
  .library {
    overflow-wrap: anywhere;
  }
}
.standard-bridge {
  margin: 20px 0;
  padding: 20px;
  border: 1px solid var(--line);
  border-radius: 4px;
}
.standard-bridge summary {
  cursor: pointer;
  color: var(--accent);
  line-height: 1.8;
}
.standard-bridge summary span {
  display: inline-block;
  margin-left: 12px;
  font-size: 12px;
  color: #6d7d70;
}
.bridge-topics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 250px), 1fr));
  gap: 20px;
  margin-top: 20px;
}
.bridge-topics article {
  border-top: 2px solid var(--accent);
  padding-top: 12px;
  font-size: 13px;
  line-height: 1.9;
}
.bridge-topics h3 {
  font-size: 16px;
  font-weight: 500;
}
.bridge-next {
  color: #6d7d70;
}
.bridge-topics a {
  color: var(--accent);
  font-size: 12px;
}
@media (max-width: 520px) {
  .grade-map {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .node-grid {
    grid-template-columns: 1fr;
  }
}
@media (prefers-reduced-motion: reduce) {
  * {
    scroll-behavior: auto !important;
  }
}
.body-grid.layered-grid {
  grid-template-columns: minmax(0, 1fr);
}
.layer-back {
  display: block;
  margin-bottom: 12px;
  padding: 8px 12px;
}
.node-group h3 {
  margin: 12px;
}
.primary-library {
  --ink: #152645;
  --accent: #2354c6;
  --line: #dae2ed;
  padding-block: 10px 18px;
  background: #fff;
}
.primary-library .toolbar { position: relative; gap: 12px; padding: 4px 0 8px; border-top: 0; }
.scope-picker { position: relative; flex-shrink: 0; font-weight: 700; }
.scope-picker summary { cursor: pointer; padding-block: 8px; }
.scope-options {
  position: absolute; z-index: 6; top: 100%; inset-inline-start: 0;
  display: grid; min-width: 9rem; padding: 6px; background: #fff;
  border: 1px solid var(--line); box-shadow: 0 6px 20px #2439551a; border-radius: 8px;
}
.scope-options button { border: 0; padding: 8px; color: inherit; background: #fff; text-align: left; }
.scope-options button[aria-pressed="true"] { color: var(--accent); background: #edf4ff; }
.primary-overview { max-width: 720px; }
.primary-overview h1, .catalog-title { margin: 10px 0; font-size: clamp(21px, 5vw, 29px); line-height: 1.25; }
.primary-band { margin-block: 8px 12px; border-top: 1px solid var(--line); }
.primary-band h2, .grade-row {
  display: grid; grid-template-columns: auto minmax(0, 1fr) auto; align-items: center;
  gap: 8px; margin: 0; min-height: 40px; border-bottom: 1px solid var(--line); text-align: left;
}
.primary-band h2 { font-size: 15px; }
.primary-band h2 span, .grade-row > span:not(.row-arrow) { color: #354861; font-size: 13px; font-weight: 400; line-height: 1.35; }
.grade-row { padding: 4px 0; width: 100%; border-width: 0 0 1px; background: #fff; color: inherit; }
.grade-row strong { font-size: 14px; white-space: nowrap; }
.grade-row:disabled { cursor: default; opacity: .68; }
.grade-row:not(:disabled):hover, .primary-library .knowledge-node:hover { background: #edf4ff; }
.row-arrow { color: var(--accent); font-size: 20px; line-height: 1; }
.atlas-text-button { border: 0; padding: 8px 0; color: var(--accent); background: transparent; text-align: left; }
.primary-library .view-switch { margin: 0 0 4px; }
.catalog-controls { display: flex; gap: 10px; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.catalog-controls .term-nav { margin: 0; gap: 6px; }
.catalog-controls .term-nav button { border-radius: 20px; padding: 4px 14px; min-height: 34px; }
.unit-list { border-top: 1px solid var(--line); }
.unit-list:last-child { border-bottom: 1px solid var(--line); }
.unit-list h2 { margin: 0; font-size: 15px; }
.unit-toggle, .primary-library .knowledge-node {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  width: 100%; background: #fff; border: 0; border-radius: 0; color: inherit;
  text-align: left; min-height: 42px; padding: 8px 6px; box-shadow: none;
}
.unit-toggle { font-weight: 700; }
.unit-list .knowledge-node { border-top: 1px solid var(--line); padding-inline-start: 16px; }
.unit-list .knowledge-node strong { margin: 0; font-size: 14px; font-weight: 500; margin-inline-end: auto; }
.primary-library .catalog, .primary-library .detail { background: #fff; border: 0; padding: 0; }
.primary-library .detail :deep(.atlas-questions) { margin-block: 10px 16px; }
.primary-library .detail .description { margin-block: 6px 10px; color: #354861; }
.primary-library .detail-back { display: block; }
.point-meta { margin-block: 12px; font-size: 13px; color: #354861; }
.point-meta summary { cursor: pointer; }
@media (max-width: 480px) {
  .primary-library { padding-inline: 14px; }
  .primary-library .search-input { flex-basis: 110px; }
}
.hero { background: none; border: 0; padding: 0; margin: 0 0 10px; }
.search-input { flex: 1 1 170px; width: 100%; min-width: 0; box-sizing: border-box; min-height: 36px; padding: 6px 10px; border: 1px solid #c9d7e7; border-radius: 8px; color: inherit; font: inherit; }
.view-switch .layer-back { margin: 0; }
.catalog-menu { position: relative; color: #30476d; font-size: 13px; }
.catalog-menu summary { cursor: pointer; padding: 7px 10px; border: 1px solid #c9d7e7; border-radius: 8px; background: #fff; }
.catalog-menu-body { position: absolute; z-index: 5; inset-inline-start: 0; top: calc(100% + 5px); display: grid; gap: 8px; width: max-content; max-width: min(360px, calc(100vw - 36px)); max-height: 55vh; overflow: auto; background: #fff; border: 1px solid #c9d7e7; border-radius: 10px; padding: 10px; box-shadow: 0 6px 20px #2439551a; }
.catalog-menu:last-child .catalog-menu-body { width: min(285px, calc(100vw - 36px)); }
.catalog-menu-body > p { margin: 0; line-height: 1.5; }
.catalog-menu-body > button { padding: 8px 10px; color: inherit; font: inherit; background: #f5f8fc; border: 1px solid transparent; border-radius: 6px; text-align: left; cursor: pointer; }
.catalog-menu-body > button[aria-pressed="true"] { border-color: #a9bce7; background: #edf3ff; font-weight: 700; }
@media (max-width: 600px) {
  .catalog-menu { position: static; }
  .view-switch { position: relative; }
  .catalog-menu .catalog-menu-body, .catalog-menu:last-child .catalog-menu-body { inset-inline: 0; width: auto; min-width: 0; max-width: none; }
}
</style>
