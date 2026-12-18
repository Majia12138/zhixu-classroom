<script setup lang="ts">
import { inject, ref, computed, watch, nextTick, onMounted, onUnmounted } from "vue"
import { Send, X, Hand, MessagesSquare, Reply } from "lucide-vue-next"
import { api, dt } from "./api"
const { d, teacher, me, base, act, busy } = inject<any>("course")
const props = defineProps<{ lesson: any; page: number; mark: any }>()
const questions = ref(false),
  text = ref(""),
  to = ref<any>(),
  log = ref<HTMLElement>(),
  entry = ref<HTMLTextAreaElement>()
const threads = computed(() =>
  d.value.threads.filter((t: any) => t.scope === "class" && t.lesson === props.lesson.id),
)
const studentQuestions = computed(() =>
  threads.value.filter((t: any) => (teacher.value ? t.owner !== me.value.id : t.owner === me.value.id)),
)
const feed = computed(() =>
  (questions.value ? studentQuestions.value : threads.value)
    .flatMap((t: any) =>
      t.messages.map((m: any, i: number) => ({
        ...m,
        thread: t.id,
        owner: t.name,
        context: i ? t.messages[0].text : t.context,
        reply: i > 0,
      })),
    )
    .sort((a: any, b: any) => a.id - b.id),
)
const pending = new Set<number>()
async function seen() {
  if (document.hidden) return
  for (const t of questions.value ? studentQuestions.value : threads.value) {
    const last = t.messages.at(-1).id
    if (t.unread && !pending.has(last)) {
      pending.add(last)
      api(base.value + "/actions/seen", { thread: t.id, last }).catch(() => pending.delete(last))
    }
  }
}
onMounted(() => document.addEventListener("visibilitychange", seen))
onUnmounted(() => document.removeEventListener("visibilitychange", seen))
watch(
  () => [feed.value.at(-1)?.id, questions.value],
  async () => {
    const el = log.value
    const atBottom = !el || el.scrollHeight - el.scrollTop - el.clientHeight < 60
    await nextTick()
    if (log.value && atBottom) log.value.scrollTop = log.value.scrollHeight
    seen()
  },
  { immediate: true },
)
function focus(m?: any) {
  to.value = m
  nextTick(() => entry.value?.focus())
}
defineExpose({ focus })
async function send() {
  const value = text.value.trim()
  if (!value || busy.value) return
  const body = to.value
    ? { thread: to.value.thread, text: value }
    : {
        scope: "class",
        lesson: props.lesson.id,
        context: props.lesson.title + (props.lesson.asset ? " · 第 " + props.page + " 页" : ""),
        text: value,
      }
  const result = await act(to.value ? "reply" : "ask", body)
  if (result) {
    if (text.value.trim() === value) text.value = ""
    to.value = null
    questions.value = false
    await nextTick()
    if (log.value) log.value.scrollTop = log.value.scrollHeight
  }
}
</script>
<template>
  <section class="card stream">
    <div class="feed-tabs">
      <button :class="{ on: !questions }" @click="questions = false">课堂互动</button>
      <button :class="{ on: questions }" @click="questions = true">
        {{ teacher ? "学生提问" : "我的提问"
        }}<b v-if="studentQuestions.length">{{ studentQuestions.length }}</b>
      </button>
    </div>
    <div class="stream-log" ref="log" role="log" aria-live="polite">
      <div v-if="!feed.length" class="center quiet">
        <MessagesSquare />
        <p>{{ questions ? "暂时没有提问" : teacher ? "向全班提个问题吧" : "有问题可以发到这里" }}</p>
      </div>
      <div v-for="m in feed" :key="m.id" class="feed-item">
        <span class="avatar" :class="'tint-' + (m.uid % 4)">{{ m.name?.[0] }}</span>
        <div class="grow">
          <div class="inline">
            <strong>{{ m.name }}</strong
            ><small>{{ dt(m.created).slice(-5) }}</small
            ><button v-if="m.uid !== me.id" class="link" @click="focus(m)"><Reply />回复</button>
          </div>
          <small v-if="m.reply" class="ellipsis">回复 {{ m.owner }} · {{ m.context }}</small>
          <div class="bubble" :class="{ own: m.uid === me.id }">{{ m.text }}</div>
        </div>
      </div>
    </div>
    <button v-if="teacher && lesson.asset" class="concern" @click="focus()">
      <Hand />{{ mark.puzzled || 0 }} 人有疑问 · {{ mark.saved || 0 }} 人收藏<span class="grow" />回应全班
    </button>
    <div v-if="to" class="row responding">
      <small class="ellipsis">回复 {{ to.name }} · {{ to.text }}</small
      ><button class="icon" @click="focus()"><X /></button>
    </div>
    <div class="send-line">
      <textarea
        ref="entry"
        v-model="text"
        maxlength="2000"
        rows="1"
        :placeholder="to ? '写下回复…' : teacher ? '发给全班…' : '向全班提问…'"
        @keydown.enter.exact="$event.isComposing || ($event.preventDefault(), send())"
      />
      <button class="btn" :disabled="busy || !text.trim()" aria-label="发送" @click="send"><Send /></button>
    </div>
  </section>
</template>
