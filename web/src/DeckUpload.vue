<script setup lang="ts">
import { inject, ref, shallowRef, onUnmounted, computed } from "vue"
import { FolderOpen, ChevronLeft, ChevronRight, X, Pause } from "lucide-vue-next"
import { NativeField } from "./Native"
import { api, key } from "./api"
import { openDeck, pagesPerRelease, type Deck } from "./deck"

const { d, base, load, flash } = inject<any>("course")
const props = defineProps<{ node?: string; label?: string }>()
const emit = defineEmits(["ready", "editing"])
const deck = shallowRef<Deck>(),
  image = ref(""),
  page = ref(1),
  from = ref(1),
  to = ref(1)
const title = ref(""),
  section = ref(""),
  progress = ref(""),
  error = ref(""),
  size = ref(""),
  completed = ref(0)
const publishing = ref(false),
  paused = ref(false),
  reading = ref(false),
  saving = ref(false),
  retrying = ref(false)
const count = computed(() => to.value - from.value + 1)
const valid = computed(
  () =>
    Number.isInteger(from.value) &&
    Number.isInteger(to.value) &&
    from.value > 0 &&
    to.value <= (deck.value?.count || 0) &&
    count.value >= 1 &&
    count.value <= pagesPerRelease,
)
const locked = computed(() => publishing.value || reading.value || saving.value)
let source = new AbortController()
let preview: Blob | undefined
let uploadKey = ""
let uploadParams = ""
const published = new Map<number, string>()
function dispose() {
  source.abort()
  if (image.value) URL.revokeObjectURL(image.value)
  image.value = ""
  preview = undefined
  deck.value = undefined
  published.clear()
}
function clear() {
  dispose()
  uploadKey = ""
  progress.value = error.value = ""
  completed.value = 0
  publishing.value = reading.value = paused.value = saving.value = retrying.value = false
  emit("editing", false)
}
onUnmounted(dispose)
const message = (e: any) =>
  /[\u4e00-\u9fff]/.test(e?.message)
    ? e.message
    : "课件读取失败，请在 PowerPoint 或 WPS 中另存为未加密的 PPTX 后重试"
