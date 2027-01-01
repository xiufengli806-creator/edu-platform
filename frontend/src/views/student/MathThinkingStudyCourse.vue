<template>
  <div class="study-shell" data-subject="math">
    <ThinkingBrandBar back @back="router.push('/student/math/thinking')" />

    <header class="course-head">
      <div class="course-index">{{ course.grade }}数学思维 · 方法课 {{ String(courseNumber).padStart(2,'0') }}</div>
      <div class="course-title">
        <div><span>THINKING METHOD</span><h1>{{ course.title }}</h1><p>{{ course.subtitle }}</p></div>
        <dl><div><dt>预计</dt><dd>{{ course.estimatedMinutes }} 分钟</dd></div><div><dt>目标</dt><dd>{{ course.goals.length }} 个</dd></div><div><dt>练习</dt><dd>{{ course.questions.length }} 题</dd></div></dl>
      </div>
    </header>

    <nav class="phase-nav" aria-label="学习阶段">
      <button v-for="(item,index) in phases" :key="item.id" :class="{active:phase===item.id,done:phaseIndex>index}" @click="openPhase(item.id)">
        <b>{{ phaseIndex>index?'✓':index+1 }}</b><span><strong>{{ item.label }}</strong><small>{{ item.note }}</small></span>
      </button>
    </nav>

    <main class="study-layout">
      <section class="paper">
        <template v-if="phase==='explanation'">
          <PageTitle number="01" eyebrow="知识讲解" title="先把题意读明白" note="不背结论，先分清题目里的每一个数量。" />
          <article v-for="(section,index) in course.explanation" :key="section.title" class="explain-block" :class="{read:explanationProgress>index}">
            <div class="block-number">{{ String(index+1).padStart(2,'0') }}</div>
            <div><h3>{{ section.title }}</h3><strong>{{ section.lead }}</strong><p v-for="text in section.paragraphs" :key="text">{{ text }}</p><blockquote>{{ section.key }}</blockquote></div>
            <button v-if="explanationProgress===index" @click="readExplanation(index)">我读懂了</button><span v-else-if="explanationProgress>index">已完成</span>
          </article>

          <section class="distinction">
            <h3>容易混淆的三句话</h3>
            <div><article v-for="item in course.distinctions" :key="item.term"><strong>{{ item.term }}</strong><p>{{ item.meaning }}</p><small>{{ item.example }}</small></article></div>
          </section>

          <section class="method-note">
            <header><span>解题方法</span><h3>四步解题法</h3></header>
            <ol><li v-for="(item,index) in course.method" :key="item.title"><b>{{ index+1 }}</b><div><strong>{{ item.title }}</strong><p>{{ item.detail }}</p></div></li></ol>
          </section>
          <FooterAction :disabled="explanationProgress<course.explanation.length" label="进入例题精讲" @next="openPhase('example')" />
        </template>

        <template v-else-if="phase==='example'">
          <PageTitle number="02" eyebrow="例题精讲" title="每一步都要说得出理由" note="先想数量关系，再列式计算。" />
          <section class="example-stem"><span>典型例题</span><p>{{ course.example.stem }}</p><h3>{{ course.example.question }}</h3></section>
          <ol class="example-steps">
            <li v-for="(step,index) in course.example.steps" :key="step.title" :class="{open:exampleProgress>index}">
              <button :disabled="index>exampleProgress" @click="revealExample(index)"><b>{{ index+1 }}</b><span>{{ step.title }}</span><em>{{ exampleProgress>index?'已展开':'点击讲解' }}</em></button>
              <p v-if="exampleProgress>index">{{ step.detail }}</p>
            </li>
          </ol>
          <div v-if="exampleProgress===course.example.steps.length" class="example-answer"><span>规范作答</span><strong>{{ course.example.answer }}</strong><p>{{ course.example.check }}</p></div>
          <FooterAction :disabled="exampleProgress<course.example.steps.length" label="开始分层练习" @next="openPhase('practice')" />
        </template>

        <template v-else-if="phase==='practice'">
          <PageTitle number="03" eyebrow="分层练习" title="从会模仿，到会自己判断" :note="`已完成 ${answeredCount}/${course.questions.length} 题，答错可以重新作答。`" />
          <div class="level-tabs">
            <button v-for="(level,index) in course.levels" :key="level.id" :class="{active:activeLevel===level.id,done:completedLevels.includes(level.id)}" @click="selectLevel(index)">
              <b>{{ completedLevels.includes(level.id)?'✓':index+1 }}</b><span><strong>{{ level.label }}</strong><small>{{ level.note }}</small></span>
            </button>
          </div>

          <section class="question-card" :key="currentQuestion.id">
            <header><span>{{ activeLevelLabel }} · 第 {{ questionPosition }} 题</span><small>{{ currentQuestion.type==='choice'?'选择题':'填空题' }}</small></header>
            <p class="question-context">{{ currentQuestion.stem }}</p>
            <h3>{{ currentQuestion.prompt }}</h3>
            <div v-if="currentQuestion.type==='choice'" class="answer-options">
              <button v-for="option in currentQuestion.options" :key="option.id" :class="{selected:answer===option.id}" @click="chooseAnswer(option.id)"><i></i>{{ option.label }}</button>
            </div>
            <label v-else class="number-answer"><span>我的答案</span><input v-model.trim="answer" inputmode="numeric" placeholder="填写数字" @input="submitted=false"></label>

            <div class="question-tools"><button @click="showHint">{{ hintShown?'提示：'+currentQuestion.hint:'需要一点提示' }}</button><button class="submit" :disabled="!answer" @click="submitAnswer">提交答案</button></div>

            <div v-if="submitted" class="answer-feedback" :class="{correct:isCorrect}">
              <header><b>{{ isCorrect?'✓':'×' }}</b><div><strong>{{ isCorrect?'回答正确':'这一步还需要再想想' }}</strong><p>{{ isCorrect?'方法用对了，看看完整步骤是否和你想的一样。':'查看错因提示后，可以修改答案再次提交。' }}</p></div></header>
              <ol><li v-for="step in currentQuestion.solution" :key="step">{{ step }}</li></ol><p>{{ currentQuestion.conclusion }}</p>
            </div>
          </section>

          <FooterAction :disabled="!submitted||!isCorrect" :label="nextPracticeLabel" @next="nextQuestion" />
        </template>

        <template v-else>
          <PageTitle number="04" eyebrow="学习反馈" title="这次不是只看分数" note="系统根据作答次数、提示使用和错误类型生成建议。" />
          <section class="result-hero"><div><span>本次掌握度</span><strong>{{ masteryScore }}</strong><small>/ 100</small></div><p>{{ childFeedback }}</p></section>
          <div class="result-metrics"><article><span>完成题目</span><b>{{ answeredCount }}/{{ course.questions.length }}</b></article><article><span>一次做对</span><b>{{ firstTryCount }} 题</b></article><article><span>独立完成</span><b>{{ independentCount }} 题</b></article><article><span>累计用时</span><b>{{ totalMinutes }} 分钟</b></article></div>

          <section class="diagnosis-panel">
            <header><span>错因诊断</span><h3>{{ mainMistakeLabel }}</h3></header>
            <div v-if="mistakeSummary.length"><p v-for="item in mistakeSummary" :key="item.type"><span>{{ item.label }}</span><b>{{ item.count }} 次</b></p></div>
            <div v-else class="no-mistake">本次没有留下明显错因，继续通过变式题巩固。</div>
          </section>

          <section class="parent-feedback">
            <header><span>给家长的反馈</span><button @click="copyFeedback">{{ copied?'已复制':'复制反馈' }}</button></header>
            <p>{{ parentFeedback }}</p>
            <footer><strong>在家怎么做</strong><span>{{ homeSuggestion }}</span></footer>
          </section>

          <div class="finish-actions"><button @click="restartPractice">再练一次</button><button class="primary" @click="router.push('/student/math/thinking')">返回数学思维馆</button></div>
        </template>
      </section>

      <aside class="study-aside">
        <span>本课学习记录</span><h2>{{ progressPercent }}%</h2><div class="progress"><i :style="{width:`${progressPercent}%`}"></i></div>
        <dl><div><dt>讲解</dt><dd>{{ explanationProgress }}/{{ course.explanation.length }}</dd></div><div><dt>例题</dt><dd>{{ exampleProgress }}/{{ course.example.steps.length }}</dd></div><div><dt>练习</dt><dd>{{ answeredCount }}/{{ course.questions.length }}</dd></div></dl>
        <section><strong>本课目标</strong><p v-for="goal in course.goals" :key="goal">{{ goal }}</p></section>
        <footer>{{ syncLabel }}</footer>
      </aside>
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed, defineComponent, h, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import ThinkingBrandBar from '@/components/math-thinking/ThinkingBrandBar.vue'
import { queueStudyCourse } from '@/config/mathThinkingStudyCourses'
import { useMathThinkingStudyCatalog } from '@/composables/useMathThinkingStudyCatalog'
import { useMathThinkingProgress } from '@/composables/useMathThinkingProgress'
import type { ThinkingStudyPhase } from '@/types/mathThinking'

