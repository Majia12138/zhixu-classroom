<script setup lang="ts">
import {NativeField} from "./Native"
import {inject,ref,computed,watch,nextTick} from 'vue'
import {MessagesSquare,Send,CheckCheck,Radio,Plus,X,ChevronLeft,Users,Dices,Hand,Pin,LockKeyhole,Check,ArrowRight} from 'lucide-vue-next'
import {api,dt} from './api'
const {me,d,teacher,view,act,base,run,load,talking,context,target,time,chat,go,assign,cap,flash}=inject<any>('course')
const live=computed(()=>d.value.live),room=view.value==='互动课堂'
const topic=ref('数据清洗与分组统计'),asset=ref<number|null>(null),minutes=ref(15),prompt=ref('缺考和零分在计算均值时应怎样处理？'),seconds=ref(30)
const scope=ref(room?'class':d.value.threads.find((t:any)=>t.id===talking.value)?.scope||'private')
const list=computed(()=>d.value.threads.filter((t:any)=>t.scope===scope.value&&(!room||t.lesson===live.value?.id)))
const thread=computed(()=>list.value.find((t:any)=>t.id===talking.value))
const text=ref(''),search=ref(''),filter=ref(false),confirm=ref(false),log=ref(),follow=ref(true),manual=ref(1)
const material=computed(()=>d.value.resources.find((a:any)=>a.id===live.value?.asset)?.body.split('\n---\n')||[])
const page=computed(()=>follow.value?live.value?.page:manual.value)
const last=computed(()=>thread.value?.messages.at(-1))
const race=computed(()=>live.value?.activities.find((a:any)=>a.mode==='race'&&!a.winner&&a.ends>time.value))
const found=computed(()=>list.value.filter((t:any)=>(!filter.value||!t.resolved)&&(t.context+t.name+t.messages.map((m:any)=>m.text).join('')).includes(search.value)))
const drafts=new Map<string,string>()
function change(id:number,mode=scope.value){
 drafts.set(scope.value+talking.value,text.value)
 scope.value=mode;talking.value=id;text.value=drafts.get(mode+id)||'';context.value='';target.value=null
}
function newThread(){change(-1);context.value=room?live.value.title+' · 第 '+page.value+' 页':''}
if(talking.value===0&&innerWidth>760&&list.value.length)talking.value=list.value[0].id
if(teacher.value&&talking.value===-1&&!target.value)target.value=d.value.reports[0]?.uid
async function send(){
 if(!text.value.trim())return
 const id=talking.value
 const result=await act(id===-1?'ask':'reply',{text:text.value,thread:id,context:context.value,scope:scope.value,uid:target.value,lesson:live.value?.id})
 if(result){text.value='';drafts.delete(scope.value+id);talking.value=result.thread}
}
function toggle(op:string){act(op,{thread:talking.value,last:last.value?.id})}
function classroom(op:string,extra={}){return act(op,{title:topic.value,asset:asset.value,minutes:minutes.value,lesson:live.value?.id,prompt:prompt.value,seconds:seconds.value,...extra})}
async function setPage(to:number){
 if(teacher.value)await classroom("page",{page:to})
 else{follow.value=false;manual.value=to}
}
watch(()=>[last.value?.id,talking.value].join('-'),async()=>{
 await nextTick()
 if(log.value)log.value.scrollTop=log.value.scrollHeight
 if(thread.value?.unread&&!document.hidden)api(base.value+'/actions/seen',{thread:talking.value,last:last.value.id}).catch(()=>{})
},{immediate:true})
watch(()=>live.value?.id,()=>{if(room){change(0);confirm.value=false}})
</script>
<template>
<div class="page-title"><div><h1>{{view}}</h1><p>{{room?'跟随课堂进度，参与提问与抢答。':'问题、回复和追问保存在同一段对话中。'}}</p></div>
<button class="btn" v-if="!room||live" @click="newThread"><Plus/>{{room?'课堂发言':scope==='discussion'?'发起讨论':teacher?'联系学生':'向老师提问'}}</button></div>
<div class="card empty stack" v-if="room&&!live"><span class="tile"><Radio/></span><h2>{{teacher?'开启一堂新课':'老师还没有开课'}}</h2>
<template v-if="teacher"><label>课堂主题<input v-model="topic"/></label><label>同步讲义<select v-model="asset"><option :value="null">不使用讲义</option><option v-for="a in d.resources" :value="a.id">{{a.title}}</option></select></label><label>签到时长（分钟）<input type="number" v-model.number="minutes" min="1" max="180"/></label><button class="btn" @click="classroom('start')">开始上课</button></template>
<template v-else><p>开课后页面将自动更新，你也可以先向老师提问。</p><button class="btn" @click="chat()">发起私聊</button></template></div>
<template v-else>
<div v-if="room" class="card stack block">
<div class="row"><div><h2>{{live.title}}</h2><p>{{live.signs}} / {{d.size}} 已签到 · {{time<live.sign_until?dt(live.sign_until)+' 前可签到':'签到已结束'}}</p></div>
<button v-if="teacher" class="soft" @click="confirm?classroom('end'):confirm=true">{{confirm?'确认下课':'结束课堂'}}</button>
<button v-else class="btn" :disabled="live.signed||time>=live.sign_until" @click="classroom('sign')">{{live.signed?'已签到':'立即签到'}}</button></div>
<div v-if="material.length"><pre class="paper">{{material[page-1]}}</pre><div class="row"><button class="link" :disabled="page===1" @click="setPage(page-1)">上一页</button>第 {{page}} / {{material.length}} 页<button v-if="!teacher&&!follow" class="link" @click="follow=true">跟随教师</button><button class="link" :disabled="page>=material.length" @click="setPage(page+1)">下一页</button></div></div>
<template v-if="teacher"><small>出席名单 · {{live.present.join('、')||'等待学生签到'}}</small><input v-model="prompt" placeholder="输入课堂提问"/><div class="actions"><button class="btn" @click="classroom('draw')"><Dices/>抽签提问</button><button class="soft" @click="classroom('resetDraw')">重置第 {{live.round}} 轮</button><select class="short" v-model="seconds"><option v-for="n in [15,30,60,120]" :value="n">{{n}} 秒</option></select><button class="btn" :disabled="!!race" @click="classroom('race')"><Hand/>发起抢答</button><button class="link" @click="assign()">发布练习</button></div></template>
<div v-for="a in live.activities.slice(0,4)" class="callout row"><div><small>{{a.mode==='draw'?'抽签提问':'限时抢答'}} · {{a.winner?'获答者 '+a.winner:a.ends>time?Math.ceil(a.ends-time)+' 秒':'无人抢答'}}</small><h3>{{a.prompt}}</h3></div><button class="btn" v-if="!teacher&&a.id===race?.id" @click="classroom('buzz',{activity:a.id})">立即抢答</button><button class="soft" v-if="a.mine" @click="newThread();context=a.prompt.slice(0,180)">回答问题</button></div>
</div>
<div class="tabs" v-if="!room"><button :class="{active:scope==='private'}" @click="change(0,'private')"><LockKeyhole/>师生私聊</button><button :class="{active:scope==='discussion'}" @click="change(0,'discussion')"><Users/>班级讨论区</button></div>
<section class="card messenger" :class="{reading:talking!==0}">
<div class="inbox"><div class="stack search"><input v-model="search" placeholder="搜索问题或回复"/><button class="link filter-btn" @click="filter=!filter">{{filter?"查看全部":"只看未解决"}}</button></div>
<button v-for="t in found" :class="{selected:t.id===talking}" @click="change(t.id)"><div class="row"><strong><Pin v-if="t.pinned"/>{{t.scope==='private'&&!teacher?d.teacher:t.name}}</strong><small>{{t.closed?'已关闭':t.resolved?'已解决':dt(t.messages.at(-1).created)}}</small></div><div class="ellipsis">{{t.context||t.messages[0].text}}</div><div class="row"><small class="ellipsis">{{t.messages.at(-1).text}}</small><i class="dot" v-if="t.unread"/></div></button>
<p v-if="!found.length" class="empty">暂时没有相关对话</p></div>
<div class="conversation" v-if="talking===-1||thread">
<div class="row chat-head"><button class="icon back" @click="change(0)"><ChevronLeft/></button>
<div class="grow"><h3>{{scope==='private'?(teacher?thread?.name||'联系学生':d.teacher):room?'课堂发言':'班级讨论'}}</h3><small>{{scope==='private'?'仅师生双方可见':'本班成员可见'}}{{thread?.resolved?' · 已解决':''}}</small></div>
<button v-if="thread?.owner===me.id" class="link" @click="toggle('resolve')">{{thread.resolved?'重新打开':'标记解决'}}</button><template v-if="teacher&&thread&&scope==='discussion'"><button class="link" @click="toggle('pin')">{{thread.pinned?'取消置顶':'置顶'}}</button><button class="link" @click="toggle('close')">{{thread.closed?'恢复':'关闭'}}</button></template></div>
<div class="chat-log" ref="log">
<div v-if="thread?.context" class="callout">相关内容 · {{thread.context}}</div>
<template v-if="!thread"><label v-if="teacher&&scope==='private'">接收学生<select v-model="target"><option v-for="s in d.reports" :value="s.uid">{{s.name}}</option></select></label><input v-model="context" placeholder="主题或课件位置（可选）" maxlength="180"/></template>
<div class="msg" v-for="m in thread?.messages" :class="{mine:m.uid===me.id&&!m.ai}"><small>{{m.name}}　{{dt(m.created)}}</small><div>{{m.text}}</div><small v-if="m.uid===me.id&&scope==='private'&&!m.ai">{{thread.delivered>=m.id?'已送达':'已发送'}}</small></div>
</div>
<div class="compose" v-if="!thread?.closed"><textarea v-model="text" rows="3" maxlength="2000" @keydown.ctrl.enter="send" placeholder="写下问题、代码或回复…"/><div class="row"><small>Ctrl + Enter 发送</small><button v-if="!teacher&&scope==='private'&&thread" class="link" @click="run(async()=>{await api(base+'/assist',{thread:thread.id});await load()})">课程助手</button><button class="btn" :disabled="!text.trim()" @click="send"><Send/>发送</button></div></div><p v-else class="empty">该讨论已关闭</p>
</div><div v-else class="empty center"><MessagesSquare/><p>选择对话，或发起新问题</p></div>
</section>
</template>
</template>
