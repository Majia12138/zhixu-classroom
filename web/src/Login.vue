<script setup lang="ts">
import { ref } from "vue"
import { BookOpen, Smartphone, ArrowRight, UserRound, LockKeyhole, Eye, EyeOff } from "lucide-vue-next"
import { api, root } from "./api"
const qr = ref(false)
const attending = new URLSearchParams(location.search).has("checkin")
const props = defineProps<{ cap: any; mobile?: boolean }>()
const emit = defineEmits(["signed"])
const name = ref(""),
  password = ref(""),
  code = ref(""),
  repeat = ref(""),
  msg = ref(""),
  show = ref(false),
  mode = ref("login"),
  busy = ref(false)
function switchTo(m: string) {
  mode.value = m
  password.value = ""
  repeat.value = ""
  msg.value = ""
  code.value = ""
}
async function submit() {
  if (busy.value) return
  busy.value = true
  msg.value = ""
  try {
    if (mode.value === "login") {
      await api("/auth/login", { identifier: name.value, password: password.value })
      emit("signed")
    } else {
      if (password.value !== repeat.value) throw Error("两次输入的密码不一致")
      await api("/auth/" + mode.value, {
        studentNo: name.value,
        password: password.value,
        newPassword: password.value,
        code: code.value,
      })
      switchTo("login")
      msg.value = "密码设置成功，请登录"
    }
  } catch (e: any) {
    msg.value = e.message
    password.value = ""
  } finally {
    busy.value = false
  }
}
function demo(n: string, p: string) {
  name.value = n
  password.value = p
  submit()
}
</script>
<template>
  <div class="login">
    <div class="login-shell">
      <section class="splash">
        <div class="brand">
          <span class="logo"><BookOpen /></span>知序课堂
        </div>
        <h1>Python 编程与<br />数据分析基础</h1>
        <p v-if="mobile">沿着学习路径，和老师一起解决每个问题。</p>
        <p v-else class="motto">自强不息　知行合一</p>
        <button v-if="!mobile && cap.mobileUrl" class="phone-link" @click="qr = true">
          <Smartphone />手机扫码访问
        </button>
      </section>
      <section class="login-form stack">
        <div>
          <h1>{{ mode === "login" ? "欢迎回来" : mode === "activate" ? "激活账号" : "重置密码" }}</h1>
          <p>
            {{
              mode === "login"
                ? attending
                  ? "请用学生账号登录，登录后确认课堂签到"
                  : "登录你的课程空间"
                : mode === "activate"
                  ? "使用教务管理员提供的激活码设置密码"
                  : "请联系管理员核验身份，领取一次性重置码"
            }}
          </p>
        </div>
        <label
          >{{ mode === "login" ? "账号" : "学号或教职工号"
          }}<span class="input"
            ><UserRound /><input
              autocomplete="username"
              v-model="name"
              :placeholder="mode === 'login' ? '学号、手机号或教职工号' : '学号或教职工号'" /></span
        ></label>
        <input v-if="mode !== 'login'" v-model="code" placeholder="一次性凭证" />
        <label
          >{{ mode === "login" ? "密码" : "新密码"
          }}<span class="input"
            ><LockKeyhole /><input
              v-model="password"
              :type="show ? 'text' : 'password'"
              autocomplete="current-password"
              placeholder="请输入密码"
              @keyup.enter="submit" /><button class="icon" @click="show = !show">
              <EyeOff v-if="show" /><Eye v-else /></button></span
        ></label>
        <input
          v-if="mode !== 'login'"
          v-model="repeat"
          type="password"
          placeholder="再次输入密码，至少 8 位"
        />
        <div class="row" v-if="mode === 'login'">
          <button class="link" @click="switchTo('activate')">首次激活</button
          ><button class="link" @click="switchTo('reset')">忘记密码？</button>
        </div>
        <small v-if="cap.cloud && mode === 'login' && !msg">首次使用请向教务管理员领取账号和激活码。</small>
        <small v-if="msg" class="warn">{{ msg }}</small>
        <button class="btn large" :disabled="busy" @click="submit">
          {{ mode === "login" ? "登 录" : "确认设置" }} <ArrowRight />
        </button>
        <button class="link" v-if="mode !== 'login'" @click="switchTo('login')">返回登录</button>
        <div class="demo" v-else-if="cap.demo">
          <small>本地演示 · 快速体验</small>
          <div class="row">
            <button @click="demo('2026001', 'Learn@123')">学生端</button
            ><button @click="demo('T1001', 'Teach@123')">教师端</button
            ><button @click="demo('admin', 'Admin@123')">管理端</button>
          </div>
        </div>
      </section>
    </div>
    <div v-if="qr" class="veil" @click.self="qr = false">
      <div class="dialog stack center">
        <h2>在手机上打开知序课堂</h2>
        <p v-if="cap.cloud">使用手机相机扫码，或在浏览器输入下方地址。支持移动网络。</p>
        <p v-else>手机和电脑连接同一 Wi-Fi，使用相机扫码或输入下方地址。</p>
        <img class="qr" style="align-self: center" :src="root + '/mobile-qr'" /><strong>{{
          cap.mobileUrl
        }}</strong>
        <p v-if="/localhost|127\.0\.0\.1/.test(cap.mobileUrl)">
          当前为本机模式。连接 Wi-Fi 后用 start.cmd 启动局域网访问。
        </p>
        <button class="soft" @click="qr = false">关闭</button>
      </div>
    </div>
  </div>
</template>