const PageTitle=defineComponent({props:{number:String,eyebrow:String,title:String,note:String},setup:p=>()=>h('header',{class:'page-title'},[h('b',p.number),h('div',[h('span',p.eyebrow),h('h2',p.title),h('p',p.note)])])})
const FooterAction=defineComponent({props:{disabled:Boolean,label:String},emits:['next'],setup:(p,{emit})=>()=>h('div',{class:'footer-action'},[h('span',p.disabled?'完成上面的内容后继续':'这一部分已经完成'),h('button',{style:{minHeight:'var(--touch-target)',padding:'0 20px'},disabled:p.disabled,onClick:()=>emit('next')},[p.label,' →'])])})
const router=useRouter(),route=useRoute(),course=reactive(structuredClone(queueStudyCourse))
const {courses,getCourse,loadPublishedCourses}=useMathThinkingStudyCatalog()
const {state,syncStatus,ensureStudyCourse,updateStudyProgress,recordStudyPracticeAttempt,completeStudyLevel,completeStudyCourse}=useMathThinkingProgress()
const phases:Array<{id:ThinkingStudyPhase,label:string,note:string}>=[{id:'explanation',label:'知识讲解',note:'把概念说清楚'},{id:'example',label:'例题精讲',note:'看懂每一步'},{id:'practice',label:'分层练习',note:'完成 4 级练习'},{id:'feedback',label:'学习反馈',note:'看记录和建议'}]
const phase=ref<ThinkingStudyPhase>('explanation'),explanationProgress=ref(0),exampleProgress=ref(0),levelIndex=ref(0),questionIndex=ref(0),answer=ref(''),submitted=ref(false),hintShown=ref(false),questionStartedAt=ref(Date.now()),copied=ref(false)
const record=computed(()=>state.value.cardCourseRecords[course.id]?.study)
const phaseIndex=computed(()=>phases.findIndex(item=>item.id===phase.value))
const courseNumber=computed(()=>Math.max(1,courses.value.findIndex(item=>item.id===course.id)+1))
const activeLevel=computed(()=>course.levels[levelIndex.value].id)
const activeLevelLabel=computed(()=>course.levels[levelIndex.value].label)
const levelQuestions=computed(()=>course.questions.filter(item=>item.level===activeLevel.value))
const currentQuestion=computed(()=>levelQuestions.value[questionIndex.value])
const questionPosition=computed(()=>questionIndex.value+1)
const attempts=computed(()=>record.value?.practiceAttempts??{})
const completedLevels=computed(()=>record.value?.completedLevels??[])
const answeredCount=computed(()=>course.questions.filter(item=>attempts.value[item.id]?.correct).length)
const isCorrect=computed(()=>answer.value===currentQuestion.value.answer)
const firstTryCount=computed(()=>Object.values(attempts.value).filter(item=>item.correct&&item.attempts===1).length)
const independentCount=computed(()=>Object.values(attempts.value).filter(item=>item.correct&&!item.hintUsed).length)
const totalMinutes=computed(()=>Math.max(1,Math.round(Object.values(attempts.value).reduce((sum,item)=>sum+item.durationSeconds,0)/60)))
const masteryScore=computed(()=>Math.round((answeredCount.value/course.questions.length)*70+(firstTryCount.value/course.questions.length)*15+(independentCount.value/course.questions.length)*15))
const progressPercent=computed(()=>Math.round((explanationProgress.value/course.explanation.length*25)+(exampleProgress.value/course.example.steps.length*25)+(answeredCount.value/course.questions.length*50)))
const syncLabel=computed(()=>syncStatus.value==='synced'?'学习记录已同步':syncStatus.value==='syncing'?'正在同步学习记录…':syncStatus.value==='offline'?'当前离线，记录已保存在本机':'学习记录已保存在本机')
const nextPracticeLabel=computed(()=>questionIndex.value<levelQuestions.value.length-1?'下一题':levelIndex.value<course.levels.length-1?'完成本层，进入下一层':'完成练习，查看反馈')
const mistakeSummary=computed(()=>{const counts=new Map<string,number>();Object.values(attempts.value).forEach(item=>{if(item.mistakeType)counts.set(item.mistakeType,(counts.get(item.mistakeType)??0)+1)});return [...counts.entries()].map(([type,count])=>({type,count,label:course.mistakeLabels[type]??type})).sort((a,b)=>b.count-a.count)})
const mainMistakeLabel=computed(()=>mistakeSummary.value[0]?.label??'暂未发现明显薄弱点')
const childFeedback=computed(()=>masteryScore.value>=90?`你已经掌握了“${course.title}”的核心方法，还能独立完成变式题。继续保持先说方法、再写答案的好习惯。`:masteryScore.value>=70?`“${course.title}”的基本方法已经掌握，再练一练条件换说法的题，会更加稳定。`:`先别急着追求速度。回到讲解部分，按“${course.method[0]?.title??'读清条件'}”这一步重新做起。`)
const parentFeedback=computed(()=>`孩子完成了“${course.title}”学习，共做对 ${answeredCount.value}/${course.questions.length} 题，其中 ${firstTryCount.value} 题一次完成、${independentCount.value} 题未使用提示。${mistakeSummary.value.length?`主要需要关注“${mainMistakeLabel.value}”。`:'目前没有集中出现的错误类型。'}本课目标是“${course.goals[0]}”，建议让孩子先口头讲清方法，再进行少量同类练习。`)
const homeSuggestion=computed(()=>`请孩子用自己的话说出“${course.method[0]?.detail??course.subtitle}”，再口头完成2道同类题。若再次出现“${mainMistakeLabel.value}”，回看例题的对应步骤，不需要追求题量。`)

