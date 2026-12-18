<script setup lang="ts">
import { computed, inject, ref, watch, onUnmounted } from "vue"
import ControlIcon from "./ControlIcon.vue"
import {
  Radio,
  ChartColumn,
  X,
  Square,
  Hand,
  Bookmark,
  MessageCircle,
  Plus,
  ChevronRight,
  MonitorPlay,
  FileText,
  Trash2,
} from "lucide-vue-next"
import { example } from "./lesson"
import { api, dt } from "./api"
import DeckUpload from "./DeckUpload.vue"
import SlidePage from "./SlidePage.vue"
import DeskSlides from "./DeskSlides.vue"
import Attendance from "./Attendance.vue"
import LiveFeed from "./LiveFeed.vue"
import ClassroomTools from "./ClassroomTools.vue"
import QuickQuiz from "./QuickQuiz.vue"
import QuizResult from "./QuizResult.vue"
const quiz = ref<InstanceType<typeof QuickQuiz>>()
const attendance = ref<InstanceType<typeof Attendance>>()
const full = ref(false)

const { d, teacher, act, chat, jump, time, busy, assign, learn, flash, run, load, base } =
  inject<any>("course")
const live = computed(() => d.value.live)
const title = ref(""),
  minutes = ref(15),
  asset = ref<number | null>(null),
  editing = ref(false)
const hasExample = computed(() => d.value.resources.some((r: any) => r.body === example.body))
const resource = (id: number | null) =>
  id === -1 ? example : d.value.resources.find((r: any) => r.id === id)
const selected = computed(() => resource(asset.value))
const item = computed(() => resource(live.value?.asset))
const follow = ref(true),
  manual = ref(1),
  dialog = ref(""),
  review = ref<any>(),
  reviewPage = ref(1)
const page = computed(() => (follow.value ? live.value?.page : manual.value))
const mark = computed(() => live.value?.flags.find((a: any) => a.page === page.value) || {})
const feed = ref<InstanceType<typeof LiveFeed>>()
const prompt = ref(""),
  seconds = ref(30),
  options = ref(["跟得上", "请再讲一遍"])
