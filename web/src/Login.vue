<script setup lang="ts">
import {ref} from 'vue'
import {BookOpen,ArrowRight,UserRound,LockKeyhole,Eye,EyeOff} from 'lucide-vue-next'
import {api} from './api'
const props=defineProps<{cap:any,mobile?:boolean}>()
const emit=defineEmits(['signed'])
const name=ref(''),password=ref(''),code=ref(''),repeat=ref(''),msg=ref(''),show=ref(false),mode=ref('login'),busy=ref(false)
function switchTo(m:string){mode.value=m;password.value='';repeat.value='';msg.value='';code.value=''}
async function submit(){
 if(busy.value)return
 busy.value=true;msg.value=''
 try{
 if(mode.value==='login'){await api('/auth/login',{identifier:name.value,password:password.value});emit('signed')}
 else{
 if(password.value!==repeat.value)throw Error('两次输入的密码不一致')
 await api('/auth/'+mode.value,{studentNo:name.value,password:password.value,newPassword:password.value,code:code.value})
 switchTo('login');msg.value='密码设置成功，请登录'
 }
 }catch(e:any){msg.value=e.message;password.value=''}finally{busy.value=false}
}
function demo(n:string,p:string){name.value=n;password.value=p;submit()}
</script>
<template><div class="login"><div class="login-shell">
<section class="splash"><div class="brand"><span class="logo"><BookOpen/></span>知序课堂</div>
<h1>Python 编程与<br/>数据分析基础</h1><p>沿着学习路径，和老师一起解决每个问题。</p></section>
<section class="login-form stack">
<div><h1>{{mode==='login'?'欢迎回来':mode==='activate'?'激活账号':'重置密码'}}</h1>
<p>{{mode==='login'?'登录你的课程空间':mode==='activate'?'使用教务管理员提供的激活码设置密码':'请联系管理员核验身份，领取一次性重置码'}}</p></div>
<label>{{mode==='login'?'账号':'学号或教职工号'}}<span class="input"><UserRound/><input autocomplete="username" v-model="name" :placeholder="mode==='login'?'学号、手机号或教职工号':'学号或教职工号'"/></span></label>
<input v-if="mode!=='login'" v-model="code" placeholder="一次性凭证"/>
<label>{{mode==='login'?'密码':'新密码'}}<span class="input"><LockKeyhole/><input v-model="password" :type="show?'text':'password'" autocomplete="current-password" placeholder="请输入密码" @keyup.enter="submit"/><button class="icon" @click="show=!show"><EyeOff v-if="show"/><Eye v-else/></button></span></label>
<input v-if="mode!=='login'" v-model="repeat" type="password" placeholder="再次输入密码，至少 8 位"/>
<div class="row" v-if="mode==='login'"><button class="link" @click="switchTo('activate')">首次激活</button><button class="link" @click="switchTo('reset')">忘记密码？</button></div>
<small v-if="msg" class="warn">{{msg}}</small>
<button class="btn large" :disabled="busy" @click="submit">{{mode==='login'?'登 录':'确认设置'}} <ArrowRight/></button>
<button class="link" v-if="mode!=='login'" @click="switchTo('login')">返回登录</button>
<div class="demo" v-else-if="cap.demo"><small>本地演示 · 快速体验</small><div class="row"><button @click="demo('2026001','Learn@123')">学生端</button><button @click="demo('T1001','Teach@123')">教师端</button><button @click="demo('admin','Admin@123')">管理端</button></div></div>
</section></div></div></template>
