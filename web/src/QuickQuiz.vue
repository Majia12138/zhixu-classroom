<script setup lang="ts">
import { computed, inject, ref, watch } from "vue"
import { X, Timer, Plus, Trash2, Send, Check, ChevronDown } from "lucide-vue-next"
import QuizResult from "./QuizResult.vue"
const { d, teacher, busy, act, time, flash } = inject<any>("course")
const props = defineProps<{ node?: string }>()
const live = computed(() => d.value.live)
const q = computed(() => live.value?.board?.quizzes[0])
const left = computed(() => Math.max(0, Math.ceil(q.value?.until - time.value)))
const ended = computed(() => !!(q.value?.ended || (q.value?.until && !left.value)))
const mode = ref(""),
  seconds = ref(60),
  value = ref(""),
  draft = ref<any>(),
  editKey = ref(false),
  bankId = ref(-1)
const kinds = ["单选", "多选", "判断", "填空", "简答"]
const options = computed(() => ["单选", "多选"].includes(draft.value.kind))
function select(v: string, i: number, kind: string) {
  const letter = String(i)
  return kind !== "多选"
    ? letter
    : v.includes(letter)
      ? v.replace(letter, "")
      : [...v, letter].sort().join("")
}
function fill(i: number) {
  bankId.value = i
  const b = d.value.bank[i]
  draft.value = b
    ? {
        kind: "单选",
        node: b.node,
        text: b.text,
        choices: [...b.choices],
        correct: String(b.correct),
        explain: b.explain,
      }
    : {
        kind: "单选",
        node: props.node || "syntax",
        text: "",
        choices: ["", "", "", ""],
        correct: "",
        explain: "",
      }
  editKey.value = !b
}
function change(kind: string) {
  if (kind === draft.value.kind) return
  bankId.value = -1
  Object.assign(draft.value, {
    kind,
    correct: "",
    choices: kind === "判断" ? ["正确", "错误"] : ["单选", "多选"].includes(kind) ? ["", "", "", ""] : [],
  })
  editKey.value = true
}
function remove(i: number) {
  draft.value.choices.splice(i, 1)
  draft.value.correct = ""
}
function compose() {
  if (!draft.value)
    fill(
      Math.max(
        0,
        d.value.bank.findIndex((b: any) => b.node === props.node),
      ),
    )
  mode.value = "出题"
}
function open() {
  if (q.value) mode.value = "答题"
  else if (teacher.value) compose()
}
function close() {
  mode.value = ""
}
defineExpose({ open, close })
function send(event: string, params: any = {}) {
  return act("session", { lesson: live.value.id, event, quiz: q.value?.id, ...params })
}
async function publish() {
  if (
    !draft.value.text.trim() ||
    !draft.value.correct.trim() ||
    draft.value.choices.some((v: string) => !v.trim())
  ) {
    editKey.value = true
    return flash("请补全题目、选项及参考答案", "error")
  }
  if (!live.value) {
    close()
    editKey.value = false
    return flash("已在当前课堂页备好题。开课后点随堂测验即可发送。", "success")
  }
  if (await send("sendQuiz", { ...draft.value, seconds: seconds.value })) {
    mode.value = "答题"
    draft.value = null
  }
}
watch(() => live.value?.id, close)
watch(
  () => [live.value?.id, q.value?.id].join("."),
  () => {
    value.value = ""
  },
)
watch(
  () =>
    !teacher.value && live.value?.signed && q.value
      ? [live.value.id, q.value.id, q.value.released || 0].join(".")
      : "",
  (v, prev) => {
    if (v && (!ended.value || (prev && q.value.released))) open()
  },
  { immediate: true },
)
</script>
<template>
  <div class="veil quiz-veil" v-if="mode && ((mode === '出题' && draft) || q)" @click.self="close">
    <section class="dialog stack quiz-box" role="dialog" aria-label="随堂测验">
      <div class="row">
        <h2 class="inline">
          <Timer />{{ mode === "出题" ? (live ? "随堂测验" : "课前备题") : "第 " + q.id + " 题 · " + q.kind }}
        </h2>
        <strong v-if="live" class="pill">{{
          live.asset ? "课件第 " + (mode === "出题" ? live.page : q.page) + " 页" : live.title
        }}</strong>
        <button class="icon" aria-label="关闭测验" @click="close"><X /></button>
      </div>
      <template v-if="mode === '出题'">
        <label
          >从题库选择或自行编写<select
            aria-label="随堂题库"
            :value="bankId"
            @change="fill(Number(($event.target as HTMLSelectElement).value))"
          >
            <option value="-1">自行编写</option>
            <option v-for="(b, i) in d.bank" :value="i" :key="i">
              {{ d.nodes[b.node][0] }} · {{ b.text }}
            </option>
          </select></label
        >
        <div class="quiz-kinds">
          <button v-for="k in kinds" :class="{ active: k === draft.kind }" @click="change(k)">{{ k }}</button>
        </div>
        <textarea
          v-model="draft.text"
          maxlength="1000"
          rows="2"
          placeholder="输入题干或引用当前幻灯片的问题"
        />
        <template v-if="options">
          <div v-for="(_, i) in draft.choices" :key="i" class="row">
            <b>{{ "ABCDEF"[Number(i)] }}</b><input
              v-model="draft.choices[i]"
              maxlength="180"
              :aria-label="'选项 ' + (Number(i) + 1)"
              placeholder="输入选项"
            />
            <button
              class="icon"
              :disabled="draft.choices.length <= 2"
              aria-label="移除选项"
              @click="remove(Number(i))"
            >
              <Trash2 />
            </button>
          </div>
          <button v-if="draft.choices.length < 6" class="link" @click="draft.choices.push('')">
            <Plus />增加选项
          </button>
        </template>
        <button class="link" @click="editKey = !editKey">
          <ChevronDown />{{ editKey ? "收起答案与解析" : "设置答案与解析（投屏时可见）" }}
        </button>
        <div v-if="editKey" class="stack callout">
          <div v-if="draft.choices.length" class="actions">
            正确答案
            <button
              v-for="(o, i) in draft.choices"
              :class="draft.correct.includes(i) ? 'btn' : 'soft'"
              @click="draft.correct = select(draft.correct, Number(i), draft.kind)"
            >
              {{ draft.kind === "判断" ? o : "ABCDEF"[Number(i)] }}
            </button>
          </div>
          <label v-else
            >{{ draft.kind === "简答" ? "参考答案 · 不自动判分" : "标准答案 · 去掉首尾空格后精确匹配"
            }}<input v-model="draft.correct" maxlength="800"
          /></label>
          <textarea
            rows="2"
            maxlength="1000"
            v-model="draft.explain"
            placeholder="添加解题思路（公布后可见）"
          />
        </div>
        <div class="fields">
          <label
            >知识点<select v-model="draft.node">
              <option v-for="(n, k) in d.nodes" :value="k">{{ n[0] }}</option>
            </select></label
          >
          <label
            >答题时长<select v-model="seconds">
              <option v-for="n in [0, 15, 30, 60, 90, 120, 180, 300, 600]" :value="n">
                {{ n ? n + " 秒" : "不限时" }}
              </option>
            </select></label
          >
        </div>
        <small v-if="!live">备题保存在当前课堂页，刷新或离开页面后清空。</small>
        <small v-else>发给本节课已签到的新版网页学生，公布答案后用于调整推荐，不计入作业成绩。</small>
        <button class="btn" :disabled="busy" @click="publish">
          <Send />{{ live ? "发送题目" : "备好此题" }}
        </button>
      </template>
      <template v-else>
        <div class="quiz-timing row">
          <strong>{{
            q.released
              ? "已公布答案"
              : ended
                ? "已收答"
                : q.until
                  ? "剩余 " + left + " 秒"
                  : "答题中 · 不限时"
          }}</strong>
          <span>{{ q.submitted }} / {{ live.signs }} 人已交</span>
        </div>
        <div class="meter">
          <div :style="{ width: (live.signs ? (q.submitted / live.signs) * 100 : 0) + '%' }" />
        </div>
        <h2 class="quiz-text">{{ q.text }}</h2>
        <button
          v-for="(c, i) in q.choices"
          :key="i"
          class="quiz-choice"
          :class="{
            picked: !teacher && (q.mine ?? value).includes(i),
            right: q.released && q.correct.includes(i),
          }"
          :disabled="teacher || ended || q.mine != null"
          @click="value = select(value, Number(i), q.kind)"
        >
          <i
            v-if="q.counts"
            :style="{ width: (q.submitted ? (q.counts[i] * 100) / q.submitted : 0) + '%' }"
          />
          <b>{{ "ABCDEF"[Number(i)] }}</b><span>{{ c }}</span>
          <strong v-if="q.counts"
            >{{ q.counts[i] }} 人 ·
            {{ q.submitted ? Math.round((q.counts[i] * 100) / q.submitted) : 0 }}%</strong
          >
          <Check v-if="q.released && q.correct.includes(i)" />
        </button>
        <template v-if="!teacher && !ended && q.mine == null">
          <textarea
            v-if="!q.choices.length"
            v-model="value"
            maxlength="800"
            rows="4"
            placeholder="写下你的回答"
          />
          <button
            class="btn"
            :disabled="busy || !value.trim() || !live.signed"
            @click="send('answer', { value })"
          >
            提交答案
          </button>
          <small>每人限交一次。{{ q.kind === "多选" ? "请选择所有正确选项。" : "" }}</small>
        </template>
        <strong class="accent" v-if="!teacher && q.mine != null && !q.released"
          >已提交，等待老师公布答案</strong
        >
        <QuizResult v-if="teacher || ended || q.mine != null" :key="q.id" :q="q" />
        <div v-if="teacher" class="actions">
          <button
            v-if="q.until && !q.stopped && !q.released"
            class="soft"
            :disabled="busy"
            @click="send('extendQuiz')"
          >
            加时 30 秒
          </button>
          <button v-if="!ended" class="btn" :disabled="busy" @click="send('stopQuiz')">结束答题</button>
          <button v-else-if="!q.released" class="btn" :disabled="busy" @click="send('revealQuiz')">
            公布答案
          </button>
          <button v-else class="btn" @click="compose">再发一题</button>
          <button class="soft" @click="close">继续授课</button>
        </div>
        <button v-else class="soft" @click="close">返回课堂</button>
      </template>
    </section>
  </div>
</template>
