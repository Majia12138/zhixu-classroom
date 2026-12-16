<script setup lang="ts">
import { NativeField } from "./Native"
import { inject, ref, computed, watch, nextTick, onMounted, onUnmounted } from "vue"
import {
  MessagesSquare,
  Send,
  CheckCheck,
  Radio,
  Plus,
  X,
  ChevronLeft,
  Users,
  Dices,
  Hand,
  Pin,
  LockKeyhole,
  Check,
  ArrowRight,
} from "lucide-vue-next"
import { api, dt } from "./api"
const {
  me,
  d,
  teacher,
  view,
  act,
  base,
  run,
  load,
  talking,
  context,
  target,
  time,
  chat,
  go,
  assign,
  cap,
  flash,
  jump,
} = inject<any>("course")
const live = computed(() => d.value.live),
  room = view.value === "互动课堂"
const topic = ref("数据清洗与分组统计"),
  asset = ref<number | null>(null),
  minutes = ref(15),
  prompt = ref("缺考和零分在计算均值时应怎样处理？"),
  seconds = ref(30)
const scope = ref(
  room ? "class" : d.value.threads.find((t: any) => t.id === talking.value)?.scope || "private",
)
const list = computed(() =>
  d.value.threads.filter((t: any) => t.scope === scope.value && (!room || t.lesson === live.value?.id)),
)
const thread = computed(() => list.value.find((t: any) => t.id === talking.value))
const text = ref(""),
  search = ref(""),
  filter = ref(false),
  confirm = ref(false),
  log = ref(),
  follow = ref(true),
  manual = ref(1)
