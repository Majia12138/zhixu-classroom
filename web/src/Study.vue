<script setup lang="ts">
import { NativeField } from "./Native"
import { inject, ref, computed, watch } from "vue"
import {
  ArrowRight,
  ChevronRight,
  Check,
  BookOpen,
  MessagesSquare,
  ClipboardList,
  Radio,
  Plus,
  Users,
  Upload,
  ChevronLeft,
  X,
  Flag,
  FileText,
  ArrowUpRight,
  PenLine,
  ChartNoAxesCombined,
  Play,
  Send,
  GraduationCap,
} from "lucide-vue-next"
import { api, root, dt, pct } from "./api"
const {
  me,
  d,
  view,
  teacher,
  base,
  run,
  act,
  load,
  go,
  chat,
  jump,
  work,
  learn,
  assign,
  node,
  modal,
  flash,
  time,
  unread,
} = inject<any>("course")
const desktop = inject<any>("desktop", null)
const editingDeck = ref(false)
const report = computed(() => d.value.reports[0]),
  home = computed(() => view.value === "首页")
const next = computed(() => report.value?.plan.find((p: any) => !p.passed))
const ready = computed(() => report.value?.diagnosis != null || !!report.value?.goal)
function review(r: any) {
  return desktop && r.plan.find((p: any) => !p.passed && r.sources?.[p.node]?.includes("随堂测验"))?.node
}
const progress = computed(() => report.value?.plan.filter((p: any) => p.passed).length)
const todo = computed(() =>
  d.value.tasks.filter((t: any) =>
    teacher.value ? t.pending : !t.rows[0].submission && t.deadline > time.value,
  ),
)
const pending = computed(() => d.value.threads.filter((t: any) => !t.resolved && !t.closed))
const average = computed(() => {
  const a = d.value.reports.filter((r: any) => r.score != null)
  return a.length ? Math.round(a.reduce((s: number, r: any) => s + r.score, 0) / a.length) : null
})
const selected = ref(node.value || next.value?.node || "syntax"),
  dialog = ref(""),
  answers = ref<any[]>([]),
  goal = ref("group"),
  rev = ref(0)
const resource = ref<any>(),
  page = ref(1),
  title = ref(""),
  body = ref(""),
  file = ref<File>(),
  graph = ref<any>({})
const list = computed(() =>
  d.value.resources
    .filter((a: any) => a.node === selected.value)
    .sort((a: any, b: any) => Number(a.done) - Number(b.done) || Number(b.rev > 0) - Number(a.rev > 0)),
)
const practice = ref<any>(),
  response = ref<any>()
