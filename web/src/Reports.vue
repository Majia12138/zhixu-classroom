<script setup lang="ts">
import {inject,ref,computed} from 'vue'
import {root,pct,answer} from './api'
import {ArrowRight,Download,MessagesSquare,ClipboardList} from 'lucide-vue-next'
const {me,d,cid,teacher,chat,learn,assign,work}=inject<any>('course')
const uid=ref(0),search=ref(''),filter=ref(false)
const person=computed(()=>teacher.value?d.value.reports.find((a:any)=>a.uid===uid.value):d.value.reports[0])
const watch=computed(()=>d.value.reports.filter((r:any)=>r.watch.length||r.missed.length))
const errors=computed(()=>d.value.tasks.flatMap((t:any)=>{
 const a=t.rows.find((r:any)=>r.uid===person.value.uid)
 return a?.grade?t.questions.flatMap((q:any,i:number)=>a.scores[i]<q.points?[{q,task:t,row:a,i}]:[]):[]
}))
</script>
<template>
<div class="page-title"><div><h1>{{teacher?'班级学情':'学习报告'}}</h1><p>根据已发布成绩更新，未交和待批改的任务不计零分。</p></div><a v-if="teacher" class="soft" :href="root+'/export/'+cid"><Download/>导出成绩</a></div>
<div class="stack">
<section class="card stack" v-if="teacher"><div class="row"><h2>学生进展</h2><button class="soft" @click="filter=!filter">{{filter?'查看所有学生':'重点跟进 · '+watch.length}}</button></div>
<small>同一知识点连续两次低于 60%，或有逾期未交任务，列入跟进名单。</small><input v-model="search" placeholder="查找学生"/>
<div class="student-row" v-for="r in (filter?watch:d.reports).filter((s:any)=>s.name.includes(search))"><button class="link" @click="uid=r.uid">{{r.name}}</button><span>阶段 {{r.score??'—'}} 分</span><span>已交 {{r.complete}} / {{r.total}}</span><small class="grow">{{r.watch.map((k:string)=>d.nodes[k][0]).join('、')}} {{r.missed.length?'逾期 '+r.missed.length+' 项':''}}</small><button class="link" @click="chat('学习反馈',r.uid)">私聊</button><button class="soft" @click="assign(r.uid,r.watch[0]||r.plan.find((p:any)=>!p.passed)?.node||'group')">布置补练</button></div></section>
<section v-if="teacher&&!person" class="card"><h2>班级正确率</h2><p>有效答卷中答对的客观题次占比。点开任务可查看逐题统计。</p>
<div class="results muted"><span>任务</span><span>已交 / 应交</span><span>正确率</span><span class="last">批改</span></div>
<button class="results wide" v-for="t in d.tasks" @click="work(t)"><strong>{{t.title}}</strong><span>{{t.submitted}} / {{t.count}}</span><div>{{pct(t.accuracy)}}<div class="bar"><span :style="{width:(t.accuracy||0)+'%'}"></span></div></div><small class="last">{{t.pending}} 份待批</small></button></section>
<template v-if="person">
<section class="card stack"><div class="row"><h2>{{person.name}} · 当前学情</h2><button v-if="teacher" class="link" @click="uid=0">收起</button></div>
<div class="stats"><div><small>阶段成绩</small><h2>{{person.score??'—'}}</h2></div><div><small>任务完成率</small><h2>{{pct(person.rate)}}</h2></div><div><small>错题与失分</small><h2>{{errors.length}}</h2></div></div>
<h3>知识点掌握度</h3><div v-for="(v,k) in person.marks" class="metric"><span>{{d.nodes[k][0]}}</span><div class="meter"><div :style="{width:v+'%'}"></div></div><b>{{v}}%</b><small>{{person.change[k]!=null?(person.change[k]>=0?'+':'')+person.change[k]+' 个百分点':'首次评估'}}</small></div>
<p v-if="!Object.keys(person.marks).length">还没有测评记录。</p>
<div class="actions"><span class="pill" v-for="(v,k) in person.dimensions">{{k}} · {{v}} 分</span></div></section>
<section class="card stack"><h2>错题与改进建议</h2><p v-if="!errors.length">暂无已批改的错题。</p>
<div class="question" v-for="{q,task,row,i} in errors"><h3>{{q.text}}</h3><p>原回答　{{answer(q,row.answers[i])}}</p><p v-if="q.choices.length">正确答案　{{q.choices[q.correct]}}</p><p>{{q.explain}}</p><div class="callout">教师点评 · {{row.note}}</div>
<div class="actions"><button class="link" @click="teacher?assign(person.uid,q.node):learn(q.node)">{{teacher?'布置补练':'复习知识点'}}<ArrowRight/></button><button class="link" @click="chat((task.title+' · '+q.text).slice(0,180),teacher?person.uid:undefined)"><MessagesSquare/>{{teacher?'联系学生':'追问老师'}}</button></div></div></section>
</template>
<section class="card stack"><h2>每周学习快照</h2><details v-for="r in d.weekly"><summary>{{r.week}} · {{teacher?'班级均分':'阶段成绩'}} {{r.score??'—'}}</summary><p v-for="line in r.lines">{{line}}</p></details></section>
</div></template>