const material = computed(
  () => d.value.resources.find((a: any) => a.id === live.value?.asset)?.body.split("\n---\n") || [],
)
const page = computed(() => (follow.value ? live.value?.page : manual.value))
const last = computed(() => thread.value?.messages.at(-1))
const race = computed(() =>
  live.value?.activities.find((a: any) => a.mode === "race" && !a.winner && a.ends > time.value),
)
const found = computed(() =>
  list.value.filter(
    (t: any) =>
      (!filter.value || !t.resolved) &&
      (t.context + t.name + t.messages.map((m: any) => m.text).join("")).includes(search.value),
  ),
)
const drafts = new Map<string, string>()
const mark = computed(() => live.value?.flags.find((f: any) => f.page === page.value) || {})
const review = ref<any>()
const chosenPage = ref(1)
function reviewSlide(l: any, n: number) {
  const a = d.value.resources.find((r: any) => r.id === l.asset)
  if (!a) return
  review.value = a
  chosenPage.value = n
}
function flag(kind: string) {
  classroom("mark", { kind, page: page.value, on: !mark.value[kind] })
}
function askAt(title: string, n: number) {
  chat((title + " · 第 " + n + " 页").slice(0, 180))
}
function viewLog() {
  nextTick(() => {
    document.querySelector(".messenger")?.scrollIntoView({ block: "center" })
  })
}
function change(id: number, mode = scope.value) {
  drafts.set(scope.value + talking.value, text.value)
  scope.value = mode
  talking.value = id
  text.value = drafts.get(mode + id) || ""
  context.value = ""
  target.value = null
}
function newThread() {
  change(-1)
  if (teacher.value && scope.value === "private") target.value = d.value.reports[0]?.uid
  context.value = room ? live.value.title + " · 第 " + page.value + " 页" : ""
  viewLog()
}
if (talking.value === 0 && innerWidth > 760 && list.value.length) talking.value = list.value[0].id
if (teacher.value && talking.value === -1 && !target.value) target.value = d.value.reports[0]?.uid
async function send() {
  if (!text.value.trim()) return
  const id = talking.value
  const result = await act(id === -1 ? "ask" : "reply", {
    text: text.value,
    thread: id,
    context: context.value,
    scope: scope.value,
    uid: target.value,
    lesson: live.value?.id,
  })
  if (result) {
    text.value = ""
    drafts.delete(scope.value + id)
    talking.value = result.thread
  }
}
function toggle(op: string) {
  act(op, { thread: talking.value, last: last.value?.id })
}
function classroom(op: string, extra = {}) {
  return act(op, {
    title: topic.value,
    asset: asset.value,
    minutes: minutes.value,
    lesson: live.value?.id,
    prompt: prompt.value,
    seconds: seconds.value,
    ...extra,
  })
}
async function setPage(to: number) {
  if (teacher.value) await classroom("page", { page: to })
  else {
    follow.value = false
    manual.value = to
  }
}
async function markSeen() {
  await nextTick()
  if (log.value) log.value.scrollTop = log.value.scrollHeight
  if (thread.value?.unread && !document.hidden)
    api(base.value + "/actions/seen", { thread: talking.value, last: last.value.id }).catch(() => {})
}
watch(() => [last.value?.id, talking.value].join("-"), markSeen, { immediate: true })
onMounted(() => document.addEventListener("visibilitychange", markSeen))
onUnmounted(() => document.removeEventListener("visibilitychange", markSeen))
watch(
  () => live.value?.id,
  () => {
    if (room) {
      change(0)
      confirm.value = false
      follow.value = true
      manual.value = 1
    }
  },
)
function answerPrompt(prompt: string) {
  newThread()
  context.value = prompt.slice(0, 180)
}
</script>
<template>
  <div class="page-title">
    <div>
      <h1>{{ view }}</h1>
      <p>{{ room ? "跟随课堂进度，参与提问与抢答。" : "问题、回复和追问保存在同一段对话中。" }}</p>
    </div>
    <button class="btn" v-if="room ? !!live : scope !== 'class'" @click="newThread">
      <Plus />{{
        room ? "课堂发言" : scope === "discussion" ? "发起讨论" : teacher ? "联系学生" : "向老师提问"
      }}
    </button>
  </div>
  <div class="card empty stack" v-if="room && !live">
    <span class="tile"><Radio /></span>
    <h2>{{ teacher ? "开启一堂新课" : "老师还没有开课" }}</h2>
    <template v-if="teacher"
      ><label>课堂主题<input v-model="topic" /></label
      ><label
        >同步讲义<select v-model="asset">
          <option :value="null">不使用讲义</option>
          <option v-for="a in d.resources" :value="a.id">{{ a.title }}</option>
        </select></label
      ><label>签到时长（分钟）<input type="number" v-model.number="minutes" min="1" max="180" /></label
      ><button class="btn" @click="classroom('start')">开始上课</button></template
    >
    <template v-else
      ><p>开课后页面将自动更新，你也可以先向老师提问。</p>
      <button class="btn" @click="chat()">发起私聊</button></template
    >
  </div>
  <template v-else>
    <div v-if="room" class="card stack block">
      <div class="row">
        <div>
          <h2>{{ live.title }}</h2>
          <p>
            {{ live.signs }} / {{ d.size }} 已签到 ·
            {{ time < live.sign_until ? dt(live.sign_until) + " 前可签到" : "签到已结束" }}
          </p>
        </div>
        <button v-if="teacher" class="soft" @click="confirm ? classroom('end') : (confirm = true)">
          {{ confirm ? "确认下课" : "结束课堂" }}
        </button>
        <button
          v-else
          class="btn"
          :disabled="live.signed || time >= live.sign_until"
          @click="classroom('sign')"
        >
          {{ live.signed ? "已签到" : "立即签到" }}
        </button>
      </div>
      <div v-if="material.length">
        <pre class="paper">{{ material[page - 1] }}</pre>
        <div class="row">
          <button class="link" :disabled="page === 1" @click="setPage(page - 1)">上一页</button>第
          {{ page }} / {{ material.length }} 页<button
            v-if="!teacher && !follow"
            class="link"
            @click="follow = true"
          >
            跟随教师</button
          ><button class="link" :disabled="page >= material.length" @click="setPage(page + 1)">下一页</button>
        </div>
      </div>
      <template v-if="material.length">
        <div class="actions" v-if="!teacher">
          <button class="soft" @click="flag('puzzled')">
            {{ mark.puzzled ? "取消疑问" : "这页没听懂" }}
          </button>
          <button class="soft" @click="flag('saved')">{{ mark.saved ? "取消收藏" : "收藏本页" }}</button>
          <button class="link" @click="askAt(live.title, page)">私下问老师</button>
        </div>
        <div class="callout row" v-else>
          <span>第 {{ page }} 页 · {{ mark.puzzled || 0 }} 人有疑问，{{ mark.saved || 0 }} 人收藏</span
          ><button class="link" @click="newThread">回应全班</button>
        </div>
      </template>
      <template v-if="teacher"
        ><small>出席名单 · {{ live.present.join("、") || "等待学生签到" }}</small
        ><input v-model="prompt" placeholder="输入课堂提问" />
        <div class="actions">
          <button class="btn" @click="classroom('draw')"><Dices />抽签提问</button
          ><button class="soft" @click="classroom('resetDraw')">重置第 {{ live.round }} 轮</button
          ><select class="short" v-model="seconds">
            <option v-for="n in [15, 30, 60, 120]" :value="n">{{ n }} 秒</option></select
          ><button class="btn" :disabled="!!race" @click="classroom('race')"><Hand />发起抢答</button
          ><button class="link" @click="assign()">发布练习</button>
        </div></template
      >
      <div v-for="a in live.activities.slice(0, 4)" class="callout row">
        <div>
          <small
            >{{ a.mode === "draw" ? "抽签提问" : "限时抢答" }} ·
            {{
              a.winner ? "获答者 " + a.winner : a.ends > time ? Math.ceil(a.ends - time) + " 秒" : "无人抢答"
            }}</small
          >
          <h3>{{ a.prompt }}</h3>
        </div>
        <button
          class="btn"
          v-if="!teacher && a.id === race?.id"
          @click="classroom('buzz', { activity: a.id })"
        >
          立即抢答</button
        ><button class="soft" v-if="a.mine" @click="answerPrompt(a.prompt)">回答问题</button>
      </div>
    </div>
    <div class="tabs" v-if="!room">
      <button :class="{ active: scope === 'private' }" @click="change(0, 'private')">
        <LockKeyhole />师生私聊</button
      ><button :class="{ active: scope === 'discussion' }" @click="change(0, 'discussion')">
        <Users />班级讨论区</button
      ><button :class="{ active: scope === 'class' }" @click="change(0, 'class')"><Radio />课堂记录</button>
    </div>
    <section class="card messenger" :class="{ reading: talking !== 0 }">
      <div class="inbox">
        <div class="stack search">
          <input v-model="search" placeholder="搜索问题或回复" /><button
            class="link filter-btn"
            @click="filter = !filter"
          >
            {{ filter ? "查看全部" : "只看未解决" }}
          </button>
        </div>
        <button v-for="t in found" :class="{ selected: t.id === talking }" @click="change(t.id)">
          <div class="row">
            <strong
              ><Pin v-if="t.pinned" />{{ t.scope === "private" && !teacher ? d.teacher : t.name }}</strong
            ><small>{{ t.closed ? "已关闭" : t.resolved ? "已解决" : dt(t.messages.at(-1).created) }}</small>
          </div>
          <div class="ellipsis">{{ t.context || t.messages[0].text }}</div>
          <div class="row">
            <small class="ellipsis">{{ t.messages.at(-1).text }}</small><i class="dot" v-if="t.unread" />
          </div>
        </button>
        <p v-if="!found.length" class="empty">暂时没有相关对话</p>
      </div>
      <div class="conversation" v-if="talking === -1 || thread">
        <div class="row chat-head">
          <button class="icon back" @click="change(0)"><ChevronLeft /></button>
          <div class="grow">
            <h3>
              {{
                scope === "private"
                  ? teacher
                    ? thread?.name || "联系学生"
                    : d.teacher
                  : scope === "class"
                    ? "课堂发言"
                    : "班级讨论"
              }}
            </h3>
            <small
              >{{ scope === "private" ? "仅师生双方可见" : "本班成员可见"
              }}{{ thread?.resolved ? " · 已解决" : "" }}</small
            >
          </div>
          <button v-if="thread?.owner === me.id" class="link" @click="toggle('resolve')">
            {{ thread.resolved ? "重新打开" : "标记解决" }}</button><template
            v-if="teacher && thread && scope === 'discussion'"
            ><button class="link" @click="toggle('pin')">{{ thread.pinned ? "取消置顶" : "置顶" }}</button
            ><button class="link" @click="toggle('close')">
              {{ thread.closed ? "恢复" : "关闭" }}
            </button></template
          >
        </div>
        <div class="chat-log" ref="log">
          <div v-if="thread?.context" class="callout">相关内容 · {{ thread.context }}</div>
          <template v-if="!thread"
            ><label v-if="teacher && scope === 'private'"
              >接收学生<select v-model="target">
                <option v-for="s in d.reports" :value="s.uid">{{ s.name }}</option>
              </select></label
            ><input v-model="context" placeholder="主题或课件位置（可选）" maxlength="180"
          /></template>
          <div class="msg" v-for="m in thread?.messages" :class="{ mine: m.uid === me.id && !m.ai }">
            <small>{{ m.name }}　{{ dt(m.created) }}</small>
            <div>{{ m.text }}</div>
            <small v-if="m.uid === me.id && scope === 'private' && !m.ai">{{
              thread.delivered >= m.id ? "已送达" : "已发送"
            }}</small>
          </div>
        </div>
        <div class="compose" v-if="!thread?.closed">
          <textarea
            v-model="text"
            rows="3"
            maxlength="2000"
            @keydown.ctrl.enter="send"
            placeholder="写下问题、代码或回复…"
          />
          <div class="row">
            <small>Ctrl + Enter 发送</small
            ><button
              v-if="
                !teacher &&
                scope === 'private' &&
                thread &&
                !thread.resolved &&
                last?.uid === me.id &&
                !last.ai
              "
              class="link"
              @click="
                run(async () => {
                  await api(base + '/assist', { thread: thread.id })
                  await load()
                })
              "
            >
              课程助手</button
            ><button class="btn" :disabled="!text.trim()" @click="send"><Send />发送</button>
          </div>
        </div>
        <p v-else class="empty">
          {{ scope === "class" ? "课堂已结束，可在答疑区继续提问。" : "该讨论已关闭" }}
        </p>
      </div>
      <div v-else class="empty center">
        <MessagesSquare />
        <p>选择对话，或发起新问题</p>
      </div>
    </section>
  </template>
  <section class="card history stack" v-if="room && d.history?.length">
    <div class="row">
      <h2>课后回顾</h2>
      <small>最近 {{ d.history.length }} 次课堂</small>
    </div>
    <details v-for="l in d.history" :key="l.id">
      <summary>{{ l.title }} · {{ dt(l.opened) }}</summary>
      <div class="stack">
        <p>
          {{
            teacher
              ? "出席 " + l.signs + " 人 · " + (l.present.join("、") || "无人签到")
              : l.signed
                ? "已签到"
                : "未签到"
          }}　{{ l.activities.length }} 次提问　{{ l.questions.length }} 条课堂讨论
        </p>
        <button v-for="f in l.flags" class="line" @click="reviewSlide(l, f.page)">
          <strong>第 {{ f.page }} 页</strong
          ><span class="grow">{{
            teacher
              ? f.puzzled + " 人有疑问 · " + f.saved + " 人收藏"
              : (f.puzzled ? "有疑问　" : "") + (f.saved ? "已收藏" : "")
          }}</span
          ><small>复习</small>
        </button>
        <div class="callout" v-for="a in l.activities">
          <small>{{ a.mode === "draw" ? "抽签" : "抢答" }} · {{ a.winner || "无人抢答" }}</small>
          <p>{{ a.prompt }}</p>
        </div>
        <button
          class="link"
          v-if="l.questions.length"
          @click="jump(d.threads.find((t: any) => t.id === l.questions[0]))"
        >
          回看课堂发言
        </button>
      </div>
    </details>
  </section>
  <div class="veil" v-if="review" @click.self="review = null">
    <section class="dialog stack">
      <div class="row">
        <h2>{{ review.title }} · 第 {{ chosenPage }} 页</h2>
        <button class="icon" @click="review = null"><X /></button>
      </div>
      <pre class="paper">{{ review.body.split("\n---\n")[chosenPage - 1] }}</pre>
      <button v-if="!teacher" class="btn" @click="askAt(review.title, chosenPage)">带着页码提问</button
      ><button v-else class="btn" @click="assign(undefined, review.node)">布置针对性练习</button>
    </section>
  </div>
</template>