async function show(n: number) {
  if (!deck.value || locked.value || n < 1 || n > deck.value.count || !Number.isInteger(n)) return
  const { signal } = source
  reading.value = true
  error.value = ""
  try {
    const blob = await deck.value.render(n - 1)
    if (signal.aborted) return
    if (image.value) URL.revokeObjectURL(image.value)
    preview = blob
    image.value = URL.createObjectURL(blob)
    page.value = n
  } catch (e) {
    if (!signal.aborted) error.value = message(e)
  } finally {
    if (!signal.aborted) reading.value = false
  }
}
async function choose(e: Event) {
  const field = e.target as HTMLInputElement
  const file = field.files?.[0]
  if (!file) return
  field.value = ""
  clear()
  source = new AbortController()
  const { signal } = source
  emit("editing", true)
  title.value = file.name.replace(/\.pptx$/i, "").slice(0, 100)
  section.value = props.node || Object.keys(d.value.nodes)[0]
  size.value = (file.size / 1048576).toFixed(1) + " MB"
  progress.value = "正在读取课件目录…"
  try {
    const opened = await openDeck(file, signal)
    if (signal.aborted) return
    deck.value = opened
    from.value = page.value = 1
    to.value = Math.min(pagesPerRelease, opened.count)
    progress.value = ""
    await show(1)
  } catch (e) {
    if (!signal.aborted) {
      clear()
      error.value = message(e)
    }
  }
}
function selectRange() {
  if (!valid.value) return
  if (page.value < from.value || page.value > to.value) show(from.value)
}
async function publish() {
  if (!valid.value || !title.value.trim() || publishing.value || reading.value || !deck.value) return
  const path = base.value
  const { signal } = source
  const start = from.value,
    end = to.value
  publishing.value = true
  paused.value = retrying.value = false
  error.value = ""
  completed.value = 0
  let n = start
  try {
    for (; n <= end; n++) {
      if (signal.aborted || paused.value) return
      if (!published.has(n)) {
        progress.value = "转换原第 " + n + " 页"
        const blob = n === page.value && preview ? preview : await deck.value.render(n - 1)
        if (signal.aborted || paused.value) return
        const form = new FormData()
        form.append("file", blob, "slide.jpg")
        progress.value = "同步原第 " + n + " 页"
        const { file } = await api(path + "/upload", form)
        if (signal.aborted) return
        published.set(n, file)
      }
      completed.value++
    }
    if (signal.aborted || paused.value) return
    const slides = Array.from({ length: count.value }, (_, i) => published.get(start + i))
    // Retain the same request key if saving succeeds but the connection drops before acknowledgement.
    saving.value = true
    const signature = JSON.stringify([section.value, slides, title.value.trim()])
    if (!uploadKey || signature !== uploadParams) uploadKey = key()
    uploadParams = signature
    progress.value = "正在保存课件…"
    const { id } = await api(
      path + "/resources",
      { node: section.value, slides, title: title.value.trim() },
      "POST",
      uploadKey,
    )
    if (signal.aborted) return
    await load()
    if (signal.aborted) return
    const name = title.value.trim()
    clear()
    emit("ready", id, name, section.value)
    flash("已保存 " + slides.length + " 页到本班课程资料", "success")
  } catch (e: any) {
    if (!signal.aborted) {
      retrying.value = true
      error.value =
        (n <= end ? "原第 " + n + " 页未完成。" : "") +
        (e instanceof TypeError ? "网络连接中断，请恢复网络后重试" : message(e))
    }
  } finally {
    if (!signal.aborted) {
      progress.value = ""
      publishing.value = false
      saving.value = false
    }
  }
}
</script>
<template>
  <div class="deck-import">
    <label v-if="!deck && !progress" class="picker">
      <FolderOpen /><span
        ><strong>打开本地 PPTX</strong><small>最大 1 GB · 按页预览，可选范围 · 不上传原文件</small></span
      >
      <NativeField type="file" accept=".pptx" @change="choose" />
    </label>
    <div v-if="deck" class="deck-preview">
      <div class="row">
        <strong>本机预览 · {{ size }} · 共 {{ deck.count }} 页</strong
        ><button class="icon" aria-label="取消上传" :disabled="publishing" @click="clear"><X /></button>
      </div>
      <div class="deck-sheet">
        <img v-if="image" :src="image" :alt="'预览第 ' + page + ' 页'" />
        <span v-if="reading" role="status">正在生成预览…</span>
      </div>
      <div class="row deck-scrub">
        <button
          class="outline"
          aria-label="预览上一页"
          :disabled="locked || page <= 1"
          @click="show(page - 1)"
        >
          <ChevronLeft />
        </button>
        <input
          type="range"
          min="1"
          :max="deck.count"
          :value="page"
          :disabled="locked"
          aria-label="预览页码"
          @change="show(Number(($event.target as HTMLInputElement).value))"
        />
        <strong>{{ page }} / {{ deck.count }}</strong>
        <button
          class="outline"
          aria-label="预览下一页"
          :disabled="locked || page >= deck.count"
          @click="show(page + 1)"
        >
          <ChevronRight />
        </button>
      </div>
      <div class="deck-range">
        <b>同步范围</b>
        <input
          v-model.number="from"
          @change="selectRange"
          aria-label="起始页"
          type="number"
          min="1"
          :max="deck.count"
          :disabled="locked"
        />
        至
        <input
          v-model.number="to"
          @change="selectRange"
          aria-label="结束页"
          type="number"
          min="1"
          :max="deck.count"
          :disabled="locked"
        />
        页
        <span v-if="valid" class="accent">共 {{ count }} 页</span>
      </div>
      <small v-if="!valid || deck.count > pagesPerRelease" :class="{ warn: !valid }"
        >单次最多 {{ pagesPerRelease }} 页，请选取本节授课范围。发布后从第 1 页开始编号。</small
      >
      <div class="fields">
        <label>课件名称<input v-model="title" maxlength="100" :disabled="publishing || saving" /></label>
        <label
          >所属知识点<select v-model="section" :disabled="publishing || saving">
            <option v-for="(node, k) in d.nodes" :key="k" :value="k">{{ node[0] }}</option>
          </select></label
        >
      </div>
      <small>确认后只上传选中页的静态图片。动画和音视频不播放，班级成员课后可回看。</small>
      <div v-if="publishing || paused || retrying" class="deck-progress" role="status">
        <div class="row">
          <strong>{{ publishing ? progress : paused ? "已暂停，保留本页可继续" : "同步未完成" }}</strong><span
            >{{ completed }} / {{ count }}</span
          >
          <button v-if="publishing && !saving" class="link" :disabled="paused" @click="paused = true">
            <Pause />{{ paused ? "暂停中" : "暂停" }}
          </button>
        </div>
        <div class="meter">
          <div :style="{ width: (valid ? Math.min(100, (completed / count) * 100) : 0) + '%' }" />
        </div>
      </div>
      <button
        v-if="!publishing"
        class="btn"
        :disabled="!title.trim() || !valid || reading || !image"
        @click="publish"
      >
        {{ retrying ? "重试上传" : paused ? "继续同步" : label || "上传并选用" }}
      </button>
    </div>
    <div v-else-if="progress" class="callout row" role="status">
      {{ progress }}<button class="link" @click="clear">取消</button>
    </div>
    <p v-if="error" role="alert" class="scan-error">{{ error }}</p>
  </div>
</template>