function openPhase(target:ThinkingStudyPhase){const targetIndex=phases.findIndex(item=>item.id===target);if(targetIndex>0&&explanationProgress.value<course.explanation.length)return;if(targetIndex>1&&exampleProgress.value<course.example.steps.length)return;if(target==='feedback'&&answeredCount.value<course.questions.length)return;phase.value=target;updateStudyProgress(course.id,{phase:target});if(target==='practice')loadQuestion();if(target==='feedback')completeStudyCourse(course.id)}
function readExplanation(index:number){explanationProgress.value=Math.max(explanationProgress.value,index+1);updateStudyProgress(course.id,{explanationProgress:explanationProgress.value})}
function revealExample(index:number){if(index<=exampleProgress.value){exampleProgress.value=Math.max(exampleProgress.value,index+1);updateStudyProgress(course.id,{phase:'example',exampleProgress:exampleProgress.value})}}
function selectLevel(index:number){if(index>0&&!completedLevels.value.includes(course.levels[index-1].id))return;levelIndex.value=index;questionIndex.value=0;loadQuestion()}
function loadQuestion(){const saved=attempts.value[currentQuestion.value.id];answer.value=saved?.answer??'';submitted.value=Boolean(saved?.answer);hintShown.value=Boolean(saved?.hintUsed);questionStartedAt.value=Date.now()}
function chooseAnswer(value:string){answer.value=value;submitted.value=false}
function showHint(){hintShown.value=true}
function mistakeType(){const question=currentQuestion.value;if(question.type==='choice')return question.options?.find(item=>item.id===answer.value)?.mistakeType??question.defaultMistakeType??null;return question.defaultMistakeType??null}
function submitAnswer(){if(!answer.value)return;submitted.value=true;recordStudyPracticeAttempt(course.id,currentQuestion.value.id,answer.value,isCorrect.value,hintShown.value,Math.max(1,Math.round((Date.now()-questionStartedAt.value)/1000)),isCorrect.value?null:mistakeType())}
function nextQuestion(){if(!submitted.value||!isCorrect.value)return;if(questionIndex.value<levelQuestions.value.length-1){questionIndex.value++;loadQuestion();return}completeStudyLevel(course.id,activeLevel.value);if(levelIndex.value<course.levels.length-1){levelIndex.value++;questionIndex.value=0;loadQuestion();return}openPhase('feedback')}
async function copyFeedback(){await navigator.clipboard?.writeText(parentFeedback.value);copied.value=true;setTimeout(()=>copied.value=false,1500)}
function restartPractice(){phase.value='practice';levelIndex.value=0;questionIndex.value=0;loadQuestion()}
onMounted(async()=>{await loadPublishedCourses();const courseId=String(route.params.courseId||'queue');const loaded=getCourse(courseId);if(loaded)Object.assign(course,structuredClone(loaded));const saved=ensureStudyCourse(course.id);explanationProgress.value=Math.min(saved.explanationProgress,course.explanation.length);exampleProgress.value=Math.min(saved.exampleProgress,course.example.steps.length);phase.value=saved.phase;if(phase.value==='feedback'&&answeredCount.value<course.questions.length)phase.value='practice';const firstOpen=course.levels.findIndex(level=>!saved.completedLevels.includes(level.id));levelIndex.value=firstOpen<0?0:firstOpen;loadQuestion()})
</script>