const polls = computed(() => live.value?.polls || [])
const poll = computed(() => polls.value[0])
const latest = computed(() => live.value?.activities[0])
const race = computed(() =>
  live.value?.activities.find((a: any) => a.mode === "race" && !a.winner && a.ends > time.value),
)
const current = computed(() => race.value || latest.value)
const rolling = ref("")
let timer: ReturnType<typeof setInterval>
onUnmounted(() => clearInterval(timer))
watch(
  () => live.value?.id,
  () => {
    full.value = false
    window.scrollTo(0, 0)
    closeDialog()
    asset.value = null
    title.value = ""
    follow.value = true
    manual.value = 1
    prompt.value = ""
  },
)
function closeDialog() {
  dialog.value = ""
  editing.value = false
  review.value = null
}
function action(op: string, p: any = {}, msg = "") {
  return act(op, { lesson: live.value?.id, ...p }, msg)
}
async function start() {
  const topic = title.value.trim() || selected.value?.title || "Python 编程与数据分析基础"
  if (asset.value === -1) {
    const saved = await run(async () => {
      const { node, body, title } = example
      const { id } = await api(base.value + "/resources", { node, body, title })
      await load()
      return id
    })
    if (!saved) return
    asset.value = saved
  }
  await act("start", { checkin: "qr", title: topic, minutes: minutes.value, asset: asset.value })
}
function choose(id: number, name: string) {
  if (!title.value || title.value === selected.value?.title) title.value = name
  asset.value = id
  if (live.value) {
    if (!live.value.asset) project()
    else closeDialog()
  }
}
async function project() {
  if (await action("project", { asset: asset.value })) closeDialog()
}
async function step(n: number) {
  if (teacher.value) await action("page", { page: n })
  else {
    follow.value = false
    manual.value = n
  }
}
function toggle(kind: string) {
  action("mark", { kind, page: page.value, on: !mark.value[kind] })
}
function begin(type: string) {
  prompt.value = type === "课堂投票" ? "这部分内容能跟上吗？" : ""
  options.value = ["跟得上", "请再讲一遍"]
  dialog.value = type
}
async function launch() {
  const op = dialog.value === "课堂投票" ? "poll" : dialog.value === "抽签提问" ? "draw" : "race"
  const question = prompt.value.trim()
  if (op === "draw" && live.value.present.length) {
    const names = live.value.present
    let i = 0
    rolling.value = names[0]
    timer = setInterval(() => (rolling.value = names[++i % names.length]), 72)
  }
  const request = action(
    op,
    op === "poll" ? { question, options: options.value } : { prompt: question, seconds: seconds.value },
  )
  const [ok] = await Promise.all([
    request,
    new Promise((resolve) => setTimeout(resolve, rolling.value ? 780 : 0)),
  ])
  clearInterval(timer)
  rolling.value = ""
  if (ok) closeDialog()
}
function replay(l: any, n = 1) {
  review.value = resource(l.asset)
  if (!review.value) return flash("课程资料不可用", "error")
  reviewPage.value = n
  dialog.value = review.value.title
}
function ask(title: string, n: number) {
  chat((title + " · 第 " + n + " 页").slice(0, 180))
}
</script>
<template>
  <QuickQuiz ref="quiz" :node="item?.node || selected?.node" />
  <section v-if="!live && teacher" class="lesson-setup card">
    <div class="stack">
      <div class="row">
        <h2 class="inline"><Radio />开启一堂新课</h2>
        <button class="soft" @click="quiz?.open()"><Plus />课前备题</button>
      </div>
      <label
        >课堂主题<input
          v-model="title"
          maxlength="100"
          :placeholder="selected?.title || 'Python 编程与数据分析基础'"
      /></label>
      <label
        >同步课件<select v-model="asset">
          <option :value="null">先开课，稍后添加课件</option>
          <option v-if="!hasExample" :value="-1">示例 · 折线图与趋势分析</option>
          <option v-for="r in d.resources" :value="r.id">
            {{ r.title }} · {{ r.slides ? "PPT" : "讲义" }} {{ r.body.split("\n---\n").length }} 页
          </option>
        </select></label
      >
      <label>签到时长（分钟）<input v-model.number="minutes" type="number" min="1" max="180" /></label>
      <small v-if="asset === -1">开课时将这份示例讲义保存到本班「数据可视化」资料中。</small>
      <div class="callout">
        开课后展示本节课的专属二维码。名单内学生可扫码或输入签到码，截止后可查看未到名单。
      </div>
      <button class="btn large" :disabled="busy || editing || minutes < 1 || minutes > 180" @click="start">
        <MonitorPlay />开始上课
      </button>
    </div>
    <div class="stack">
      <DeckUpload @editing="editing = $event" @ready="choose" />
      <template v-if="!editing">
        <div v-if="selected" class="preview-slot">
          <small>首页预览 · {{ selected.title }}</small
          ><SlidePage :item="selected" :page="1" />
        </div>
        <div v-else class="intro">
          <div class="intro-art"><span>Py</span><i></i><i></i><i></i><i></i><i></i><i></i></div>
          <h2>同步放映课件</h2>
          <p>用方向键翻页，学生可回看前面的内容，随时跟上课堂进度。</p>
          <button class="link" v-if="!hasExample" @click="asset = -1">试用折线图课例 <ChevronRight /></button>
        </div>
      </template>
    </div>
  </section>
  <section v-else-if="!live" class="card empty">
    <span class="tile"><Radio /></span>
    <h2>老师还没有开课</h2>
    <p>开课后本页会自动更新。扫描老师展示的二维码，或在本页输入签到码。</p>
    <button class="soft" @click="chat()">私下问老师</button>
  </section>
  <template v-else>
    <div class="studio" :key="live.id">
      <div class="presenter">
        <DeskSlides
          :lesson="live"
          :item="item"
          :page="page"
          :follow="follow"
          @step="step"
          @expanded="full = $event"
          @follow="follow = true"
          @upload="dialog = '上传课件'"
        />
        <div v-if="teacher" class="card dock">
          <button @click="begin('抽签提问')"><ControlIcon kind="draw" />抽签提问</button>
          <button :disabled="!!race" @click="begin('发起抢答')"><ControlIcon kind="race" />发起抢答</button>
          <button @click="quiz?.open()"><ControlIcon kind="quiz" />随堂测验</button>
          <button @click="poll && !poll.ended ? (dialog = '投票详情') : begin('课堂投票')">
            <ControlIcon kind="poll" />课堂投票
          </button>
          <button class="end" @click="dialog = '结束课堂'"><Square />结束课堂</button>
        </div>
        <div v-else class="card dock student-dock">
          <button v-if="item" :class="{ accent: mark.puzzled }" @click="toggle('puzzled')">
            <Hand />{{ mark.puzzled ? "取消疑问" : "这页没听懂" }}
          </button>
          <button v-if="item" :class="{ accent: mark.saved }" @click="toggle('saved')">
            <Bookmark />{{ mark.saved ? "取消收藏" : "收藏本页" }}
          </button>
          <button @click="item ? ask(live.title, page) : chat(live.title)">
            <MessageCircle />私下问老师
          </button>
        </div>
      </div>
      <div class="audience">
        <Attendance ref="attendance" :lesson="live" />
        <ClassroomTools
          :lesson="live"
          :current="current"
          :full="full"
          :race="race"
          :poll="poll"
          @begin="begin"
          @sign="attendance?.project()"
          @quiz="quiz?.open()"
          @buzz="action('buzz', { activity: race.id })"
          @vote="poll && (!teacher || !poll.ended) ? (dialog = '投票详情') : begin('课堂投票')"
        />
        <section v-if="current" :key="current.id" class="card live-task">
          <strong
            >{{ current.mode === "draw" ? "抽签提问" : "限时抢答" }} ·
            {{
              current.winner
                ? "获答者 " + current.winner
                : race
                  ? Math.ceil(race.ends - time) + " 秒"
                  : "无人抢答"
            }}</strong
          >
          <p>{{ current.prompt }}</p>
          <button
            class="btn"
            v-if="!teacher && race"
            :disabled="!live.signed"
            @click="action('buzz', { activity: race.id })"
          >
            {{ live.signed ? "立即抢答" : "请先签到" }}
          </button>
          <button class="link" v-if="current.mine" @click="feed?.focus()">回答问题</button>
        </section>
        <button class="soft" v-if="poll" @click="dialog = '投票详情'">
          <ChartColumn />{{
            poll.ended ? "查看投票结果" : teacher ? "投票进行中" : poll.mine != null ? "已投票" : "参与投票"
          }}
          · {{ poll.counts.reduce((a: number, b: number) => a + b, 0) }} 票<ChevronRight />
        </button>
        <LiveFeed ref="feed" :lesson="live" :page="page" :mark="mark" />
      </div>
    </div>
    <details v-if="live.activities.length" class="card history">
      <summary>本节互动记录 · {{ live.activities.length }}</summary>
      <p v-for="a in live.activities">{{ a.prompt }} · {{ a.winner || "暂无获答者" }}</p>
    </details>
  </template>
  <section v-if="d.history?.length" class="history card stack">
    <div class="row">
      <h2>课后回顾</h2>
      <small>最近 {{ d.history.length }} 次课堂</small>
    </div>
    <details v-for="l in d.history" :key="l.id">
      <summary>{{ l.title }} · {{ dt(l.opened) }}</summary>
      <div class="stack">
        <div class="actions">
          {{ teacher ? l.signs + " 人签到" : l.signed ? "已签到" : "未签到" }}
          <Attendance v-if="teacher" :lesson="l" history />
          <button v-if="l.asset" class="link" @click="replay(l)"><FileText />查看本节课件</button>
          <button
            v-if="l.questions.length"
            class="link"
            @click="jump(d.threads.find((t: any) => t.id === l.questions[0]))"
          >
            回看课堂发言
          </button>
        </div>
        <div v-if="l.board?.quizzes?.length" class="stack">
          <h3>随堂测验 · 共 {{ l.board.quizzes.length }} 题</h3>
          <article class="callout stack" v-for="q in l.board.quizzes" :key="q.id">
            <strong
              >第 {{ q.id }} 题 · {{ q.kind }} · {{ d.nodes[q.node][0] }} · {{ q.submitted }} 人已交</strong
            >
            <h3 class="quiz-text">{{ q.text }}</h3>
            <p v-for="(c, i) in q.choices">
              {{ "ABCDEF"[Number(i)] }} · {{ c }} {{ q.counts ? " · " + q.counts[i] + " 人" : "" }}
            </p>
            <QuizResult :q="q" history />
            <div class="actions">
              <button v-if="l.asset" class="link" @click="replay(l, q.page)">回到第 {{ q.page }} 页</button>
              <button v-if="teacher" class="link" @click="assign(undefined, q.node)">发布同类练习</button>
              <button v-else class="link" @click="learn(q.node)">查看学习建议</button>
            </div>
          </article>
        </div>
        <button v-for="f in l.flags" class="line" @click="replay(l, f.page)">
          第 {{ f.page }} 页 ·
          {{
            teacher
              ? f.puzzled + " 人有疑问，" + f.saved + " 人收藏"
              : (f.puzzled ? "有疑问 " : "") + (f.saved ? "已收藏" : "")
          }}
          <span class="grow" />复习
        </button>
        <p v-for="a in l.activities">{{ a.prompt }} · {{ a.winner || "无人抢答" }}</p>
        <div v-for="p in l.polls" class="callout">
          {{ p.question }}
          <p v-for="(v, i) in p.options">{{ v }} · {{ p.counts[i] }} 票</p>
        </div>
      </div>
    </details>
  </section>
  <div class="veil" v-if="dialog" @click.self="!rolling && !editing && closeDialog()">
    <div class="dialog stack" role="dialog" :aria-label="dialog">
      <div class="row">
        <h2>{{ dialog }}</h2>
        <button class="icon" aria-label="关闭" :disabled="!!rolling || editing" @click="closeDialog">
          <X />
        </button>
      </div>
      <template v-if="review">
        <SlidePage :item="review" :page="reviewPage" />
        <div class="row">
          <button class="soft" :disabled="reviewPage <= 1" @click="reviewPage--">上一页</button>第
          {{ reviewPage }} 页<button
            class="soft"
            :disabled="reviewPage >= review.body.split('\n---\n').length"
            @click="reviewPage++"
          >
            下一页
          </button>
        </div>
        <button v-if="!teacher" class="btn" @click="ask(review.title, reviewPage)">带着页码提问</button>
        <button v-else class="btn" @click="assign(undefined, review.node)">布置针对性练习</button>
      </template>
      <template v-else-if="dialog === '上传课件'">
        <p v-if="item">本节已绑定课件。为保留页码和学生反馈，新增课件将存入课程资料，可在下次开课时选用。</p>
        <DeckUpload
          :label="item ? '保存到课程资料' : '上传并放映'"
          @editing="editing = $event"
          @ready="choose"
        />
        <template v-if="!editing && !item">
          <label
            >选择已有课件<select v-model="asset">
              <option :value="null">请选择课件</option>
              <option v-for="r in d.resources" :value="r.id">{{ r.title }}</option>
            </select></label
          >
          <button class="btn" :disabled="!asset || busy" @click="project">开始放映</button>
        </template>
      </template>
      <template v-else-if="dialog === '结束课堂'">
        <p v-if="live?.board?.quizzes?.[0] && !live.board.quizzes[0].released" class="warn">
          最后一道题还未公布答案，直接下课会结束作答并保留答案隐藏状态。
        </p>
        <p>下课后将停止签到和同步放映。本节课件、出席和互动记录可在课后回顾中查看。</p>
        <button class="btn" :disabled="busy" @click="action('end')">确认下课</button>
      </template>
      <template v-else-if="dialog === '投票详情' && poll">
        <h3>{{ poll.question }}</h3>
        <button
          v-for="(v, i) in poll.options"
          class="choice row"
          :class="{ chosen: poll.mine === i }"
          :disabled="teacher || poll.ended || poll.mine != null || !live.signed"
          @click="action('vote', { poll: poll.id, choice: i }, '投票成功')"
        >
          {{ v }}<strong>{{ poll.counts[i] }} 票</strong>
        </button>
        <button
          v-if="teacher && !poll.ended"
          class="btn"
          @click="action('finishPoll', { poll: poll.id }).then((ok) => ok && closeDialog())"
        >
          结束投票
        </button>
        <small v-else>{{
          poll.ended
            ? "投票已结束"
            : !live.signed
              ? "请先签到"
              : poll.mine != null
                ? "已投票"
                : "点击选项提交，每人一票"
        }}</small>
      </template>
      <template v-else-if="live">
        <label>问题<input v-model="prompt" maxlength="160" placeholder="输入课堂提问" /></label>
        <template v-if="dialog === '抽签提问'">
          <div class="row">
            <span>第 {{ live.round }} 轮 · 从 {{ live.signs }} 名签到学生中抽取</span
            ><button class="link" :disabled="!!rolling" @click="action('resetDraw')">重置本轮</button>
          </div>
          <h1 class="center accent" v-if="rolling">{{ rolling }}</h1>
        </template>
        <label v-else-if="dialog === '发起抢答'"
          >抢答时长<select v-model="seconds">
            <option v-for="n in [15, 30, 60, 120]" :value="n">{{ n }} 秒</option>
          </select></label
        >
        <template v-else>
          <div class="row" v-for="(_, i) in options">
            <input v-model="options[i]" :placeholder="'选项 ' + (i + 1)" maxlength="60" /><button
              class="icon"
              :disabled="options.length <= 2"
              @click="options.splice(i, 1)"
            >
              <Trash2 />
            </button>
          </div>
          <button v-if="options.length < 6" class="link" @click="options.push('')"><Plus />添加选项</button>
        </template>
        <button
          class="btn"
          :disabled="!!rolling || busy || !prompt.trim() || (dialog === '抽签提问' && !live.signs)"
          @click="launch"
        >
          {{ dialog === "抽签提问" ? "开始抽签" : dialog === "发起抢答" ? "开始抢答" : "发布投票" }}
        </button>
      </template>
    </div>
  </div>
</template>
