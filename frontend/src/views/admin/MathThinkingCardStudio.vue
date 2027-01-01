<template>
  <div class="studio">
    <header class="studio-hero">
      <div><span>MATHEMATICAL THINKING · EDITORIAL DESK</span><h1>数学思维课程生产台</h1><p>讲解清楚、例题讲透、练习分层、反馈具体。</p></div>
      <aside><b>{{ readyCount }}</b><small>门课程可发布</small></aside>
    </header>

    <main class="studio-grid">
      <aside class="catalog">
        <header><div><span>课程目录</span><strong>方法课</strong></div><button title="新建课程" @click="createCourse">＋</button></header>
        <button v-for="item in catalog" :key="item.id" :class="{active:selectedId===item.id}" @click="selectCourse(item.id)">
          <i></i><span><b>{{ item.title }}</b><small>{{ item.grade }} · {{ item.questions.length }} 题</small></span><em>{{ issueCount(item)||'✓' }}</em>
        </button>
      </aside>

      <section v-if="draft" class="editor">
        <header class="editor-bar">
          <div><span>当前编辑</span><h2>{{ draft.title }}</h2></div>
          <nav><button @click="saveDraft">保存草稿</button><button @click="preview">学生端预览</button><button class="publish" :disabled="issues.length>0" @click="publish">发布课程</button></nav>
        </header>

        <nav class="section-tabs">
          <button v-for="(item,index) in sections" :key="item.id" :class="{active:activeSection===item.id,complete:sectionComplete(item.id)}" @click="activeSection=item.id"><b>{{ index+1 }}</b><span>{{ item.label }}</span></button>
        </nav>

        <div class="form-body">
          <template v-if="activeSection==='basic'">
            <SectionTitle number="01" title="课程基本信息" note="让老师和家长一眼知道这节课教什么。" />
            <div class="basic-grid">
              <label><span>课程 ID</span><input v-model="draft.id" :disabled="hasServerVersion"></label>
              <label><span>课程名称</span><input v-model="draft.title"></label>
              <label><span>一句话副标题</span><input v-model="draft.subtitle"></label>
              <label><span>适用年级</span><input v-model="draft.grade"></label>
              <label><span>预计分钟</span><input v-model.number="draft.estimatedMinutes" type="number" min="1"></label>
            </div>
            <EditorList title="学习目标" :items="draft.goals" placeholder="孩子完成后能做到什么" @add="draft.goals.push('')" @remove="draft.goals.splice($event,1)" />
          </template>

          <template v-else-if="activeSection==='explanation'">
            <SectionTitle number="02" title="知识讲解" note="先解释概念和数量关系，再给结论。" />
            <article v-for="(item,index) in draft.explanation" :key="index" class="edit-card">
              <header><b>讲解 {{ index+1 }}</b><button :disabled="draft.explanation.length===1" @click="draft.explanation.splice(index,1)">删除</button></header>
              <label><span>小标题</span><input v-model="item.title"></label>
              <label><span>核心提示</span><input v-model="item.lead"></label>
              <label v-for="(_,paragraphIndex) in item.paragraphs" :key="paragraphIndex"><span>讲解段落 {{ paragraphIndex+1 }}</span><textarea v-model="item.paragraphs[paragraphIndex]"></textarea></label>
              <button class="inline-add" @click="item.paragraphs.push('')">＋ 增加段落</button>
              <label><span>本段结论</span><input v-model="item.key"></label>
            </article>
            <button class="block-add" @click="addExplanation">＋ 增加一段知识讲解</button>

            <h3 class="subheading">易混淆概念</h3>
            <div class="three-grid"><article v-for="(item,index) in draft.distinctions" :key="index"><input v-model="item.term" placeholder="概念"><textarea v-model="item.meaning" placeholder="含义"></textarea><input v-model="item.example" placeholder="举例"></article></div>

            <h3 class="subheading">解题方法</h3>
            <div class="method-list"><article v-for="(item,index) in draft.method" :key="index"><b>{{ index+1 }}</b><input v-model="item.title" placeholder="步骤名称"><input v-model="item.detail" placeholder="这一步怎样做"></article></div>
          </template>

          <template v-else-if="activeSection==='example'">
            <SectionTitle number="03" title="例题精讲" note="每一步不仅给结果，还要解释理由。" />
            <label><span>题目情境</span><textarea v-model="draft.example.stem"></textarea></label>
            <label><span>问题</span><input v-model="draft.example.question"></label>
            <div class="example-editor">
              <article v-for="(step,index) in draft.example.steps" :key="index"><b>{{ index+1 }}</b><div><input v-model="step.title" placeholder="步骤名称"><textarea v-model="step.detail" placeholder="逐步讲解"></textarea></div><button :disabled="draft.example.steps.length===1" @click="draft.example.steps.splice(index,1)">×</button></article>
            </div>
            <button class="inline-add" @click="draft.example.steps.push({title:'',detail:''})">＋ 增加讲解步骤</button>
            <div class="two-grid"><label><span>规范答案</span><input v-model="draft.example.answer"></label><label><span>检查方法</span><input v-model="draft.example.check"></label></div>
          </template>

          <template v-else-if="activeSection==='practice'">
            <SectionTitle number="04" title="分层练习" :note="`当前共 ${draft.questions.length} 题，每题都配置答案、提示、解析和错因。`" />
            <nav class="level-tabs"><button v-for="level in draft.levels" :key="level.id" :class="{active:activeLevel===level.id}" @click="activeLevel=level.id"><b>{{ level.label }}</b><small>{{ questionsFor(level.id).length }} 题</small></button></nav>
            <div class="level-meta"><label><span>层级名称</span><input v-model="currentLevel.label"></label><label><span>学习目标</span><input v-model="currentLevel.note"></label></div>
            <article v-for="(question,index) in questionsFor(activeLevel)" :key="question.id" class="question-editor">
              <header><span>第 {{ index+1 }} 题</span><input v-model="question.id" placeholder="题目ID"><select v-model="question.type"><option value="choice">选择题</option><option value="number">填空题</option></select><button @click="removeQuestion(question.id)">删除</button></header>
              <label><span>题目情境</span><textarea v-model="question.stem"></textarea></label>
              <label><span>问题</span><input v-model="question.prompt"></label>
              <div v-if="question.type==='choice'" class="option-list">
                <label v-for="(option,optionIndex) in question.options" :key="optionIndex"><input type="radio" :name="question.id" :checked="question.answer===option.id" @change="question.answer=option.id"><input v-model="option.id" placeholder="值"><input v-model="option.label" placeholder="选项文案"><input v-model="option.mistakeType" placeholder="答错时的错因标签"></label>
                <button class="inline-add" @click="question.options?.push({id:`option-${(question.options?.length??0)+1}`,label:''})">＋ 增加选项</button>
              </div>
              <label v-else><span>正确答案</span><input v-model="question.answer" placeholder="只填写标准答案"></label>
              <div class="two-grid"><label><span>提示</span><input v-model="question.hint"></label><label><span>默认错因标签</span><input v-model="question.defaultMistakeType"></label></div>
              <EditorList title="解题步骤" :items="question.solution" placeholder="一步一条" @add="question.solution.push('')" @remove="question.solution.splice($event,1)" />
              <label><span>规范结论</span><input v-model="question.conclusion"></label>
            </article>
            <button class="block-add" @click="addQuestion">＋ 给“{{ currentLevel.label }}”增加一道题</button>
          </template>

          <template v-else>
            <SectionTitle number="05" title="错因与反馈" note="反馈不写空话，要能指导下一次练习。" />
            <section class="mistake-editor"><header><span>错因标签</span><button @click="addMistakeLabel">＋ 新增标签</button></header><label v-for="(_,key) in draft.mistakeLabels" :key="key"><input :value="key" disabled><input v-model="draft.mistakeLabels[key]"></label></section>
            <section class="feedback-preview"><span>系统自动生成</span><h3>学习反馈包含什么</h3><div><article><b>给孩子</b><p>根据正确率、一次做对数和提示使用情况，生成简短具体的反馈。</p></article><article><b>给家长</b><p>说明完成题量、独立程度、高频错因以及家庭练习建议。</p></article><article><b>复习建议</b><p>从错因标签选择对应的口头讲解或同类题练习。</p></article></div></section>
          </template>
        </div>
      </section>

      <aside v-if="draft" class="inspector">
        <span>发布检查</span><div class="score"><b>{{ readiness }}</b><small>/100</small></div><p>{{ issues.length?'还有内容需要补充':'内容结构完整，可以发布。' }}</p>
        <ol><li v-if="!issues.length" class="pass">✓ 全部检查通过</li><li v-for="issue in issues" :key="issue">{{ issue }}</li></ol>
        <section><header><b>版本记录</b><span>{{ selectedVersions.length }} 个</span></header><button v-for="item in selectedVersions" :key="item.id" @click="rollback(item)"><span>v{{ item.version }} · {{ statusLabel(item.status) }}</span><small>{{ formatTime(item.updatedAt) }}</small></button><p v-if="!selectedVersions.length">尚未保存服务器版本</p></section>
      </aside>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, defineComponent, h, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { getThinkingStudyCourseVersions, publishThinkingStudyCourse, rollbackThinkingStudyCourse, saveThinkingStudyCourseDraft, type ThinkingStudyCourseVersion } from '@/api/mathThinking'