<style scoped>
.study-shell{--ink:#182a35;--blue:#214f65;--red:#c94f3d;--gold:#d9a633;--paper:#fffdf7;--line:#ded7ca;min-height:100dvh;padding-bottom:70px;color:var(--ink);background:#f1eee7;font-family:"Noto Serif SC","Songti SC",serif}.course-head{position:relative;max-width:1160px;margin:18px auto 0;padding:30px 42px 32px;border-top:7px solid var(--red);color:#fff;background:var(--ink);box-shadow:0 13px 0 #d8d1c5}.course-head:after{position:absolute;right:34px;bottom:-18px;width:110px;height:36px;background:#d9a633;content:"";transform:rotate(-2deg);opacity:.9}.course-index{color:#e5bd5b;font:700 10px/1.4 sans-serif;letter-spacing:.16em}.course-title{display:flex;align-items:end;justify-content:space-between;gap:30px}.course-title span{font:700 9px sans-serif;letter-spacing:.18em;opacity:.45}.course-title h1{margin:4px 0 0;color:#fff;font-size:46px;letter-spacing:.08em}.course-title p{margin:4px 0 0;color:#ffffffa8;font-size:13px}.course-title dl{display:grid;grid-template-columns:repeat(3,1fr);min-width:330px;margin:0;border-top:1px solid #ffffff2d}.course-title dl div{padding:12px 8px 0;border-right:1px solid #ffffff2d}.course-title dt{color:#ffffff70;font:700 8px sans-serif}.course-title dd{margin:4px 0 0;color:#fff;font:700 11px sans-serif}.phase-nav{display:grid;max-width:1080px;grid-template-columns:repeat(4,1fr);gap:0;margin:35px auto 24px;border:1px solid #d5cec2;background:#f8f5ee}.phase-nav button{display:flex;min-height:70px;align-items:center;gap:12px;padding:12px 18px;border:0;border-right:1px solid #d5cec2;color:#77736d;background:transparent;text-align:left}.phase-nav button:last-child{border:0}.phase-nav b{display:grid;min-width:30px;height:30px;place-items:center;border:1px solid #bbb4a9;border-radius:50%;font:800 10px sans-serif}.phase-nav strong,.phase-nav small{display:block}.phase-nav strong{font-size:13px}.phase-nav small{margin-top:3px;font:400 8px sans-serif}.phase-nav .active{color:white;background:var(--blue)}.phase-nav .active b{border-color:var(--gold);color:var(--ink);background:var(--gold)}.phase-nav .done b{border-color:#739584;color:white;background:#739584}.study-layout{display:grid;max-width:1160px;grid-template-columns:minmax(0,1fr) 250px;align-items:start;gap:22px;margin:auto}.paper{min-height:780px;padding:42px clamp(24px,5vw,58px);border:1px solid var(--line);background-color:var(--paper);background-image:linear-gradient(#214f650a 1px,transparent 1px);background-size:100% 32px;box-shadow:0 20px 50px #36332912}.page-title{display:flex;align-items:center;gap:18px;margin-bottom:35px;padding-bottom:22px;border-bottom:3px double #b8b1a6}.page-title>b{display:grid;width:56px;height:56px;place-items:center;color:#fff;background:var(--red);font:900 19px Georgia,serif}.page-title span{color:var(--red);font:800 9px sans-serif;letter-spacing:.15em}.page-title h2{margin:4px 0 2px;font-size:27px}.page-title p{margin:0;color:#7d7770;font:400 10px sans-serif}.explain-block{position:relative;display:grid;grid-template-columns:42px 1fr auto;gap:18px;margin:0 0 18px;padding:22px;border:1px solid #ded7ca;background:#fff;opacity:.45}.explain-block.read,.explain-block:has(button){opacity:1}.block-number{color:#b8afa3;font:900 20px Georgia,serif}.explain-block h3{margin:0;font-size:18px}.explain-block div>strong{display:block;margin:4px 0 12px;color:var(--blue);font-size:12px}.explain-block p{margin:8px 0;color:#514e49;font-size:12px;line-height:1.9}.explain-block blockquote{margin:14px 0 0;padding:9px 13px;border-left:4px solid var(--gold);background:#fbf3d9;font-size:12px;font-weight:700}.explain-block>button{align-self:center;padding:9px 12px;border:1px solid var(--blue);color:var(--blue);background:white;font:700 9px sans-serif}.explain-block>span{align-self:center;color:#6e917b;font:700 9px sans-serif}.distinction{margin:34px 0}.distinction h3{font-size:17px}.distinction>div{display:grid;grid-template-columns:repeat(3,1fr);gap:9px}.distinction article{padding:15px;border-top:4px solid var(--blue);background:#f3f0e9}.distinction strong{color:var(--red);font-size:13px}.distinction p{min-height:35px;margin:7px 0;font-size:10px}.distinction small{color:#777;font:400 8px sans-serif}.method-note{display:grid;grid-template-columns:160px 1fr;padding:23px;color:#fff;background:var(--ink)}.method-note header span{color:var(--gold);font:800 8px sans-serif}.method-note h3{margin:5px 0;font-size:20px}.method-note ol{display:grid;grid-template-columns:1fr 1fr;gap:13px;margin:0;padding:0;list-style:none}.method-note li{display:flex;gap:9px}.method-note li>b{display:grid;min-width:27px;height:27px;place-items:center;border:1px solid #ffffff55;border-radius:50%;font:800 9px sans-serif}.method-note strong,.method-note p{display:block;margin:0}.method-note strong{font-size:11px}.method-note p{margin-top:2px;color:#ffffff99;font:400 8px sans-serif}.footer-action{display:flex;align-items:center;justify-content:space-between;margin-top:30px;padding-top:18px;border-top:1px dashed #bdb5aa}.footer-action span{color:#817b72;font:400 9px sans-serif}.footer-action button,.finish-actions button{min-height:var(--touch-target);padding:0 20px;border:0;color:#fff;background:var(--red);font-weight:800}.footer-action button:disabled{background:#bbb5ab}.example-stem{padding:25px;border-left:7px solid var(--gold);background:#f3f0e9}.example-stem>span{color:var(--red);font:800 9px sans-serif}.example-stem p{margin:8px 0;font-size:14px}.example-stem h3{margin:0;font-size:19px}.example-steps{display:grid;gap:9px;margin:25px 0;padding:0;list-style:none}.example-steps li{border:1px solid #ded7ca;background:#fff}.example-steps button{display:grid;width:100%;grid-template-columns:34px 1fr auto;align-items:center;gap:10px;padding:12px;border:0;background:none;text-align:left}.example-steps button>b{display:grid;width:30px;height:30px;place-items:center;border-radius:50%;background:#e9e4dc;font:800 10px sans-serif}.example-steps button span{font-weight:800}.example-steps button em{color:#888;font:400 8px sans-serif}.example-steps li>p{margin:0;padding:2px 56px 16px;font-size:12px;line-height:1.8}.example-steps .open{border-color:#7c9bab;background:#f2f7f8}.example-steps .open button>b{color:#fff;background:var(--blue)}.example-answer{padding:20px;color:#fff;background:var(--blue)}.example-answer span,.example-answer strong{display:block}.example-answer span{color:#e7c56c;font:800 8px sans-serif}.example-answer strong{margin:6px 0;font-size:23px}.example-answer p{margin:0;color:#ffffffb0;font-size:10px}.level-tabs{display:grid;grid-template-columns:repeat(4,1fr);margin-bottom:20px;border:1px solid #d8d1c6}.level-tabs button{display:flex;align-items:center;gap:8px;padding:11px;border:0;border-right:1px solid #ddd5ca;background:#f8f5ef;text-align:left}.level-tabs button:last-child{border:0}.level-tabs b{display:grid;min-width:25px;height:25px;place-items:center;border-radius:50%;background:#e2dcd2;font:800 8px sans-serif}.level-tabs strong,.level-tabs small{display:block}.level-tabs strong{font-size:10px}.level-tabs small{margin-top:2px;color:#888;font:400 7px sans-serif}.level-tabs .active{color:white;background:var(--blue)}.level-tabs .active small{color:#ffffff99}.level-tabs .active b{color:var(--ink);background:var(--gold)}.level-tabs .done:not(.active) b{color:#fff;background:#75947f}.question-card{padding:27px;border:1px solid #d9d1c5;background:#fff}.question-card>header{display:flex;justify-content:space-between;color:var(--red);font:800 9px sans-serif}.question-context{margin:25px 0 6px;color:#4a4844;font-size:14px}.question-card>h3{margin:0 0 22px;font-size:22px}.answer-options{display:grid;gap:8px}.answer-options button{display:flex;align-items:center;gap:10px;min-height:47px;padding:0 14px;border:1px solid #ddd5ca;background:#faf8f3;text-align:left;font-weight:700}.answer-options i{width:16px;height:16px;border:1px solid #aaa;border-radius:50%}.answer-options .selected{border-color:var(--blue);background:#edf4f6}.answer-options .selected i{border:5px solid var(--blue)}.number-answer{display:flex;max-width:330px;align-items:center;gap:10px;padding:12px 15px;background:#f3f0e9}.number-answer span{font-size:11px;font-weight:800}.number-answer input{width:100px;border:0;border-bottom:2px solid var(--blue);background:transparent;padding:7px;text-align:center;font:900 20px Georgia,serif;outline:0}.number-answer b{font-size:10px}.question-tools{display:flex;justify-content:space-between;gap:10px;margin-top:20px}.question-tools button{min-height:var(--touch-target);padding:0 13px;border:1px solid #d8d0c5;color:#706b64;background:white;font-size:9px}.question-tools .submit{border-color:var(--blue);color:white;background:var(--blue);font-weight:800}.question-tools .submit:disabled{opacity:.35}.answer-feedback{margin-top:18px;padding:17px;border-left:5px solid var(--red);background:#fbefeb}.answer-feedback.correct{border-color:#72927d;background:#edf5ef}.answer-feedback header{display:flex;align-items:center;gap:12px}.answer-feedback header>b{display:grid;min-width:31px;height:31px;place-items:center;border-radius:50%;color:#fff;background:var(--red)}.answer-feedback.correct header>b{background:#72927d}.answer-feedback header strong,.answer-feedback header p{display:block;margin:0}.answer-feedback header p{color:#777;font-size:9px}.answer-feedback ol{margin:15px 0 7px;padding-left:22px;font-size:11px;line-height:1.9}.answer-feedback>p{margin:0;font-weight:800}.result-hero{display:grid;grid-template-columns:170px 1fr;align-items:center;padding:24px;color:#fff;background:var(--blue)}.result-hero div{text-align:center}.result-hero span{display:block;color:#e6c36a;font:800 8px sans-serif}.result-hero strong{font:900 60px Georgia,serif}.result-hero small{color:#ffffff88}.result-hero>p{padding-left:25px;border-left:1px solid #ffffff30;font-size:13px;line-height:1.9}.result-metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin:17px 0}.result-metrics article{padding:15px;background:#f0ede6}.result-metrics span,.result-metrics b{display:block}.result-metrics span{color:#777;font:400 8px sans-serif}.result-metrics b{margin-top:5px;font-size:16px}.diagnosis-panel,.parent-feedback{margin-top:18px;border:1px solid #d8d0c5;background:#fff}.diagnosis-panel header{padding:17px 20px;border-bottom:1px solid #ddd5ca}.diagnosis-panel header span,.parent-feedback header span{color:var(--red);font:800 8px sans-serif}.diagnosis-panel h3{margin:4px 0 0;font-size:18px}.diagnosis-panel>div{padding:14px 20px}.diagnosis-panel p{display:flex;justify-content:space-between;margin:0;padding:8px 0;border-bottom:1px dashed #ddd5ca;font-size:10px}.no-mistake{color:#6f746e;font-size:10px}.parent-feedback header{display:flex;align-items:center;justify-content:space-between;padding:13px 18px;color:#fff;background:var(--ink)}.parent-feedback header button{border:0;color:var(--gold);background:none;font:800 8px sans-serif}.parent-feedback>p{margin:0;padding:20px;font-size:12px;line-height:2}.parent-feedback footer{display:grid;grid-template-columns:90px 1fr;padding:14px 20px;background:#fbf2d8;font-size:10px}.finish-actions{display:flex;justify-content:flex-end;gap:8px;margin-top:20px}.finish-actions button{border:1px solid #ccc;color:var(--ink);background:white}.finish-actions .primary{border-color:var(--red);color:white;background:var(--red)}.study-aside{position:sticky;top:16px;padding:22px;border-top:6px solid var(--gold);background:var(--ink);color:#fff}.study-aside>span{color:#ffffff78;font:800 8px sans-serif}.study-aside>h2{margin:4px 0;color:#fff;font:900 40px Georgia,serif}.progress{height:5px;background:#ffffff20}.progress i{display:block;height:100%;background:var(--gold);transition:.3s}.study-aside dl{margin:19px 0}.study-aside dl div{display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid #ffffff1d}.study-aside dt{color:#ffffff88;font:400 9px sans-serif}.study-aside dd{margin:0;font:800 10px sans-serif}.study-aside section{padding:14px;background:#ffffff0c}.study-aside section>strong{color:var(--gold);font-size:10px}.study-aside section p{position:relative;margin:8px 0;padding-left:13px;color:#ffffffb5;font-size:9px}.study-aside section p:before{position:absolute;left:0;content:'—'}.study-aside footer{margin-top:15px;color:#ffffff69;font:400 8px sans-serif}
@media(max-width:900px){.course-head{margin-top:0}.study-layout{grid-template-columns:1fr}.study-aside{position:static}.phase-nav{margin-left:12px;margin-right:12px}.study-layout{margin:0 12px}.course-title dl{min-width:270px}.distinction>div{grid-template-columns:1fr}.method-note{grid-template-columns:1fr}.method-note ol{margin-top:18px}}
@media(max-width:620px){.course-head{padding:24px 19px}.course-title{display:block}.course-title h1{font-size:35px}.course-title dl{margin-top:22px;min-width:0}.phase-nav{grid-template-columns:1fr 1fr}.phase-nav button{border-bottom:1px solid #d5cec2}.paper{padding:28px 14px}.page-title{align-items:flex-start}.page-title>b{width:45px;height:45px}.page-title h2{font-size:22px}.explain-block{grid-template-columns:30px 1fr}.explain-block>button,.explain-block>span{grid-column:2}.method-note ol{grid-template-columns:1fr}.level-tabs{grid-template-columns:1fr 1fr}.question-card{padding:20px 14px}.result-hero{grid-template-columns:1fr}.result-hero>p{margin:16px 0 0;padding:15px 0 0;border-top:1px solid #ffffff30;border-left:0}.result-metrics{grid-template-columns:1fr 1fr}.parent-feedback footer{grid-template-columns:1fr;gap:5px}.footer-action{align-items:flex-end;gap:10px}.footer-action span{max-width:120px}.question-tools{align-items:flex-start;flex-direction:column}.question-tools button{width:100%}}
</style>
