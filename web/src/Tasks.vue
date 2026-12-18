<script setup lang="ts">
import { NativeField } from "./Native"
import { inject, ref, computed, watch } from "vue"
import {
  Plus,
  ChevronLeft,
  ClipboardList,
  X,
  ArrowRight,
  MessagesSquare,
  Check,
  PenLine,
  Trash2,
} from "lucide-vue-next"
import { api, root, dt, pct, answer, dateInput, stamp } from "./api"
const { me, d, teacher, quickTest, task, act, base, run, load, target, node, time, chat, go, assign, flash } =
  inject<any>("course")
const current = computed(() => d.value.tasks.find((t: any) => t.id === task.value))
const uid = ref(0),
  editing = ref<any>(),
  scores = ref<number[]>([]),
  note = ref(""),
  answers = ref<any[]>([]),
  file = ref<File>(),
  receipt = ref(""),
  version = ref(0),
  search = ref("")
const form = ref<any>(),
  question = ref<any>(),
  kind = ref("单选"),
  index = ref(0)
const row = computed(() => current.value?.rows.find((a: any) => !teacher.value || a.uid === uid.value))
const stale = computed(
  () =>
    !!row.value &&
    (teacher.value
      ? editing.value?.submission !== row.value.submission || editing.value?.grade !== row.value.grade
      : version.value !== row.value.version),
)
const can = computed(() => {
  const t = current.value,
    a = row.value
  return (
    a &&
    !teacher.value &&
    !stale.value &&
    time.value >= t.opens &&
    time.value < t.deadline &&
    !a.grade &&
    (!a.submission || t.retry)
  )
})
function reset() {
  const k = node.value || "clean"
  form.value = {
    title: target.value ? d.value.nodes[k][0] + " · 专项补练" : "",
    kind: target.value ? "补练" : quickTest.value ? "测验" : "作业",
    instructions: "",
    retry: true,
    questions: node.value ? d.value.bank.filter((q: any) => q.node === k).map((q: any) => ({ ...q })) : [],
    deadline: dateInput(time.value + (quickTest.value ? 600 : 86400 * 3)),
    opens: "",
    uid: target.value || null,
  }
  quickTest.value = false
  question.value = { node: k, text: "", correct: 0, points: 10, choices: ["", "", ""], explain: "" }
}
watch(
  task,
  () => {
    uid.value = 0
    editing.value = undefined
    receipt.value = ""
    file.value = undefined
    if (task.value === -1 && teacher.value) reset()
    else if (current.value && !teacher.value) {
      const a = row.value
      version.value = a.version
      answers.value = current.value.questions.map((q: any, i: number) => a.draft?.[i] ?? a.answers[i] ?? null)
    }
  },
  { immediate: true },
)
function status(t: any) {
  if (time.value < t.opens) return "未开放"
  if (teacher.value) return t.pending ? t.pending + " 份待批改" : t.submitted + " / " + t.count + " 已交"
  const r = t.rows[0]
  return r.grade
    ? r.points + " / " + t.maximum + " 分"
    : r.submission
      ? "待批改"
      : t.deadline <= time.value
        ? "已截止"
        : r.draft
          ? "已暂存"
          : "待完成"
}
function addQuestion() {
  const q = question.value
  if (!q.text.trim() || (kind.value === "单选" && q.choices.some((v: string) => !v.trim())))
    return flash("请填写题干和选项", "error")
  form.value.questions.push({ ...q, choices: kind.value === "单选" ? [...q.choices] : [] })
  question.value = { ...q, text: "", choices: ["", "", ""], explain: "", correct: 0 }
}
async function publish() {
  const f = form.value
  const result = await act(
    "publish",
    { ...f, opens: f.opens ? stamp(f.opens) : null, deadline: stamp(f.deadline) },
    "任务已发布",
  )
  if (result) task.value = result.task
}
async function submit(draft = false) {
  let name = ""
  if (!draft && file.value) {
    const fd = new FormData()
    fd.append("file", file.value)
    const up = await run(() => api(base.value + "/upload", fd))
    if (!up) return
    name = up.file
  }
  const result = await act(
    draft ? "draft" : "submit",
    { task: task.value, version: version.value, answers: answers.value, file: name },
    draft ? "已暂存" : "已提交",
  )
  if (result && !draft) {
    version.value = result.version
    receipt.value =
      "提交成功 · 第 " + result.version + " 版 · " + dt(result.created) + " · 回执 #" + result.submission
  }
}
function select(a: any) {
  uid.value = a.uid
  editing.value = a
  note.value = a.note
  scores.value = current.value.questions.map(
    (q: any, i: number) => a.scores[i] ?? (q.choices.length && q.correct === a.answers[i] ? q.points : 0),
  )
}
async function grade() {
  const a = editing.value
  if (
    await act(
      "grade",
      { submission: a.submission, grade: a.grade, note: note.value, scores: scores.value },
      "成绩和点评已发送给学生",
    )
  )
    uid.value = 0
}
</script>
<template>
  <div class="page-title">
    <div>
      <h1>{{ task === -1 ? "发布任务" : current?.title || "作业测验" }}</h1>
      <p v-if="current" class="task-summary">
        {{ current.kind }} · 满分 {{ current.maximum }} 分 · {{ dt(current.deadline) }} 截止
      </p>
    </div>
    <button class="btn" v-if="!task && teacher" @click="assign()"><Plus />发布任务</button
    ><button v-if="task" class="soft" @click="task = 0"><ChevronLeft />全部任务</button>
  </div>
  <div class="card stack" v-if="task === -1 && teacher">
    <div class="fields">
      <label
        >任务类型<select v-model="form.kind">
          <option v-for="k in ['作业', '测验', '考试', '报告', '补练', '课堂练习']">{{ k }}</option>
        </select></label
      >
      <label
        >发给<select v-model="form.uid">
          <option :value="null">全班学生</option>
          <option v-for="r in d.reports" :value="r.uid">{{ r.name }}</option>
        </select></label
      >
    </div>
    <input v-model="form.title" placeholder="任务标题" /><textarea
      rows="2"
      v-model="form.instructions"
      placeholder="任务说明（可选）"
    />
    <div class="fields">
      <label
        >开放时间（留空即刻开放）<NativeField
          class="date-field"
          type="datetime-local"
          v-model="form.opens" /></label
      ><label
        >截止时间（北京时间）<NativeField class="date-field" type="datetime-local" v-model="form.deadline"
      /></label>
    </div>
    <label class="inline"
      ><NativeField type="checkbox" v-model="form.retry" /> 允许截止前重交未批改答卷</label
    >
    <h2>试题 · {{ form.questions.length }}</h2>
    <div class="row callout" v-for="(q, i) in form.questions">
      <div>
        {{ Number(i) + 1 }}. {{ q.text }} · {{ q.points }} 分
        <small>{{ q.choices.length ? "答案：" + q.choices[q.correct] : "主观题" }}</small>
      </div>
      <button class="icon" @click="form.questions.splice(i, 1)"><Trash2 /></button>
    </div>
    <div class="row">
      <select v-model="index">
        <option v-for="(q, i) in d.bank" :value="i">{{ q.text }}</option></select
      ><button class="soft" @click="form.questions.push({ ...d.bank[index] })">从题库添加</button>
    </div>
    <div class="actions">
      <button class="soft" @click="form.questions = [...d.bank].sort(() => Math.random() - 0.5).slice(0, 5)">
        随机组卷 · 5 题</button
      ><button
        class="soft"
        @click="form.questions = Object.keys(d.nodes).map((k) => d.bank.find((q: any) => q.node === k))"
      >
        按知识点组卷 · 6 题
      </button>
    </div>
    <details>
      <summary>自定义题目</summary>
      <div class="stack">
        <div class="fields">
          <select v-model="kind">
            <option>单选</option>
            <option>简答 / 报告</option></select
          ><select v-model="question.node">
            <option v-for="(v, k) in d.nodes" :value="k">{{ v[0] }}</option>
          </select>
        </div>
        <textarea v-model="question.text" placeholder="输入题干或报告要求" />
        <template v-if="kind === '单选'"
          ><small>点选正确答案</small
          ><label v-for="(_, i) in question.choices" class="inline"
            ><NativeField type="radio" :value="i" v-model="question.correct" /><input
              v-model="question.choices[i]"
              :placeholder="'选项 ' + (Number(i) + 1)" /></label
        ></template>
        <input v-model="question.explain" placeholder="解析或评分标准" /><label
          >分值<input type="number" v-model.number="question.points" /></label
        ><button class="soft" @click="addQuestion">加入试卷</button>
      </div>
    </details>
    <button class="btn" @click="publish">确认发布</button>
  </div>
  <template v-else-if="current">
    <div class="card stack block" v-if="teacher">
      <div class="stats">
        <div>
          <small>已提交</small>
          <h2>{{ current.submitted }} / {{ current.count }}</h2>
        </div>
        <div>
          <small>客观题正确率</small>
          <h2>{{ pct(current.accuracy) }}</h2>
        </div>
        <div>
          <small>待批改</small>
          <h2>{{ current.pending }}</h2>
        </div>
      </div>
      <div class="row" v-for="(q, i) in current.questions">
        <span>{{ Number(i) + 1 }}. {{ q.text }}</span
        ><strong>{{ q.choices.length ? pct(current.rates[i]) : "主观题" }}</strong>
      </div>
      <small>仅统计有效提交中的客观题。未交者不计入，空答按错误计。</small>
      <div class="row" v-for="a in current.rows">
        <strong>{{ a.name }}</strong><span class="grow" /><small>{{
          a.grade ? a.points + " 分" : a.submission ? "待批改" : "未提交"
        }}</small
        ><button v-if="a.submission" class="soft" @click="select(a)">{{ a.grade ? "复核" : "批改" }}</button
        ><button class="link" @click="chat(current.title, a.uid)">私聊</button>
      </div>
    </div>
    <section v-if="row" class="card stack">
      <div class="row">
        <h2>{{ teacher ? row.name + " 的答卷" : status(current) }}</h2>
        <button class="link" @click="chat(current.title, teacher ? row.uid : undefined)">
          <MessagesSquare />{{ teacher ? "联系学生" : "问老师" }}
        </button>
      </div>
      <p v-if="current.instructions">{{ current.instructions }}</p>
      <div v-if="stale" class="callout">
        答卷或成绩已在其他设备更新。<button class="link" @click="task = 0">重新选择任务</button>
      </div>
      <div class="callout" v-if="!stale && (receipt || row.submission)">
        {{ receipt || "回执 #" + row.submission + " · 第 " + row.version + " 版 · " + dt(row.submitted) }}
      </div>
      <a v-if="row.file" :href="root + base + '/files/' + row.file" class="link">下载提交附件</a>
      <div v-if="row.grade" class="callout">
        <strong>教师点评 · {{ row.points }} / {{ current.maximum }} 分</strong>
        <p>{{ row.note }}</p>
      </div>
      <div v-for="(q, i) in current.questions" class="question">
        <h3>{{ Number(i) + 1 }}. {{ q.text }}（{{ q.points }} 分）</h3>
        <template v-if="can"
          ><template v-if="q.choices.length"
            ><button
              v-for="(o, j) in q.choices"
              class="choice"
              :class="{ chosen: answers[i] === j }"
              @click="answers[i] = j"
            >
              {{ o }}
            </button></template
          ><textarea rows="5" v-else v-model="answers[i]" placeholder="输入回答，或在下方上传报告" />
        </template>
        <template v-else>
          <pre class="paper">作答　{{ answer(q, row.answers[i]) }}</pre>
          <template v-if="teacher || row.grade"
            ><p v-if="q.choices.length">正确答案　{{ q.choices[q.correct] }}</p>
            <p>{{ q.explain }}</p>
            <label v-if="teacher && !q.choices.length"
              >评分<input type="number" v-model.number="scores[i]" :max="q.points" min="0" /></label
            ><strong v-else
              >得分　{{ teacher ? scores[i] : row.scores[i] }} / {{ q.points }}</strong
            ></template
          ></template
        >
      </div>
      <template v-if="can"
        ><label
          >附件（可选，PDF 或 DOCX）<NativeField
            type="file"
            accept=".docx,.pdf"
            @change="file = ($event.target as HTMLInputElement).files?.[0]"
        /></label>
        <div class="actions">
          <button class="soft" @click="submit(true)">暂存答案</button
          ><button class="btn" @click="submit(false)">{{ row.submission ? "重新提交" : "提交答卷" }}</button>
        </div></template
      >
      <template v-if="teacher && !stale">
        <textarea
          v-model="note"
          :placeholder="row.grade ? '请输入新的点评和改分原因' : '填写教师点评与下一步建议'"
        /><button class="btn" @click="grade">
          {{ row.grade ? "确认更正成绩" : "发布成绩与点评" }}
        </button></template
      >
    </section></template
  >
  <div class="card" v-else>
    <input v-model="search" placeholder="搜索任务名称" /><button
      v-for="t in d.tasks.filter((v: any) => v.title.includes(search))"
      class="line"
      @click="task = t.id"
    >
      <span class="tile"><ClipboardList /></span>
      <div>
        <h3>{{ t.title }}</h3>
        <small>{{ t.kind }} · {{ dt(t.deadline) }} 截止</small>
      </div>
      <span class="grow" /><span class="pill">{{ status(t) }}</span
      ><ArrowRight />
    </button>
    <p v-if="!d.tasks.length">尚无任务</p>
  </div>
</template>