async function practise() {
  practice.value = await run(() => api(base.value + "/practice/" + selected.value))
  if (practice.value) {
    response.value = null
    dialog.value = "随堂自测"
  }
}
async function checkChoice(i: number) {
  response.value = await run(() => api(base.value + "/practice/" + selected.value, { answer: i }))
}
const pages = computed(() => resource.value?.body.split("\n---\n") || [])
const level = computed(() => d.value.nodes[selected.value])
const previewPath = computed(() => {
  const graph = d.value.graph
  const path = new Set<string>()
  function collect(k: string) {
    if (path.has(k)) return
    graph[k].forEach(collect)
    path.add(k)
  }
  if (goal.value) collect(goal.value)
  else Object.keys(graph).forEach(collect)
  return [...path]
})
const elapsed = new Set<number>()
function diagnosis(test: boolean) {
  rev.value = report.value.rev
  goal.value = report.value.goal || (desktop || report.value.rev ? "" : "group")
  answers.value = []
  dialog.value = test ? "基础诊断" : "学习目标"
}
async function finish() {
  const test = dialog.value === "基础诊断"
  if (test && answers.value.filter((a) => a != null).length !== 6) return flash("请完成全部诊断题", "error")
  if (
    await act(
      test ? "diagnose" : "goal",
      { rev: rev.value, answers: answers.value, goal: goal.value || null },
      "路径已重新规划",
    )
  ) {
    dialog.value = ""
    selected.value = next.value?.node || report.value.goal || "chart"
    if (home.value) learn(selected.value)
  }
}
function open(a: any) {
  resource.value = { ...a }
  page.value = a.page
  dialog.value = a.title
  elapsed.clear()
}
async function move(to: number, done = false, extra = {}) {
  if (!teacher.value) {
    const a = resource.value
    const r = await act("reading", { asset: a.id, rev: a.rev, page: to, done, ...extra })
    if (!r) return
    a.rev = r.rev
    a.done = r.done
  }
  page.value = to
  if (done) {
    dialog.value = ""
    flash("阅读进度已保存", "success")
  }
}
async function track(e: any) {
  const v = e.target
  if (teacher.value || !v.duration || v.seeking) return
  elapsed.add(Math.min(Math.floor(v.currentTime), Math.ceil(v.duration) - 1))
  if (elapsed.size >= 10 || v.ended || v.paused) {
    const seconds = [...elapsed]
    elapsed.clear()
    if (seconds.length) await move(1, false, { seconds, duration: Math.ceil(v.duration) })
  }
}
function editGraph() {
  graph.value = JSON.parse(JSON.stringify(d.value.graph))
  dialog.value = "编辑先修关系"
}
function upload() {
  editingDeck.value = false
  file.value = undefined
  title.value = ""
  body.value = ""
  dialog.value = "发布资料"
}
function saveResource() {
  run(async () => {
    let name = ""
    if (file.value) {
      const fd = new FormData()
      fd.append("file", file.value)
      name = (await api(base.value + "/upload", fd)).file
    }
    await api(base.value + "/resources", {
      title: title.value,
      node: selected.value,
      body: body.value,
      file: name,
    })
    await load()
    dialog.value = ""
  }, "资料已发布")
}
function chooseChapter(key: string) {
  selected.value = key
  dialog.value = ""
}
</script>
<template>
  <template v-if="home">
    <div class="page-title">
      <div>
        <h1>{{ me.name }}，你好<span class="accent">。</span></h1>
        <p>
          {{
            teacher
              ? "查看学生的学习进展，及时回应他们的问题。"
              : ready
                ? "今天也向目标靠近一步。"
                : "先完成一次基础诊断，找到适合你的学习起点。"
          }}
        </p>
      </div>
      <button v-if="teacher" class="btn" @click="assign()"><Plus />发布任务</button
      ><button v-else class="soft" @click="diagnosis(false)"><Flag />调整目标</button>
    </div>
    <div class="grid-home">
      <div class="stack">
        <section class="hero">
          <div class="hero-content">
            <span class="eyebrow"
              ><span class="dot"></span>{{ teacher ? "教学工作台" : ready ? "推荐下一步" : "首次学习" }}</span
            >
            <h2>
              {{
                teacher
                  ? d.live
                    ? "课堂进行中"
                    : "准备开始授课"
                  : !ready
                    ? "找到学习起点"
                    : next
                      ? d.nodes[next.node][0]
                      : "综合应用与拓展"
              }}
            </h2>
            <p>
              {{
                teacher
                  ? d.size + " 名学生 · " + pending.length + " 个未解决的问题"
                  : ready
                    ? next?.reason || "所有目标节点都已达标"
                    : "6 道题目 · 约 3 分钟"
              }}
            </p>
            <button
              class="btn"
              @click="
                teacher
                  ? go('互动课堂')
                  : !ready
                    ? diagnosis(true)
                    : learn(next?.node || report.goal || 'chart')
              "
            >
              {{ teacher ? (d.live ? "进入课堂" : "前往课堂") : ready ? "继续学习" : "开始诊断"
              }}<ArrowRight />
            </button>
          </div>
        </section>
        <component
          v-if="desktop && !teacher"
          :is="desktop.PathAdvice"
          @open="open"
          @diagnose="diagnosis(true)"
          @goal="diagnosis(false)"
        />
        <section class="card" v-if="!teacher">
          <div class="row">
            <h2>我的学习路径</h2>
            <button class="link" @click="go('学习路径')">查看全部 <ArrowRight /></button>
          </div>
          <div class="row goal">
            <span>{{ d.goals[report.goal] || "按课程大纲学习" }}</span><span
              >{{ progress }} / {{ report.plan.length }} 已掌握</span
            >
          </div>
          <div class="meter"><div :style="{ width: (progress / report.plan.length) * 100 + '%' }"></div></div>
          <div class="path-list">
            <button
              v-for="(step, i) in report.plan"
              :key="step.node"
              class="step"
              :class="{ passed: step.passed, current: step === next }"
              @click="learn(step.node)"
            >
              <span class="step-icon"
                ><Check v-if="step.passed" /><Play v-else-if="step === next" fill="currentColor" /><span
                  v-else
                  >{{ Number(i) + 1 }}</span
                ></span
              >
              <strong>{{ d.nodes[step.node][0] }}</strong><span class="grow" /><small>{{
                step.passed ? "已掌握" : step === next ? "当前推荐" : step.mark == null ? "待评估" : "待巩固"
              }}</small
              ><ChevronRight />
            </button>
          </div>
        </section>
        <section class="card" v-else>
          <div class="row">
            <h2>班级概览</h2>
            <button class="link" @click="go('班级学情')">查看学情 <ArrowRight /></button>
          </div>
          <div class="stats">
            <div>
              <small>在班学生</small>
              <h2>{{ d.size }}</h2>
            </div>
            <div>
              <small>阶段均分</small>
              <h2>{{ average ?? "—" }}</h2>
            </div>
            <div>
              <small>需要跟进</small>
              <h2>
                {{ d.reports.filter((r: any) => r.watch.length || r.missed.length || review(r)).length }}
              </h2>
            </div>
          </div>
          <button class="line" v-for="r in d.reports.slice(0, 6)" @click="chat('学习情况反馈', r.uid)">
            <span class="avatar">{{ r.name[0] }}</span>{{ r.name }}<span class="grow" /><small>{{
              r.watch.length
                ? "连续未达标"
                : r.missed.length
                  ? "有未交任务"
                  : review(r)
                    ? "随堂待巩固"
                    : "已交 " + r.complete + " 项"
            }}</small
            ><MessagesSquare />
          </button>
        </section>
      </div>
      <div class="stack">
        <section class="card">
          <div class="row">
            <h2>{{ teacher ? "教学安排" : "我的课堂" }}</h2>
            <span class="pill" :class="{ live: d.live }">{{ d.live ? "正在上课" : "未开课" }}</span>
          </div>
          <div class="class-info">
            <span class="tile"><Radio /></span>
            <div>
              <h3>{{ d.live?.title || "Python 编程与数据分析基础" }}</h3>
              <small>{{ d.teacher }} · {{ d.size }} 人</small>
            </div>
          </div>
          <button class="soft wide" @click="teacher && !d.live ? (modal = '我的班级') : go('互动课堂')">
            {{ teacher && !d.live ? "邀请学生" : "进入互动课堂" }}<ArrowRight />
          </button>
        </section>
        <section class="card">
          <div class="row">
            <h2>
              {{ teacher ? "待批改" : "待办任务" }} <em>{{ todo.length }}</em>
            </h2>
            <button class="icon" @click="go('作业测验')"><ChevronRight /></button>
          </div>
          <button class="line" v-for="t in todo.slice(0, 3)" @click="work(t)">
            <span class="tile amber"><ClipboardList /></span>
            <div>
              <h3>{{ t.title }}</h3>
              <small>{{ teacher ? t.pending + " 份待批改" : dt(t.deadline) + " 截止" }}</small>
            </div>
          </button>
          <p v-if="!todo.length">目前没有待办任务。</p>
        </section>
        <section class="card">
          <div class="row">
            <h2>最近答疑</h2>
            <button class="link" @click="go('答疑讨论')">全部<ChevronRight /></button>
          </div>
          <button class="line" v-for="t in d.threads.slice(0, 2)" @click="jump(t)">
            <div class="limit">
              <h3>
                {{ t.messages.at(-1).name }} <small>{{ dt(t.messages.at(-1).created) }}</small>
              </h3>
              <div class="ellipsis">{{ t.messages.at(-1).text }}</div>
            </div>
            <i class="dot" v-if="t.unread" />
          </button>
          <button v-if="!teacher" class="link" @click="chat()"><MessagesSquare />向老师提问</button>
        </section>
      </div>
    </div>
  </template>
  <template v-else>
    <div class="page-title">
      <div>
        <h1>{{ view }}</h1>
        <p>
          {{ teacher ? "管理先修关系，按知识点组织课程内容。" : d.goals[report.goal] || "按课程大纲学习" }}
        </p>
      </div>
      <div class="actions">
        <button class="soft" @click="teacher ? editGraph() : diagnosis(false)">
          {{ teacher ? "编辑先修关系" : "调整目标" }}</button><button
          class="btn"
          @click="teacher ? upload() : diagnosis(true)"
        >
          {{ teacher ? "发布资料" : ready ? "重新诊断" : "基础诊断" }}
        </button>
      </div>
    </div>
    <div class="split">
      <section class="card">
        <h2>{{ teacher ? "知识图谱" : "路径与进度" }}</h2>
        <div class="path-list">
          <button
            v-for="(k, i) in teacher ? Object.keys(d.nodes) : report.plan.map((s: any) => s.node)"
            class="step"
            :class="{ current: k === selected, passed: !teacher && report.marks[k] >= 60 }"
            @click="selected = k"
          >
            <span class="step-icon">{{ Number(i) + 1 }}</span>
            <div>
              <h3>{{ d.nodes[k][0] }}</h3>
              <small>{{
                teacher
                  ? "先修 · " + (d.graph[k].map((x: string) => d.nodes[x][0]).join("、") || "无")
                  : pct(report.marks[k])
              }}</small>
            </div>
          </button>
        </div>
        <button class="link" v-if="!teacher" @click="dialog = '全部章节'">
          浏览全部章节 <ChevronRight />
        </button>
      </section>
      <div class="stack">
        <component
          v-if="desktop && !teacher"
          :is="desktop.PathAdvice"
          :node="selected"
          @choose="chooseChapter"
          @practice="practise"
          @open="open"
          @diagnose="diagnosis(true)"
          @goal="diagnosis(false)"
        />
        <section class="card stack">
          <span class="eyebrow">{{ level[1] }}</span>
          <h2>{{ level[0] }}</h2>
          <p>{{ level[3] }}</p>
          <pre>{{ level[4] }}</pre>
          <p>{{ level[5] }}</p>
          <div class="actions">
            <button v-if="!teacher" class="soft" @click="practise">随堂自测</button
            ><button v-if="!teacher" class="btn" @click="chat(level[0])">
              <MessagesSquare />带着问题提问</button
            ><button v-else class="btn" @click="assign(undefined, selected)">按知识点出题</button>
          </div>
        </section>
        <section class="card">
          <h2>{{ teacher ? "教学资料" : "配套学习资源" }}</h2>
          <p v-if="!teacher && list.length">
            {{
              list[0].done
                ? "本节已读完，可结合错题复习"
                : list[0].rev
                  ? "优先续读上次打开的资料"
                  : "根据当前知识点匹配，未完成的资料排在前面"
            }}
          </p>
          <button class="line" v-for="a in list" @click="open(a)">
            <FileText />
            <div>
              <h3>{{ a.title }}</h3>
              <small>{{
                a.done
                  ? "已完成"
                  : a.rev
                    ? "上次读至第 " + a.page + " 页"
                    : a.slides && desktop
                      ? "PPT · " + a.slides.length + " 页"
                      : a.file
                        ? "含附件"
                        : "课程讲义"
              }}</small>
            </div>
            <span class="grow" /><ChevronRight />
          </button>
          <button
            v-if="!teacher"
            v-for="t in d.tasks.filter((t: any) => t.questions.some((q: any) => q.node === selected))"
            class="line"
            @click="work(t)"
          >
            <ClipboardList />{{ t.title }}<span class="grow" /><small>{{
              t.rows[0].grade ? "查看点评" : t.rows[0].submission ? "已提交" : "去练习"
            }}</small>
          </button>
        </section>
      </div>
    </div>
  </template>
  <div class="veil" v-if="dialog" @click.self="dialog = ''">
    <section class="dialog stack">
      <div class="row">
        <h2>{{ dialog }}</h2>
        <button class="icon" @click="dialog = ''"><X /></button>
      </div>
      <template v-if="['学习目标', '基础诊断'].includes(dialog)">
        <label
          >你希望学会什么？<select v-model="goal">
            <option v-for="(v, k) in d.goals" :value="k">{{ v }}</option>
            <option value="">按课程大纲学习</option>
          </select></label
        >
        <div class="callout" v-if="desktop">
          <strong>{{ d.goals[goal] || "按课程大纲学习" }}</strong>
          <p>
            共 {{ previewPath.length }} 个知识点，已达标的章节会跳过。可随时更改目标，保留成绩与阅读进度。
          </p>
          <div class="goal-preview">
            <span v-for="k in previewPath" :key="k" :class="{ completed: report.marks[k] >= 60 }"
              >{{ d.nodes[k][0] }} {{ report.marks[k] >= 60 ? "✓" : "" }}</span
            >
          </div>
          <strong v-if="dialog === '基础诊断'">已答 {{ answers.filter((v) => v != null).length }} / 6</strong>
        </div>
        <template v-if="dialog === '基础诊断'"
          ><p>以下题目仅用于选择学习起点，不计入成绩。已发布的正式测评优先。</p>
          <div v-for="(q, i) in d.bank" class="question">
            <h3>{{ i + 1 }}. {{ q.text }}</h3>
            <button
              v-for="(o, j) in q.choices"
              class="choice"
              :class="{ chosen: answers[i] === j }"
              @click="answers[i] = j"
            >
              {{ o }}
            </button>
          </div></template
        >
        <button class="btn" @click="finish">生成学习路径</button></template
      >
      <template v-else-if="dialog === '随堂自测'"
        ><p>自测供你检验理解，不计入正式成绩。</p>
        <h3>{{ practice.text }}</h3>
        <button
          v-for="(v, i) in practice.choices"
          class="choice"
          :class="{ chosen: response?.answer === i }"
          @click="checkChoice(Number(i))"
        >
          {{ v }}
        </button>
        <div class="callout" v-if="response">
          <h3>{{ response.correct ? "回答正确" : "再想一想" }}</h3>
          <p>{{ response.explain }}</p>
        </div>
        <button class="link" @click="chat(practice.text)">带着这道题问老师</button></template
      >
      <template v-else-if="dialog === '全部章节'"
        ><button class="line" v-for="(v, k) in d.nodes" @click="chooseChapter(String(k))">
          {{ v[0] }}<ChevronRight /></button
      ></template>
      <template v-else-if="dialog === '编辑先修关系'"
        ><p>每个章节可选择多项先修知识，按住 Ctrl 多选。禁止循环依赖。</p>
        <label v-for="(v, k) in d.nodes"
          >{{ v[0]
          }}<select multiple v-model="graph[k]">
            <option v-for="(n, j) in d.nodes" :disabled="j === k" :value="j">{{ n[0] }}</option>
          </select></label
        ><button
          class="btn"
          @click="
            act('graph', { graph }, '已更新图谱').then((r: any) => {
              if (r) dialog = ''
            })
          "
        >
          保存并更新路径
        </button></template
      >
      <template v-else-if="dialog === '发布资料'">
        <component
          v-if="desktop"
          :is="desktop.DeckUpload"
          :node="selected"
          label="发布课件到班级"
          @editing="editingDeck = $event"
          @ready="(_id: number, _title: string, k: string) => chooseChapter(k)"
        />
        <template v-if="!editingDeck"
          ><strong v-if="desktop">发布文字讲义或附件</strong
          ><label
            >知识点<select v-model="selected">
              <option v-for="(v, k) in d.nodes" :value="k">{{ v[0] }}</option>
            </select></label
          ><input v-model="title" placeholder="资料标题" /><textarea
            v-model="body"
            placeholder="学习内容，分隔页请单独一行输入 ---"
            rows="6"
          /><NativeField
            type="file"
            :accept="desktop ? '.pdf,.docx,.mp4,.txt' : '.pdf,.pptx,.docx,.mp4,.txt'"
            @change="file = ($event.target as HTMLInputElement).files?.[0]"
          /><button class="btn" @click="saveResource">发布到班级</button></template
        ></template
      >
      <template v-else-if="resource">
        <component v-if="desktop" :is="desktop.SlidePage" :item="resource" :page="page" />
        <pre v-else class="paper">{{ pages[page - 1] }}</pre>
        <video
          v-if="resource.file?.endsWith('.mp4')"
          :src="root + base + '/files/' + resource.file"
          controls
          @timeupdate="track"
          @pause="track"
          @ended="track"
        /><a v-else-if="resource.file" class="link" :href="root + base + '/files/' + resource.file"
          >下载资料附件</a
        >
        <div class="row">
          <button class="soft" :disabled="page === 1" @click="move(page - 1)">上一页</button>{{ page }} /
          {{ pages.length
          }}<button v-if="page < pages.length" class="soft" @click="move(page + 1)">下一页</button
          ><button
            v-else-if="!teacher && !resource.file?.endsWith('.mp4')"
            class="btn"
            @click="move(page, true)"
          >
            确认读完
          </button>
        </div>
        <button v-if="!teacher" class="link" @click="chat(resource.title + ' · 第 ' + page + ' 页')">
          向教师提问
        </button></template
      >
    </section>
  </div>
</template>