import { mathThinkingStudyCourses, queueStudyCourse } from '@/config/mathThinkingStudyCourses'
import type { MathThinkingStudyCourse, ThinkingPracticeLevelId, ThinkingStudyQuestion } from '@/types/mathThinkingStudy'

const SectionTitle=defineComponent({props:{number:String,title:String,note:String},setup:p=>()=>h('header',{class:'section-title'},[h('b',p.number),h('div',[h('h3',p.title),h('p',p.note)])])})
const EditorList=defineComponent({props:{title:String,items:{type:Array as()=>string[],required:true},placeholder:String},emits:['add','remove'],setup:(p,{emit})=>()=>h('section',{class:'editor-list'},[h('header',[h('b',p.title),h('button',{onClick:()=>emit('add')},'＋ 增加')]),...p.items.map((item,index)=>h('label',{key:index},[h('b',String(index+1).padStart(2,'0')),h('input',{value:item,placeholder:p.placeholder,onInput:(event:Event)=>{p.items[index]=(event.target as HTMLInputElement).value}}),h('button',{disabled:p.items.length===1,onClick:()=>emit('remove',index)},'×')]))])})
const router=useRouter(),catalog=ref<MathThinkingStudyCourse[]>(mathThinkingStudyCourses.map(item=>structuredClone(item))),versions=ref<ThinkingStudyCourseVersion[]>([]),selectedId=ref('queue'),draft=ref<MathThinkingStudyCourse|null>(structuredClone(queueStudyCourse)),activeSection=ref('basic'),activeLevel=ref<ThinkingPracticeLevelId>('follow')
const sections=[{id:'basic',label:'基本信息'},{id:'explanation',label:'知识讲解'},{id:'example',label:'例题精讲'},{id:'practice',label:'分层练习'},{id:'feedback',label:'错因反馈'}]
const selectedVersions=computed(()=>versions.value.filter(item=>item.courseId===selectedId.value)),hasServerVersion=computed(()=>selectedVersions.value.length>0),issues=computed(()=>draft.value?validate(draft.value):['没有课程内容']),readiness=computed(()=>Math.max(0,100-issues.value.length*12)),readyCount=computed(()=>catalog.value.filter(item=>validate(item).length===0).length),currentLevel=computed(()=>draft.value?.levels.find(item=>item.id===activeLevel.value)??draft.value!.levels[0])
function validate(course:MathThinkingStudyCourse){const result:string[]=[];if(!course.id.trim()||!course.title.trim()||!course.subtitle.trim())result.push('课程ID、名称和副标题不能为空');if(!course.grade.trim()||course.estimatedMinutes<1)result.push('年级和预计时长需要填写');if(!course.goals.length||course.goals.some(item=>!item.trim()))result.push('学习目标不能为空');if(!course.explanation.length||course.explanation.some(item=>!item.title||!item.lead||!item.key||item.paragraphs.some(p=>!p.trim())))result.push('知识讲解内容不完整');if(!course.example.stem||!course.example.question||!course.example.answer||course.example.steps.some(item=>!item.title||!item.detail))result.push('例题和逐步解析不完整');if(course.questions.length<4)result.push('练习题至少需要4道');if(course.questions.some(item=>!item.id||!item.stem||!item.prompt||!item.answer||!item.hint||!item.solution.length||item.solution.some(step=>!step.trim())))result.push('有练习题缺少题干、答案、提示或解析');if(course.questions.some(item=>item.type==='choice'&&((item.options?.length??0)<2||!item.options?.some(option=>option.id===item.answer))))result.push('选择题必须有至少2个选项并设置正确答案');if(course.questions.some(item=>!course.levels.some(level=>level.id===item.level)))result.push('有练习题没有对应层级');return [...new Set(result)]}
function issueCount(course:MathThinkingStudyCourse){return validate(course).length}
function sectionComplete(id:string){if(!draft.value)return false;if(id==='basic')return Boolean(draft.value.title&&draft.value.subtitle&&draft.value.goals.every(Boolean));if(id==='explanation')return draft.value.explanation.every(item=>item.title&&item.key);if(id==='example')return Boolean(draft.value.example.answer&&draft.value.example.steps.every(item=>item.title&&item.detail));if(id==='practice')return draft.value.questions.length>=4&&!validate(draft.value).some(item=>item.includes('练习')||item.includes('选择题'));return Object.keys(draft.value.mistakeLabels).length>0}
function questionsFor(levelId:ThinkingPracticeLevelId){return draft.value?.questions.filter(item=>item.level===levelId)??[]}
function selectCourse(id:string){const item=catalog.value.find(course=>course.id===id);if(!item)return;selectedId.value=id;draft.value=structuredClone(item);activeSection.value='basic';activeLevel.value=draft.value.levels[0].id}
function createCourse(){const item=structuredClone(queueStudyCourse);item.id=`course-${Date.now()}`;item.title='未命名方法课';item.subtitle='填写孩子能理解的学习目标';item.questions.forEach((question,index)=>question.id=`${item.id}-q${index+1}`);catalog.value.push(item);selectCourse(item.id)}
function addExplanation(){draft.value?.explanation.push({title:'',lead:'',paragraphs:[''],key:''})}
function addQuestion(){if(!draft.value)return;const id=`${draft.value.id}-${activeLevel.value}-${Date.now()}`;const question:ThinkingStudyQuestion={id,level:activeLevel.value,stem:'',prompt:'',type:'choice',options:[{id:'a',label:''},{id:'b',label:''}],answer:'a',hint:'',solution:[''],conclusion:'',defaultMistakeType:''};draft.value.questions.push(question)}
function removeQuestion(id:string){if(draft.value)draft.value.questions=draft.value.questions.filter(item=>item.id!==id)}
function addMistakeLabel(){if(draft.value)draft.value.mistakeLabels[`mistake-${Object.keys(draft.value.mistakeLabels).length+1}`]='新错因'}
function statusLabel(status:string){return status==='published'?'已发布':status==='draft'?'草稿':'历史版'}
function formatTime(value:string){return new Intl.DateTimeFormat('zh-CN',{month:'numeric',day:'numeric',hour:'2-digit',minute:'2-digit'}).format(new Date(value))}
async function refreshVersions(){try{const all=await getThinkingStudyCourseVersions();versions.value=all.filter(item=>item.content?.format==='study-v1');const latest=new Map<string,ThinkingStudyCourseVersion>();versions.value.forEach(item=>{if(!latest.has(item.courseId))latest.set(item.courseId,item)});latest.forEach(item=>{const index=catalog.value.findIndex(course=>course.id===item.courseId);if(index>=0)catalog.value[index]=structuredClone(item.content);else catalog.value.push(structuredClone(item.content))});const selected=catalog.value.find(item=>item.id===selectedId.value);if(selected)draft.value=structuredClone(selected)}catch{versions.value=[]}}
async function saveDraft(){if(!draft.value)return;try{const saved=await saveThinkingStudyCourseDraft(draft.value);const index=catalog.value.findIndex(item=>item.id===draft.value?.id);if(index>=0)catalog.value[index]=structuredClone(draft.value);versions.value=[saved,...versions.value.filter(item=>item.id!==saved.id)];ElMessage.success('草稿已保存')}catch(error:any){ElMessage.error(error?.response?.data?.detail??'保存失败')}}
async function publish(){if(!draft.value||issues.value.length)return;await saveDraft();try{const item=await publishThinkingStudyCourse(draft.value.id);await refreshVersions();ElMessage.success(`v${item.version} 已发布，学生端刷新后生效`)}catch(error:any){ElMessage.error(error?.response?.data?.detail??'发布失败')}}
function preview(){if(!draft.value)return;sessionStorage.setItem(`math-thinking-study-preview:${draft.value.id}`,JSON.stringify(draft.value));router.push(`/student/math/thinking/study-course/${draft.value.id}`)}
async function rollback(item:ThinkingStudyCourseVersion){if(!draft.value)return;try{await ElMessageBox.confirm(`回退到 v${item.version}？系统会生成一个新的发布版本。`,'确认回退',{type:'warning'});const restored=await rollbackThinkingStudyCourse(draft.value.id,item.version);draft.value=structuredClone(restored.content);await refreshVersions();ElMessage.success(`已回退并发布为 v${restored.version}`)}catch(error:any){if(error!=='cancel')ElMessage.error(error?.response?.data?.detail??'回退失败')}}
onMounted(refreshVersions)
</script>

