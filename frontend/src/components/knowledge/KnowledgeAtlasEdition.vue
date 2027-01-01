<template>
  <section class="edition-directory" :class="{ 'compact-edition': compact }" aria-label="按版次核对的教材目录">
    <header v-if="!compact || (!hideVolumeHeading && !selected)" class="edition-intro">
      <div>
        <span v-if="!compact" class="edition-kicker">教材版次 / {{ volumeLabel }}</span>
        <h2>{{ compact ? volumeLabel : edition.label }}</h2>
      </div>
    </header>
    <details v-if="!compact || !selected" :key="selected?.id || edition.id" class="edition-meta">
      <summary>目录依据与收录说明</summary>
      <p v-if="edition.version_note">{{ edition.version_note }}</p>
      <a
        v-if="edition.source_url"
        :href="edition.source_url"
        target="_blank"
        rel="noopener noreferrer"
        >{{ edition.directory_scope === "provisional_lesson_catalog" ? "查看候选目录依据" : "查看目录依据" }} ↗</a
      >
      <p v-if="isUnitOutline" class="edition-framework-hint" role="note">
        本册可浏览单元、活动和复习位置。标为“出版社试读”的课题已核对公开教材页。
      </p>
      <p v-if="isUnitOutline" class="edition-status">
        {{ edition.entries.filter(entry => !entry.preview).length }} 个单元框架目录项。
        <template v-if="edition.entries.some(entry => entry.preview)">
          已核对 {{ edition.entries.filter(entry => entry.preview).length }} 个试读课题。
        </template>
      </p>
      <p v-else-if="isUnitDirectory" class="edition-status">
        {{ edition.entries.length }}
        个单元目录项。课题映射与正文比对仍在进行；相关资源不代表单元已学完。
        <a
          v-if="edition.source_image_url"
          :href="edition.source_image_url"
          target="_blank"
          rel="noopener noreferrer"
          >查看目录原图 ↗</a
        >
      </p>
      <p v-else-if="edition.directory_scope === 'provisional_lesson_catalog'" class="edition-status">
        {{ edition.entries.length }} 个候选条目，等待教材原书核验。
      </p>
      <p v-else-if="edition.directory_scope === 'partial_lesson_catalog'" class="edition-status">
        已核对 {{ edition.entries.length }} 个目录条目。
      </p>
      <p v-else-if="isStageCatalog" class="edition-status">
        {{ edition.entries.length }} 个目录条目。
        <template v-if="boundCount">
          {{ boundCount }} {{ edition.subject === "ZH" ? "个条目" : "个课题" }}已对应知识点
          <template v-if="readableBoundCount"
            >，其中 {{ readableBoundCount }} 个条目可阅读讲解
            {{ practiceBoundCount ? `，${practiceBoundCount} 个条目有基础练习` : "" }}</template
          >
          <template v-else>，讲解待编写</template>
          ；不显示掌握率。
        </template>
        <template v-else>这一册还没有知识点，不显示掌握率。</template>
      </p>
      <p v-else class="edition-status">
        {{ edition.entries.length }} 个目录条目 · {{ boundCount }} 个已对应旧条目
        ·
        {{ edition.entries.length - boundCount }}
        个待独立绑定。<span v-if="supplementCount"
          >其中 {{ supplementCount }} 项已提供自编方法补充。</span
        >目录核对与正文校审分别进行。
      </p>
    </details>
    <div ref="directory" class="edition-layout" tabindex="-1">
      <div v-if="compact && !selected" class="compact-edition-list">
        <p v-if="!groups.length" class="edition-hint">没有匹配的目录条目。</p>
        <section v-for="(group, index) in groups" :key="group.unit" class="compact-unit">
          <h3>
            <button type="button" class="compact-unit-toggle" :aria-controls="`edition-unit-${index}`"
              :aria-expanded="!!search.trim() || chapter === group.unit" :disabled="!!search.trim()"
              @click="toggleChapter(group.unit)">
              {{ compactUnitTitle(group) }}
              <span aria-hidden="true">{{ chapter === group.unit ? "⌃" : "⌄" }}</span>
            </button>
          </h3>
          <div v-if="search.trim() || chapter === group.unit" :id="`edition-unit-${index}`">
            <button v-for="entry in group.entries" :key="entry.id" type="button" class="compact-entry"
              @click="choose(entry)">
              {{ entry.title }} <span aria-hidden="true">›</span>
            </button>
          </div>
        </section>
      </div>
      <div v-else-if="!selected">
        <button v-if="chapter" class="layer-link" @click="navigate()">
          ← 返回单元目录
        </button>
        <template v-if="!chapter && !search.trim()">
          <button v-for="group in groups" :key="group.unit" class="layer-link"
            @click="navigate(group.unit)">
            {{ group.unit }} · {{ group.entries.length }} 项 →
          </button>
        </template>
        <template v-else>
        <p v-if="!groups.length" class="edition-hint">
          没有匹配的目录条目，请调整搜索词。
        </p>
        <section
          v-for="group in chapter ? groups.filter(group => group.unit === chapter) : groups"
          :key="group.unit"
          class="edition-unit"
        >
          <h3>
            {{ group.unit }} <span>{{ group.entries.length }} 项</span>
          </h3>
          <div class="edition-items">
            <button
              v-for="entry in group.entries"
              :key="entry.id"
              @click="choose(entry)"
            >
              <small
                >{{ kindName(entry.kind)
                }}{{ entry.section_code || entry.lesson_number ? ` ${entry.section_code || entry.lesson_number}` : ""
                }}{{ entry.page ? ` · 教材第 ${entry.page} 页` : "" }}</small
              ><strong>{{
                isStageCatalog
                  ? pointLabel(entry)
                  : entry.title
              }}</strong
              ><span>{{
                isStageCatalog
                  ? stageEntryStatus(entry)
                  : entry.preview
                  ? "出版社试读 · 已核对"
                  : isUnitOutline
                  ? "单元框架 · 逐课内容待建设"
                  : isUnitDirectory
                    ? "单元目录 · 课题映射待比对"
                    : entry.knowledge_point_id
                      ? "已对应旧条目 · 待比对正文"
                      : hasMethodSupplement(entry)
                        ? "已补方法 · 整课待完善"
                        : "待独立绑定 / 补充"
              }}</span>
            </button>
          </div>
        </section>
        </template>
      </div>
      <aside
        v-if="selected"
        ref="panel"
        tabindex="-1"
        aria-label="教材目录条目详情"
        class="edition-detail"
        aria-live="polite"
      >
        <button class="layer-link" @click="navigate(chapter || (search.trim() ? undefined : selected.unit))">← 返回条目列表</button>
        <template v-if="selected"
          ><span class="edition-kicker"
            >{{ selected.unit }} / {{ kindName(selected.kind)
            }}{{ selected.page ? ` · 教材第 ${selected.page} 页` : "" }}</span
          >
          <h2>{{ selected.title }}</h2>
          <ul v-if="selected.part_pages && Object.keys(selected.part_pages).length > 1">
            <li v-for="(page, title) in selected.part_pages" :key="title">
              {{ title }} · 教材第 {{ page }} 页
            </li>
          </ul>
          <ul v-else-if="selected.part_titles?.length">
            <li v-for="title in selected.part_titles" :key="title">{{ title }}</li>
          </ul>
          <p v-if="selected.source_url">
            <a :href="selected.source_url" target="_blank" rel="noopener noreferrer">查看教材目录原页 ↗</a>
          </p>
          <p class="edition-hint">
            当前查看的是明确版次的目录位置，不会改写原知识点或学习记录。
          </p>
          <section v-if="selected.preview">
            <h3>出版社试读</h3>
            <p>{{ selected.preview.scope }}</p>
            <a :href="selected.preview.source_url" target="_blank" rel="noopener noreferrer">查看教材第 {{ selected.page }} 页 ↗</a>
            <h3>随堂自查</h3>
            <p>{{ selected.preview.practice.prompt }}</p>
            <details>
              <summary>查看解答</summary>
              <p>{{ selected.preview.practice.answer }}</p>
            </details>
          </section>
          <template v-else-if="isStageCatalog && boundNode"
            ><h3>{{ boundNode.name }}</h3>
            <section v-if="boundNode.cross_stage_prerequisites?.length">
              <h4>先修知识</h4>
              <ul>
                <li v-for="item in boundNode.cross_stage_prerequisites" :key="item.explanation_id">
                  <router-link :to="{ path: `/explanations/${item.explanation_id}`, query: { returnTo: route.fullPath } }">
                    {{ item.level }} · {{ item.name }}
                  </router-link>
                  <p>{{ item.evidence }}</p>
                </li>
              </ul>
            </section>
            <section v-if="relatedLessons.length">
              <h4>知识联系</h4>
              <ul>
                <li v-for="{ edge, node, label } in relatedLessons" :key="`${node.id}-${edge.type}`">
                  <router-link :to="{ path: `/explanations/${node.explanation_id}`, query: { returnTo: route.fullPath } }">
                    {{ label }} · {{ node.name }}
                  </router-link>
                  <p>{{ edge.evidence }}</p>
                </li>
              </ul>
            </section>
            <template v-if="boundNode.explanation_id">
              <p class="edition-hint">
                这一课已有方法指引讲解
                {{
                  boundNode.practice_count
                    ? `和 ${boundNode.practice_count} 道基础练习`
                    : ""
                }}。基础选择题不等于朗读、写作或整本书测评；不显示掌握率开关。
              </p>
              <div class="edition-actions">
                <router-link :to="resource(false)">查看讲解 ↗</router-link>
                <router-link
                  v-if="boundNode.practice_count"
                  :to="resource(true)"
                  >相关练习 · {{ boundNode.practice_count }} 题 ↗</router-link
                >
              </div>
            </template>
            <template v-else>
              <p>待编写</p>
              <p class="edition-hint">
                这一课已对应新知识点。讲解和练习还没写，不显示掌握率。
              </p>
            </template></template
          ><template v-else-if="isStageCatalog && (selected.kind === 'text' || selected.kind === 'lesson')"
            ><h3>讲解和练习待接入</h3></template
          ><template v-else-if="isStageCatalog"
            ><h3>不建知识点</h3>
            <p class="edition-hint">
              写作、专题、整本书、古诗词附录和活动任务保持未绑定。
            </p></template
          ><template v-else-if="boundNode"
            ><h3>对应的历史内容</h3>
            <p>{{ boundNode.name }}</p>
            <small
              >原系统位置：{{ boundNode.level }} / {{ boundNode.unit }}</small
            >
            <p
              v-if="boundNode.unit !== selected.unit"
              class="edition-difference"
            >
              此条目的单元位置已按官方目录对照；旧系统位置不同，正文内容仍待逐项比对。
            </p>
            <p v-if="boundNode.content_warning" class="edition-difference">
              {{ boundNode.content_warning }}
            </p>
            <p v-if="boundNode.content_source" class="edition-hint">
              正文核对依据：<a
                :href="boundNode.content_source.url"
                target="_blank"
                rel="noopener noreferrer"
                >{{ boundNode.content_source.label }} ↗</a
              >
              · 印刷页{{ boundNode.content_source.pages }} <br />{{
                boundNode.content_source.edition
              }}
            </p>
            <div class="edition-actions">
              <router-link v-if="boundNode.explanation_id" :to="resource(false)"
                >查看已有讲解 ↗</router-link
              ><router-link
                v-if="boundNode.explanation_id && boundNode.practice_count"
                :to="resource(true)"
                >现有相关练习 · {{ boundNode.practice_count }} 题 ↗</router-link
              >
            </div>
            <p class="edition-hint">
              现有资源可用于复核，不因标题对应而自动判定其符合本版教材要求。
            </p></template
          ><template v-else
            ><h3>内容建设状态</h3>
            <p>
              {{
                isUnitOutline
                  ? "本项仅为单元框架位置，尚未建立完整逐课目录。下列相关资源仅供对照，不能据此判定单元内容齐全或已掌握。"
                  : isUnitDirectory
                    ? "本单元目录已收录，课题与正文映射仍在进行。下列相关资源仅供对照，不能据此判定单元内容齐全或已掌握。"
                    : candidateNodes.length
                      ? "已提供相关基础方法补充，教材整课仍未独立绑定。讲解和选择题不替代完整读写及口语实践。"
                      : "该目录条目尚未独立绑定。将先检查现有资料能否拆分复用，再补充讲解与练习。"
              }}
            </p></template
          >
          <section
            v-if="candidateNodes.length"
            class="candidate-resources"
            aria-label="相关资源与来源"
          >
            <h3>相关资源 · 分项核对</h3>
            <article v-for="item in candidateNodes" :key="item.node.id">
              <strong>{{ item.node.name }}</strong>
              <small class="edition-hint"
                >{{
                  item.node.curriculum?.includes("配套自编")
                    ? `${item.node.curriculum} · 位置`
                    : "历史位置"
                }}：{{ item.node.level }} / {{ item.node.unit }}</small
              >
              <p class="edition-hint">{{ item.scope_note }}</p>
              <p v-if="item.node.performance_task_count" class="edition-hint">
                教师可布置 {{ item.node.performance_task_count }} 项表现任务。
                <router-link
                  v-if="item.node.performance_progress"
                  :to="{ name: 'AssignmentResult', params: { id: item.node.performance_progress.submission_id } }"
                >查看我的提交与反馈 ↗</router-link>
              </p>
              <p v-if="item.node.content_warning" class="edition-difference">
                {{ item.node.content_warning }}
              </p>
              <p v-if="item.node.content_source" class="edition-hint">
                正文核对依据：<a
                  :href="item.node.content_source.url"
                  target="_blank"
                  rel="noopener noreferrer"
                  >{{ item.node.content_source.label }} ↗</a
                >
                · 印刷页{{ item.node.content_source.pages }} <br />{{
                  item.node.content_source.edition
                }}
              </p>
              <div class="edition-actions">
                <router-link
                  v-if="item.node.explanation_id"
                  :to="resourceFor(item.node, false)"
                  >已有讲解 ↗</router-link
                >
                <router-link
                  v-if="item.node.explanation_id && item.node.practice_count"
                  :to="resourceFor(item.node, true)"
                  >相关练习 · {{ item.node.practice_count }} 题 ↗</router-link
                >
              </div>
            </article>
          </section>
          <h3>追溯依据</h3>
          <p class="edition-hint">
            {{
              selected.preview
                ? "课名、起始页和教学内容取自江苏凤凰教育出版社公开的试读页。"
                : edition.source_scope ||
                  "目录条目与位置已核对，具体教学目标和正文适配另行校审。"
            }}
          </p>
          <KnowledgeAtlasQuestions
            v-if="boundNode"
            :key="boundNode.id"
            :point-id="boundNode.id"
            :point-name="boundNode.name"
          /></template
        >
      </aside>
    </div>
  </section>
