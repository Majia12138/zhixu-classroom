<script setup lang="ts">
import { computed, inject, ref } from "vue"
import {
  Users,
  X,
  Send,
  ScanLine,
  PanelRight,
  MessageSquareText,
  PencilLine,
  Radio,
  Hand,
  ChartColumn,
  Shuffle,
} from "lucide-vue-next"
const { teacher, d, busy, act, time } = inject<any>("course")
const props = defineProps<{ lesson: any; full: boolean; race?: any; poll?: any; current?: any }>()
defineEmits(["quiz", "begin", "vote", "sign", "buzz"])
const b = computed(() => props.lesson.board || { posts: [], groups: [], quizzes: [] })
const q = computed(() => b.value.quizzes[0])
const share = computed(() => b.value.posts.find((p: any) => p.id === b.value.share))
const dialog = ref(""),
  comment = ref(""),
  count = ref(2),
  stream = ref(false),
  folded = ref(false),
  hiddenPost = ref(0)
const chats = computed(() =>
  !stream.value
    ? []
    : d.value.threads
        .filter((t: any) => t.scope === "class" && t.lesson === props.lesson.id)
        .flatMap((t: any) => t.messages)
        .filter((m: any) => time.value - m.created < 13 && !m.ai)
        .sort((a: any, b: any) => a.id - b.id)
        .slice(-3),
)
async function send(event: string, data: any = {}) {
  if (await act("session", { lesson: props.lesson.id, event, ...data })) {
    if (event === "post") comment.value = ""
    if (event === "sharePost") {
      dialog.value = ""
      hiddenPost.value = 0
    }
  }
}
</script>
<template>
  <div class="room-tools" :class="{ floating: full, folded: full && folded }">
    <button v-if="full" @click="folded = !folded"><PanelRight />{{ folded ? "互动" : "收起" }}</button>
    <template v-if="!full || !folded">
      <template v-if="full && teacher">
        <button @click="$emit('sign')"><ScanLine />签到码</button>
        <button @click="$emit('begin', '抽签提问')"><Shuffle />抽签</button>
        <button :disabled="!!race" @click="$emit('begin', '发起抢答')"><Hand />抢答</button>
        <button @click="$emit('vote')"><ChartColumn />投票</button>
      </template>
      <template v-else-if="full">
        <button v-if="race" :disabled="!lesson.signed" @click="$emit('buzz')">立即抢答</button>
        <button v-if="poll" @click="$emit('vote')">课堂投票</button>
      </template>
      <button
        v-if="(teacher && full) || q"
        class="tool-quiz"
        :disabled="!teacher && !lesson.signed"
        @click="$emit('quiz')"
      >
        <PencilLine />{{
          !q
            ? "随堂测验"
            : q.released
              ? "测验解析"
              : q.ended
                ? "已收答"
                : teacher
                  ? "已交 " + q.submitted + " 份"
                  : q.mine != null
                    ? "已提交"
                    : "立即答题"
        }}
      </button>
      <button @click="dialog = '课堂分组'">
        <Users />{{ b.myGroup ? "第 " + b.myGroup + " 组" : "分组" }}
      </button>
      <button @click="dialog = '课堂投稿'">
        <Send />投稿{{ b.posts.length ? " " + b.posts.length : "" }}
      </button>
      <button :aria-pressed="stream" @click="stream = !stream" title="仅在本机展示本节课公开发言">
        <MessageSquareText />弹幕{{ stream ? "开" : "关" }}
      </button>
    </template>
  </div>
  <div class="on-screen" v-if="full && current && !folded">
    <Radio />{{
      current.winner
        ? "获答者 " + current.winner
        : race
          ? "抢答 " + Math.ceil(race.ends - time) + " 秒"
          : "抢答结束"
    }}
    · {{ current.prompt }}
  </div>
  <div v-if="stream" class="class-comments" :class="{ wide: full }">
    <div v-for="m in chats" :key="m.id">{{ m.text.slice(0, 70) }}</div>
  </div>
  <div class="veil" v-if="dialog" @click.self="dialog = ''">
    <section class="dialog stack" role="dialog" :aria-label="dialog">
      <div class="row">
        <h2>{{ dialog }}</h2>
        <button class="icon" aria-label="关闭互动" @click="dialog = ''"><X /></button>
      </div>
      <template v-if="dialog === '课堂分组'">
        <template v-if="teacher">
          <small v-if="lesson.signs < 2">至少两名学生签到后可以随机均分。</small>
          <div v-else class="row">
            <label
              >将 {{ lesson.signs }} 位已签到学生分为<select v-model="count">
                <option v-for="n in Math.min(20, lesson.signs) - 1" :value="n + 1">{{ n + 1 }} 组</option>
              </select></label
            >
            <button class="btn" :disabled="busy" @click="send('group', { count })">
              {{ b.groups.length ? "重新分组" : "随机分组" }}
            </button>
          </div>
        </template>
        <p v-else-if="!b.myGroup">
          {{ lesson.signed ? "等待老师分组，如为迟到加入请联系老师重新分组。" : "请先签到。" }}
        </p>
        <div v-for="(g, i) in b.groups" :key="i" :class="{ callout: i + 1 === b.myGroup }">
          <h3>第 {{ i + 1 }} 组 · {{ g.length }} 人</h3>
          <p>{{ g.join("、") }}</p>
        </div>
      </template>
      <template v-else>
        <template v-if="!teacher">
          <p>只有老师能查看你的署名投稿。老师可选择投屏给全班。</p>
          <textarea v-model="comment" rows="5" maxlength="1000" placeholder="提交解题过程或 Python 代码" />
          <button
            class="btn"
            :disabled="busy || !comment.trim() || !lesson.signed"
            @click="send('post', { text: comment })"
          >
            {{ lesson.signed ? "提交给老师" : "请先签到" }}
          </button>
        </template>
        <p v-if="!b.posts.length">还没有投稿。</p>
        <article v-for="post in b.posts" :key="post.id" class="callout stack">
          <h3>{{ post.name }} · 第 {{ post.page }} 页</h3>
          <div class="quiz-text">{{ post.text }}</div>
          <div v-if="teacher" class="actions">
            <button v-if="b.share === post.id" class="soft" @click="send('sharePost', { post: 0 })">
              结束投屏
            </button>
            <button v-else class="btn" @click="send('sharePost', { post: post.id, anonymous: true })">
              匿名投屏
            </button>
          </div>
        </article>
      </template>
    </section>
  </div>
  <section class="class-projection stack" v-if="share && hiddenPost !== share.id">
    <h3>{{ b.anonymous ? "匿名同学" : share.name }} · 课堂投稿</h3>
    <div class="quiz-text">{{ share.text }}</div>
    <button v-if="teacher" class="soft" @click="send('sharePost', { post: 0 })">结束投屏</button>
    <button v-else class="soft" @click="hiddenPost = share.id">收起投稿</button>
  </section>
</template>