<style scoped>
.studio{min-height:100vh;padding:28px;background-color:#ebe7de;background-image:radial-gradient(#91877845 .7px,transparent .7px);background-size:12px 12px;color:#1c2931;font-family:"Noto Serif SC","Songti SC",serif}.studio-hero{display:flex;max-width:1500px;align-items:center;justify-content:space-between;margin:auto;padding:27px 34px;border-top:7px solid #d1a438;color:white;background:#182f3a;box-shadow:0 10px 0 #c9c1b4}.studio-hero span,.catalog header span,.inspector>span{color:#e6ba4e;font:800 9px sans-serif;letter-spacing:.15em}.studio-hero h1{margin:6px 0 3px;color:#fff;font-size:36px}.studio-hero p{margin:0;color:#ffffff9b;font-size:10px}.studio-hero aside{display:grid;width:110px;height:78px;place-items:center;align-content:center;border:1px solid #ffffff38}.studio-hero aside b{color:#e6ba4e;font:900 30px Georgia,serif}.studio-hero aside small{font:700 8px sans-serif}.studio-grid{display:grid;max-width:1500px;grid-template-columns:220px minmax(600px,1fr) 245px;align-items:start;gap:14px;margin:21px auto}.catalog,.editor,.inspector{border:1px solid #d3cbc0;background:#fffdf8;box-shadow:0 10px 30px #26343c0c}.catalog header{display:flex;align-items:center;justify-content:space-between;padding:17px;background:#203d49}.catalog header strong,.catalog header span{display:block}.catalog header strong{margin-top:4px;color:#fff}.catalog header button{width:34px;height:34px;border:0;color:#203d49;background:#e3b650;font-size:20px}.catalog>button{display:grid;width:100%;grid-template-columns:5px 1fr auto;align-items:center;gap:10px;padding:13px;border:0;border-bottom:1px solid #ece5da;background:#fffdf8;text-align:left}.catalog>button i{height:34px;background:#c9513e}.catalog>button span b,.catalog>button span small{display:block}.catalog>button span b{font-size:11px}.catalog>button span small{margin-top:3px;color:#888;font:400 8px sans-serif}.catalog>button em{display:grid;width:22px;height:22px;place-items:center;border-radius:50%;color:#a64c3b;background:#f6e6e1;font:700 8px sans-serif;font-style:normal}.catalog>button.active{background:#f1eee6}.catalog>button.active em{color:white;background:#5d8270}.editor{overflow:hidden}.editor-bar{display:flex;align-items:center;justify-content:space-between;gap:15px;padding:17px 21px;border-bottom:1px solid #ded7cc}.editor-bar span{color:#888;font:700 8px sans-serif}.editor-bar h2{margin:3px 0 0;font-size:21px}.editor-bar nav{display:flex;gap:6px}.editor-bar button{min-height:36px;padding:0 11px;border:1px solid #d4ccc0;background:white;font:700 8px sans-serif}.editor-bar .publish{border-color:#c9513e;color:white;background:#c9513e}.editor-bar .publish:disabled{opacity:.35}.section-tabs{display:grid;grid-template-columns:repeat(5,1fr);padding:10px;border-bottom:1px solid #ddd5ca;background:#f5f1e9}.section-tabs button{display:flex;min-height:44px;align-items:center;justify-content:center;gap:7px;border:0;color:#777;background:none;font:700 8px sans-serif}.section-tabs b{display:grid;width:22px;height:22px;place-items:center;border:1px solid #c9c0b4;border-radius:50%}.section-tabs .active{color:white;background:#285369}.section-tabs .active b{border-color:#e3b650;color:#26343c;background:#e3b650}.section-tabs .complete:not(.active) b{border-color:#75927f;color:white;background:#75927f}.form-body{min-height:650px;padding:28px}.section-title{display:flex;align-items:center;gap:13px;margin-bottom:22px;padding-bottom:16px;border-bottom:3px double #c8c0b5}.section-title>b{display:grid;width:45px;height:45px;place-items:center;color:white;background:#c9513e;font:900 16px Georgia,serif}.section-title h3{margin:0;font-size:20px}.section-title p{margin:3px 0 0;color:#777;font:400 9px sans-serif}.form-body label{display:grid;gap:5px}.form-body label>span{color:#777;font:700 8px sans-serif}.form-body input,.form-body textarea,.form-body select{min-width:0;padding:9px;border:1px solid #d8d0c5;background:white;color:#1c2931;font:inherit;font-size:10px}.form-body textarea{min-height:65px;resize:vertical}.basic-grid{display:grid;grid-template-columns:1fr 1.4fr 2fr 1fr 1fr;gap:8px}.two-grid{display:grid;grid-template-columns:1fr 1fr;gap:9px}.editor-list{margin-top:18px;padding:15px;background:#f4f0e8}.editor-list>header,.mistake-editor>header{display:flex;align-items:center;justify-content:space-between;margin-bottom:8px}.editor-list header button,.mistake-editor header button,.inline-add,.block-add{border:0;color:#285369;background:none;font:700 8px sans-serif}.editor-list>label{display:grid;grid-template-columns:28px 1fr 26px;align-items:center;gap:6px;margin-top:6px}.editor-list>label>b{color:#999;font:900 9px Georgia,serif}.editor-list>label>button{height:28px;border:0;color:#a44;background:none}.edit-card,.question-editor{display:grid;gap:8px;margin-bottom:12px;padding:17px;border:1px solid #d9d1c6;background:#fff}.edit-card>header,.question-editor>header{display:flex;align-items:center;justify-content:space-between;gap:7px}.edit-card>header>b,.question-editor>header>span{color:#c9513e;font:800 9px sans-serif}.edit-card>header>button,.question-editor>header>button,.example-editor article>button{border:0;color:#a95748;background:none;font:700 8px sans-serif}.inline-add{padding:8px;text-align:left}.block-add{width:100%;min-height:42px;border:1px dashed #aeb2ad;background:#f4f0e8}.subheading{margin:28px 0 10px;font-size:15px}.three-grid{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.three-grid article{display:grid;gap:6px;padding:10px;background:#f4f0e8}.method-list{display:grid;gap:7px}.method-list article{display:grid;grid-template-columns:30px 130px 1fr;align-items:center;gap:7px}.method-list article>b{display:grid;width:27px;height:27px;place-items:center;border-radius:50%;color:white;background:#285369;font:800 9px sans-serif}.example-editor{display:grid;gap:8px;margin-top:14px}.example-editor article{display:grid;grid-template-columns:30px 1fr 25px;gap:8px;padding:11px;background:#f4f0e8}.example-editor article>b{display:grid;width:28px;height:28px;place-items:center;border-radius:50%;color:white;background:#285369}.example-editor article>div{display:grid;gap:6px}.level-tabs{display:grid;grid-template-columns:repeat(4,1fr);margin-bottom:12px;border:1px solid #d5cdc1}.level-tabs button{display:grid;gap:3px;padding:10px;border:0;border-right:1px solid #d5cdc1;background:#f5f1e9}.level-tabs button:last-child{border:0}.level-tabs b{font-size:10px}.level-tabs small{color:#888;font:400 7px sans-serif}.level-tabs .active{color:white;background:#285369}.level-tabs .active small{color:#ffffff99}.level-meta{display:grid;grid-template-columns:1fr 2fr;gap:8px;margin-bottom:12px;padding:10px;background:#eaf0f1}.question-editor>header{display:grid;grid-template-columns:60px 1fr 90px 45px}.question-editor>header input,.question-editor>header select{padding:6px}.option-list{display:grid;gap:5px;padding:10px;background:#f4f0e8}.option-list>label{display:grid;grid-template-columns:18px 80px 1fr 1fr;align-items:center;gap:5px}.option-list input[type=radio]{accent-color:#c9513e}.mistake-editor{padding:16px;background:#f4f0e8}.mistake-editor>label{grid-template-columns:1fr 2fr;gap:7px;margin-top:6px}.feedback-preview{margin-top:20px;padding:20px;color:white;background:#1c333e}.feedback-preview>span{color:#e3b650;font:800 8px sans-serif}.feedback-preview h3{margin:4px 0 15px}.feedback-preview>div{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.feedback-preview article{padding:12px;background:#ffffff0b}.feedback-preview b{color:#e3b650;font-size:10px}.feedback-preview p{margin:5px 0 0;color:#ffffffa3;font:400 8px/1.7 sans-serif}.inspector{position:sticky;top:18px;padding:19px;border-top:6px solid #d1a438}.score{margin-top:8px}.score b{color:#c9513e;font:900 42px Georgia,serif}.score small{color:#888}.inspector>p{color:#777;font:400 8px sans-serif}.inspector>ol{display:grid;gap:6px;margin:14px 0;padding:0;list-style:none}.inspector>ol li{padding:8px;border-left:3px solid #c9513e;background:#f8ebe6;font:400 8px sans-serif}.inspector>ol .pass{border-color:#6f907a;background:#eaf2ec}.inspector>section{margin-top:17px;padding-top:14px;border-top:1px dashed #d3cbc0}.inspector>section header{display:flex;justify-content:space-between;margin-bottom:8px}.inspector>section button{display:flex;width:100%;justify-content:space-between;padding:8px 0;border:0;border-bottom:1px solid #eee7dc;background:none;font:400 8px sans-serif}.inspector>section p{color:#999;font:400 8px sans-serif}
@media(max-width:1350px){.studio-grid{grid-template-columns:210px minmax(0,1fr)}.editor{min-width:0}.inspector{position:static;grid-column:1/-1}.basic-grid{grid-template-columns:1fr 1fr}.three-grid{grid-template-columns:1fr}.feedback-preview>div{grid-template-columns:1fr}}
@media(max-width:720px){.studio{padding:10px}.studio-hero{padding:20px}.studio-hero aside{display:none}.studio-grid{grid-template-columns:1fr}.catalog{max-height:240px;overflow:auto}.editor-bar{align-items:flex-start;flex-direction:column}.editor-bar nav{width:100%}.editor-bar nav button{flex:1}.section-tabs{grid-template-columns:repeat(3,1fr)}.form-body{padding:20px 13px}.basic-grid,.two-grid{grid-template-columns:1fr}.method-list article{grid-template-columns:30px 1fr}.method-list article input:last-child{grid-column:2}.level-tabs{grid-template-columns:1fr 1fr}.question-editor>header{grid-template-columns:60px 1fr}.question-editor>header select,.question-editor>header button{grid-row:2}.option-list>label{grid-template-columns:18px 65px 1fr}.option-list>label input:last-child{grid-column:2/-1}.inspector{grid-column:auto}}
</style>