</template>
<script setup lang="ts">
import KnowledgeAtlasQuestions from "@/components/knowledge/KnowledgeAtlasQuestions.vue";
import { computed, nextTick, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import type {
  AtlasEdition,
  AtlasEditionEntry,
  KnowledgeAtlasNode,
  KnowledgeAtlasResponse,
} from "@/api/knowledgeAtlas";
const props = defineProps<{
  edition: AtlasEdition;
  nodes: KnowledgeAtlasNode[];
  edges: KnowledgeAtlasResponse["edges"];
  search: string;
  compact?: boolean;
  hideVolumeHeading?: boolean;
}>();
const route = useRoute(),
  router = useRouter(),
  panel = ref<HTMLElement | null>(null);
const isStageCatalog = computed(
  () => props.edition.stage === "junior" || props.edition.stage === "senior",
);
const volumeLabel = computed(() => {
  if (props.edition.module) return props.edition.module;
  const grades = [
    "",
    "一",
    "二",
    "三",
    "四",
    "五",
    "六",
    "七",
    "八",
    "九",
    "高一",
    "高二",
    "高三",
  ];
  const grade = props.edition.grade;
  const name = grade
    ? grade <= 9
      ? `${grades[grade] || grade}年级`
      : grades[grade] || `${grade}年级`
    : "年级待核对";
  return `${name}${props.edition.term ? `${props.edition.term}册` : ""}`;
});
const isUnitOutline = computed(
  () => props.edition.directory_scope === "unit_outline",
);
const isUnitDirectory = computed(
  () => props.edition.directory_scope === "unit_directory",
);
const visible = computed(() =>
  props.edition.entries.filter((e) =>
    e.title.toLowerCase().includes(props.search.trim().toLowerCase()),
  ),
);
const groups = computed(() =>
  [...new Set(visible.value.map((e) => e.unit))].map((unit) => ({
    unit,
    entries: visible.value.filter((e) => e.unit === unit),
  })),
);
function hasMethodSupplement(entry: AtlasEditionEntry) {
  return (entry.resource_candidates || []).some((candidate) =>
    props.nodes.some(
      (node) =>
        node.id === candidate.knowledge_point_id &&
        node.curriculum?.includes("配套自编"),
    ),
  );
}
const supplementCount = computed(
  () => props.edition.entries.filter(hasMethodSupplement).length,
);
const boundCount = computed(
  () => props.edition.entries.filter((e) => e.knowledge_point_id).length,
);
const readableBoundCount = computed(
  () =>
    props.edition.entries.filter((e) => {
      const node = props.nodes.find((n) => n.id === e.knowledge_point_id);
      return Boolean(node?.explanation_id);
    }).length,
);
const practiceBoundCount = computed(
  () =>
    props.edition.entries.filter((e) => {
      const node = props.nodes.find((n) => n.id === e.knowledge_point_id);
      return Boolean(node?.explanation_id && node.practice_count);
    }).length,
);
function stageEntryStatus(entry: AtlasEditionEntry) {
  if (!entry.knowledge_point_id) {
    return entry.kind === "text" || entry.kind === "lesson"
      ? "讲解和练习待接入"
      : "查看教材位置";
  }
  const node = props.nodes.find((n) => n.id === entry.knowledge_point_id);
  if (node?.explanation_id) {
    return node.practice_count
      ? `可阅读 · 练习 ${node.practice_count} 题`
      : "可阅读讲解";
  }
  return "待编写";
}
const selected = computed(
  () =>
    props.edition.entries.find((e) => e.id === route.query.entry),
);
const boundNode = computed(() =>
  props.nodes.find((n) => n.id === selected.value?.knowledge_point_id),
);
const relatedLessons = computed(() => {
  const id = boundNode.value?.id;
  if (!id) return [];
  return props.edges.flatMap(edge => {
    if (edge.source !== id && edge.target !== id) return [];
    const outgoing = edge.source === id;
    const node = props.nodes.find(point => point.id === (outgoing ? edge.target : edge.source));
    if (!node?.explanation_id) return [];
    const labels: Record<string, string> = {
      prerequisite: outgoing ? "后续需要它的知识" : "需要先掌握",
      supports: outgoing ? "可以支撑" : "支撑我的知识",
      progression: outgoing ? "后续递进" : "前序方法",
      contrast: "易混辨析",
    };
    return [{ edge, node, label: labels[edge.type] }];
  });
});
const candidateNodes = computed(() =>
  (selected.value?.resource_candidates || []).flatMap((candidate) => {
    const node = props.nodes.find((n) => n.id === candidate.knowledge_point_id);
    return node ? [{ ...candidate, node }] : [];
  }),
);
function pointLabel(entry: AtlasEditionEntry) {
  if (!entry.knowledge_point_id) return entry.title;
  return (
    props.nodes.find((node) => node.id === entry.knowledge_point_id)?.name ||
    entry.title
  );
}
function kindName(s: string) {
  return (
    (
      {
        literacy: "识字",
        text: "课文",
        park: "语文园地",
        oral: "口语交际",
        reading: "课外阅读",
        lesson: "数学课题",
        example: "教材例题",
        reading_practice: "阅读综合实践",
        theme_activity: "专题学习活动",
        inquiry_task: "活动探究",
        unit_task: "单元研习",
        extracurricular_poetry: "古诗词诵读",
        whole_book: "整本书阅读",
        poetry: "古诗词诵读",
        writing: "写作",
        integrated: "综合性学习",
        unit: "教学单元",
        chapter: "章",
        summary: "小结与思考",
        exploration: "数学探索",
        activity: "综合实践",
        practice: "综合与实践",
        review: "整理与复习",
      } as Record<string, string>
    )[s] || s
  );
}
const directory = ref<HTMLElement | null>(null);
const chapter = computed(() => {
  const match = groups.value.find(group => group.unit === route.query.chapter)?.unit;
  if (match || !props.compact || route.query.chapter === "closed") return match;
  return groups.value[0]?.unit;
});
function compactUnitTitle(group: { unit: string; entries: AtlasEditionEntry[] }) {
  const title = group.entries.find(entry => entry.kind === "chapter")?.title;
  const number = group.unit.match(/^U0*(\d+)$/)?.[1];
  return title || (number ? `第 ${number} 单元` : group.unit);
}
async function toggleChapter(unit: string) {
  await router.replace({ query: { ...route.query, chapter: chapter.value === unit ? "closed" : unit } });
}
async function navigate(unit?: string, entry?: string) {
  await router.replace({ query: { ...route.query, chapter: unit, entry } });
  await nextTick();
  const target = entry ? panel.value : directory.value;
  target?.scrollIntoView({ block: "start" });
  target?.focus({ preventScroll: true });
}
function choose(entry: AtlasEditionEntry) {
  void navigate(props.compact ? entry.unit : chapter.value, entry.id);
}
function resource(practice: boolean) {
  return resourceFor(boundNode.value!, practice);
}
function resourceFor(node: KnowledgeAtlasNode, practice: boolean) {
  return {
    path: `/explanations/${node.explanation_id}`,
    query: { returnTo: route.fullPath },
    hash: practice ? "#practice" : "",
  };
}
</script>
<style scoped>
.candidate-resources article {
  padding: 16px 0;
  border-bottom: 1px solid #d6ddd6;
}
.candidate-resources article > small {
  display: block;
  margin-top: 6px;
}
.edition-directory {
  margin-top: 24px;
  color: var(--ink);
}
.edition-directory * {
  box-sizing: border-box;
}
.edition-directory button,
.edition-directory a {
  font: inherit;
}
.edition-directory button {
  cursor: pointer;
}
.edition-directory button:focus-visible,
.edition-directory a:focus-visible {
  outline: 3px solid #b77d45;
  outline-offset: 3px;
}
.edition-intro {
  display: flex;
  justify-content: space-between;
  align-items: start;
  gap: 22px;
}
.edition-kicker {
  font-size: 10px;
  letter-spacing: 1px;
  color: #7b897b;
}
.edition-directory h2 {
  font-family: "Songti SC", "STSong", serif;
  font-size: 25px;
  font-weight: 600;
  margin: 14px 0;
}
.edition-intro p,
.edition-status,
.edition-framework-hint {
  font-size: 12px;
  line-height: 1.9;
  color: #72806f;
}
.edition-intro a {
  font-size: 12px;
  white-space: nowrap;
  color: var(--accent);
  text-decoration: none;
}
.edition-framework-hint {
  margin: 0 0 12px;
  padding: 12px 14px;
  border-left: 3px solid #2f6b4f;
  background: #eef6f1;
  color: #1f3d2e;
}
.edition-framework-hint strong {
  font-weight: 700;
}
.edition-status {
  border-block: 1px solid var(--line);
  padding: 14px 0;
  margin-bottom: 22px;
}
.edition-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 285px;
  gap: 22px;
  align-items: start;
}
.edition-unit {
  margin-bottom: 10px;
  border: 1px solid var(--line, #dbe4d6);
  border-radius: 6px;
  overflow: hidden;
}
.edition-unit summary {
  cursor: pointer;
  padding: 12px 14px;
  background: #eaf0e7;
  font-weight: 600;
}
.edition-unit summary span {
  margin-left: 8px;
  font-size: 12px;
  font-weight: 400;
}
.edition-unit > .edition-items {
  padding: 12px;
}
.edition-items {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(165px, 1fr));
  gap: 10px;
}
.edition-items button {
  background: #fff;
  border: 1px solid var(--line, #dbe4d6);
  border-radius: 5px;
  text-align: left;
  padding: 16px;
  color: var(--ink);
}
.edition-items button[aria-pressed="true"] {
  border-color: var(--accent);
  background: #e8f0e7;
}
.edition-items small {
  font-size: 10px;
  color: #7f8d7b;
}
.edition-items strong {
  display: block;
  font-size: 14px;
  line-height: 1.8;
  margin: 10px 0;
}
.edition-items span {
  font-size: 10px;
  color: #7c876f;
  line-height: 1.8;
}
.edition-detail {
  background: #fff;
  border: 1px solid var(--line, #dbe4d6);
  border-top: 3px solid var(--accent);
  border-radius: 5px;
  padding: 22px;
  position: sticky;
  top: 18px;
  scroll-margin-top: 20px;
  overflow-wrap: anywhere;
}
.edition-detail h3 {
  font-size: 13px;
  margin-top: 26px;
}
.edition-detail p {
  font-size: 12px;
  line-height: 1.9;
  color: #5e725f;
}
.edition-detail small {
  font-size: 10px;
  color: #899381;
}
.edition-hint {
  font-size: 11px !important;
  line-height: 1.9;
  color: #7f8b77 !important;
}
.edition-difference {
  background: #faf2e5;
  padding: 12px;
  color: #805b2e !important;
  font-size: 11px !important;
}
.edition-actions {
  display: grid;
  gap: 10px;
  margin-top: 20px;
}
.edition-actions a {
  padding: 12px;
  border: 1px solid var(--line, #dbe4d6);
  color: var(--accent);
  text-decoration: none;
  font-size: 12px;
  border-radius: 4px;
}
.edition-actions a:first-child {
  background: var(--accent);
  color: white;
  border-color: var(--accent);
}
@media (max-width: 900px) {
  .edition-layout {
    grid-template-columns: 1fr;
  }
  .edition-detail {
    position: static;
  }
  .edition-intro {
    flex-direction: column;
  }
  .edition-items {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .edition-directory h2 {
    font-size: 22px;
  }
  .edition-items button {
    padding: 12px;
  }
}
.edition-layout {
  grid-template-columns: minmax(0, 1fr);
}
.layer-link {
  display: block;
  margin-bottom: 8px;
  padding: 12px 16px;
  border: 1px solid #dbe4d6;
  border-radius: 6px;
  background: #eaf0e7;
  color: inherit;
  cursor: pointer;
  text-align: left;
}
.edition-unit h3 {
  margin: 12px;
}
.edition-meta { margin: 0 0 10px; font-size: 13px; }
.edition-meta summary { cursor: pointer; color: #365381; width: fit-content; padding-block: 4px; }
.edition-meta a { color: #2544b6; }
.compact-edition { padding: 0; border: 0; background: #fff; }
.compact-edition .edition-intro { margin: 4px 0 8px; }
.compact-edition .edition-intro h2 { font-size: clamp(21px, 5vw, 29px); }
.compact-edition .edition-layout { display: block; }
.compact-edition .edition-detail { padding: 4px 0; border: 0; background: #fff; }
.compact-unit { border-top: 1px solid #dae2ed; }
.compact-unit:last-child { border-bottom: 1px solid #dae2ed; }
.compact-unit h3 { margin: 0; }
.compact-unit-toggle, .compact-entry {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  min-height: 42px; width: 100%; padding: 8px 6px; border: 0; color: #152645;
  text-align: left; background: #fff; font: inherit; cursor: pointer;
}
.compact-unit-toggle { font-size: 15px; font-weight: 700; }
.compact-unit-toggle:disabled { cursor: default; }
.compact-entry { border-top: 1px solid #dae2ed; padding-inline-start: 16px; font-size: 14px; }
.compact-entry:hover, .compact-entry:focus-visible { background: #edf4ff; }
.compact-entry span { color: #2354c6; font-size: 20px; line-height: 1; }
</style>
