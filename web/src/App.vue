<script setup lang="ts">
import {ref,computed,watch,provide,inject,onMounted,onUnmounted} from 'vue'
import {BookOpen,Home,Smartphone,Route,Radio,MessagesSquare,ClipboardList,ChartNoAxesCombined,LogOut,ChevronDown,Plus,Users,ArrowRight,GraduationCap,ContactRound,PanelLeft,WifiOff,X,Check,LibraryBig} from 'lucide-vue-next'
import {api,key,root} from './api'
import Login from './Login.vue'
import Study from './Study.vue'
import Talk from './Talk.vue'
import Tasks from './Tasks.vue'
import Reports from './Reports.vue'
import Admin from './Admin.vue'
import './style.css'

const props=defineProps<{mobile?:boolean}>()
const flash:any=inject('flash')
const me=ref<any>(),cid=ref(0),d=ref<any>(),ready=ref(false),cap=ref<any>({})
const teacher=computed(()=>me.value?.role==='teacher'),admin=computed(()=>me.value?.role==='admin')
const view=ref('首页'),modal=ref(''),invite=ref(new URLSearchParams(location.search).get("join")||''),joinInfo=ref<any>()
const talking=ref(0),task=ref(0),target=ref<any>(null),context=ref(''),node=ref(''),online=ref(false),busy=ref(false),time=ref(Date.now()/1000)
const nav=computed<any>(()=>admin.value?[['教务管理',ContactRound]]:[['首页',Home],[teacher.value?'课程管理':'学习路径',Route],['互动课堂',Radio],['答疑讨论',MessagesSquare],['作业测验',ClipboardList],[teacher.value?'班级学情':'学习报告',ChartNoAxesCombined]])
const unread=computed(()=>d.value?.threads.reduce((v:number,t:any)=>v+t.unread,0)||0)
const cls=computed(()=>me.value?.classes.find((c:any)=>c.id===cid.value))
const base=computed(()=>'/classes/'+cid.value)
let socket:WebSocket|undefined, reconnect:any, tick:any,poll:any,version=0,offset=0
function go(page:string){view.value=page;modal.value='';task.value=0;talking.value=0;context.value='';target.value=null;node.value='';window.scrollTo(0,0)}
function chat(label='',uid?:number){go('答疑讨论');context.value=label;target.value=uid;talking.value=-1}
function jump(t:any){go('答疑讨论');talking.value=t.id}
function work(t:any){go('作业测验');task.value=t.id}
function learn(k:string){go(teacher.value?'课程管理':'学习路径');node.value=k}
function assign(uid?:number,k?:string){go('作业测验');target.value=uid;node.value=k||'';task.value=-1}
function clear(){
 version++;clearTimeout(reconnect);socket?.close();socket=undefined;online.value=false;d.value=null;cid.value=0;me.value=null;go('首页')
}
async function load(){
 if(!cid.value)return
 const seq=++version
 const data=await api(base.value+'/state')
 if(seq===version){d.value=data;offset=data.serverTime-Date.now()/1000;time.value=data.serverTime}
}
async function run(fn:()=>Promise<any>,msg=''){
 if(busy.value)return
 busy.value=true
 try{const r=await fn();if(msg)flash(msg,'success');return r}
 catch(e:any){flash(e.message||'连接失败，请重试','error');if(cid.value)load().catch(()=>{})}
 finally{busy.value=false}
}
async function act(op:string,p:any={},msg=''){
 return run(async()=>{const id=key(),path=base.value+'/actions/'+op
 let result
 try{result=await api(path,p,'POST',id)}catch(e){if(e instanceof TypeError)result=await api(path,p,'POST',id);else throw e}
 await load();return result},msg)
}
function connect(){
 const ws=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+root+'/ws/'+cid.value)
 socket=ws
 ws.onopen=()=>online.value=true
 ws.onmessage=()=>{if(ws===socket)load().catch(()=>{})}
 ws.onclose=(e)=>{if(ws!==socket)return;online.value=false;if(e.code===4401)return clear();reconnect=setTimeout(connect,2500)}
}
async function select(id:number){
 clearTimeout(reconnect);socket?.close();socket=undefined;d.value=null;cid.value=Number(id);go('首页')
 if(id){await load();connect()}
}
async function init(){
 me.value=await api('/auth/me')
 await api('/auth/csrf')
 if(admin.value){go('教务管理');return}
 await select(me.value.classes[0]?.id||0)
 if(!teacher.value&&(invite.value||!cid.value))modal.value='加入班级'
}
async function join(){
 await run(async()=>{const r=await api('/join',{invite:invite.value,confirm:joinInfo.value?.id})
 if(!joinInfo.value){joinInfo.value=r;return}
 history.replaceState(null,'',location.pathname);invite.value='';joinInfo.value=null;me.value=await api('/auth/me');await select(r.id);flash("已加入 "+r.name,'success')})
}
function refresh(){if(!document.hidden&&cid.value)load().catch(()=>{})}
onMounted(async()=>{
 try{cap.value=await api('/auth/capabilities');await init()}catch(e:any){if(me.value)flash(e.message,'error')}finally{ready.value=true}
 tick=setInterval(()=>time.value=Date.now()/1000+offset,1000)
 poll=setInterval(()=>{if(socket?.readyState===1)socket.send("ping");refresh()},20000)
 window.addEventListener("session-lost",clear);document.addEventListener("visibilitychange",refresh)
})
onUnmounted(()=>{clear();clearInterval(tick);clearInterval(poll);document.removeEventListener("visibilitychange",refresh);window.removeEventListener("session-lost",clear)})
provide('course',{me,d,teacher,cid,view,base,time,busy,cap,act,load,run,go,chat,jump,work,learn,assign,talking,task,target,context,node,flash,cls,unread,modal})
</script>
<template>
<div class="zx" :class="{h5:mobile}">
<div v-if="!ready" class="loading">正在打开知序课堂…</div>
<Login v-else-if="!me" :cap="cap" :mobile="mobile" @signed="init"/>
<template v-else>
<aside class="side">
<div class="brand"><span class="logo"><BookOpen/></span>知序课堂</div>
<button class="course" @click="modal='我的班级'" v-if="!admin"><span class="course-icon"><GraduationCap/></span><span class="ellipsis">{{cls?.name||'选择班级'}}</span><ChevronDown :size="16"/></button>
<small class="menu-title">工作空间</small>
<nav><button v-for="[page,Icon] in nav" :key="page" :class="{active:page===view}" @click="go(page)"><component :is="Icon"/><span>{{page}}</span><b v-if="page==='答疑讨论'&&unread">{{unread}}</b><i v-else-if="page==='互动课堂'&&d?.live"></i></button></nav>
<div class="side-end"><button class="user" @click="modal='个人中心'"><span class="avatar">{{me.name[0]}}</span><span>{{me.name}}<small>{{teacher?'教师':admin?'管理员':'学生'}}端</small></span></button><button class="icon" title="退出登录" @click="modal='退出登录'"><LogOut/></button></div>
</aside>
<section class="main">
<header><button class="mobile-avatar avatar" @click="modal='个人中心'">{{me.name[0]}}</button><span class="head-course">Python 编程与数据分析基础</span><span class="term" v-if="cls">{{cls.term}}</span><strong class="mobile-head">{{view==='首页'?'知序课堂':view}}</strong>
<div class="grow"></div>
<button class="link phone-entry" v-if="cap.mobileUrl&&!mobile" @click="modal='手机访问'"><Smartphone/>手机访问</button><span v-if="cid&&!online" class="muted"><WifiOff :size="16"/> 重连中</span>
<button class="ghost" v-if="!admin" @click="modal='我的班级'"><Users/> <span>{{cls?.name||'我的班级'}}</span><ChevronDown :size="15"/></button>
</header>
<main :key="cid">
<Admin v-if="admin"/>
<div v-else-if="!cid" class="card empty">暂无班级，请联系管理员登记名单。<button v-if="!teacher" class="btn" @click="modal='加入班级'">加入班级</button></div>
<div v-else-if="!d" class="loading">加载课程中…</div>
<Study v-else-if="['首页','学习路径','课程管理'].includes(view)" :key="view"/>
<Talk v-else-if="['互动课堂','答疑讨论'].includes(view)" :key="view"/>
<Tasks v-else-if="view==='作业测验'"/>
<Reports v-else/>
</main>
</section>
<div class="veil" v-if="modal" @click.self="modal=''"><section class="dialog stack"><div class="row"><h2>{{modal}}</h2><button class="icon" @click="modal=''"><X/></button></div>
<template v-if="modal==='手机访问'"><div class="center"><img class="qr" :src="root+'/mobile-qr'"/><h3>{{cap.mobileUrl}}</h3><p>连接同一 Wi-Fi，扫码打开手机网页。扫码后仍须使用自己的账号登录。</p><p v-if="/localhost|127\.0\.0\.1/.test(cap.mobileUrl)">本机模式下，请用 start.cmd 启动局域网访问。</p></div></template>
<template v-if="modal==='个人中心'"><h3>{{me.name}}</h3><span>手机号 · {{me.phone||'未绑定'}}</span><p>如需绑定或更换手机号，请联系教务管理员核验身份。</p><button class="btn" @click="modal='退出登录'">退出登录</button></template>
<template v-if="modal==='退出登录'"><p>退出当前设备上的账号？其他设备仍可继续使用。</p><button class="btn" @click="run(async()=>{await api('/auth/logout',{});clear()})">确认退出</button></template>
<template v-if="modal==='我的班级'"><button class="line" v-for="c in me.classes" @click="select(c.id)">{{c.name}} · {{c.term}} <Check v-if="cid===c.id"/></button>
<button v-if="!teacher" class="btn" @click="modal='加入班级'"><Plus/>加入班级</button>
<template v-else-if="d"><div class="center"><img class="qr" :src="root+base+'/qr?v='+d.invite"/><h2>{{d.invite}}</h2><p>名单内学生可扫码或输入邀请码</p><small>{{cap.mobileUrl}}</small></div><button class="soft" @click="modal='重置邀请码'">重置邀请码</button></template></template>
<template v-if="modal==='重置邀请码'"><p>原二维码和邀请码将同时失效。</p><button class="btn" @click="act('invite').then(()=>modal='我的班级')">确认重置</button></template>
<template v-if="modal==='加入班级'"><input v-model="invite" @input="joinInfo=null" placeholder="输入教师提供的邀请码"/><p v-if="joinInfo">{{joinInfo.name}} · {{joinInfo.teacher}}</p><button class="btn" @click="join">{{joinInfo?'确认加入':'查找班级'}}</button></template>
</section></div>
</template>
</div>
</template>
