<script setup lang="ts">
import { inject, ref, computed, onBeforeUnmount, onMounted, onUnmounted, watch } from "vue"
import {
  Radio,
  CloudUpload,
  Maximize2,
  Minimize2,
  LayoutGrid,
  ChevronLeft,
  ChevronRight,
  PencilLine,
  Undo2,
  Trash2,
  X,
  Presentation,
} from "lucide-vue-next"
import SlidePage from "./SlidePage.vue"
import { root } from "./api"
const props = defineProps<{ item: any; lesson: any; page: number; follow: boolean }>()
const emit = defineEmits(["step", "follow", "upload", "expanded"])
const { teacher, base, online, busy } = inject<any>("course")
const expanded = ref(false),
  grid = ref(false),
  drawing = ref(false)
const sheet = ref<HTMLElement>()
watch(expanded, (v) => emit("expanded", v))
onBeforeUnmount(() => {
  if (expanded.value && document.fullscreenElement === document.documentElement)
    document.exitFullscreen().catch(() => {})
})
const lines = ref<Record<number, string[]>>({})
const strokes = computed(() => lines.value[props.page] || [])
let pointer: number | null = null
const pages = computed<string[]>(() => props.item?.body.split("\n---\n") || [])
function toggleDrawing() {
  drawing.value = !drawing.value
  grid.value = false
}
function step(n: number) {
  if (n < 1 || n > pages.value.length || busy.value) return
  grid.value = false
  emit("step", n)
}
function ink(e: PointerEvent, start = false) {
  if (!sheet.value) return
  if (start) {
    if (pointer !== null) return
    pointer = e.pointerId
    sheet.value.setPointerCapture(e.pointerId)
    ;(lines.value[props.page] ??= []).push("")
  }
  if (pointer !== e.pointerId || !strokes.value.length) return
  const b = sheet.value.getBoundingClientRect()
  const x = Math.round((1000 * (e.clientX - b.left)) / b.width),
    y = Math.round((1000 * (e.clientY - b.top)) / b.height)
  const i = strokes.value.length - 1
  strokes.value[i] += x + "," + y + " "
}
watch(
  () => props.page,
  () => {
    pointer = null
  },
)
async function expand() {
  if (expanded.value) {
    expanded.value = false
    if (document.fullscreenElement === document.documentElement) await document.exitFullscreen()
  } else {
    expanded.value = true
    try {
      await document.documentElement.requestFullscreen()
    } catch {
      /* A fixed stage still works if browser fullscreen is unavailable. */
    }
  }
}
function resize() {
  expanded.value = document.fullscreenElement === document.documentElement
}
function onKey(e: KeyboardEvent) {
  if (e.key === "Escape") {
    if (grid.value) grid.value = false
    else if (expanded.value) expand()
    return
  }
  if (
    document.querySelector(".veil") ||
    e.altKey ||
    e.ctrlKey ||
    e.metaKey ||
    (e.target as HTMLElement)?.closest("input,textarea,select,[contenteditable]")
  )
    return
  if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
    e.preventDefault()
    step(props.page + (e.key === "ArrowRight" ? 1 : -1))
  }
}
onMounted(() => {
  window.addEventListener("keydown", onKey)
  document.addEventListener("fullscreenchange", resize)
})
onUnmounted(() => {
  window.removeEventListener("keydown", onKey)
  document.removeEventListener("fullscreenchange", resize)
})
</script>
<template>
  <section class="card player" :class="{ expanded }">
    <div class="deck-bar">
      <span class="file-icon">{{ item?.slides ? "PPT" : "讲义" }}</span>
      <h2 class="ellipsis" :title="item?.title || lesson.title">{{ item?.title || lesson.title }}</h2>
      <span class="live-status" :class="{ paused: !online || !follow }"
        ><Radio />{{ !online ? "重连中" : follow ? "同步中" : "自由翻页" }}</span
      >
      <span class="grow" />
      <button v-if="teacher && !expanded" class="outline" @click="emit('upload')">
        <CloudUpload />上传 PPT
      </button>
      <button v-if="item" class="outline" @click="expand">
        <Minimize2 v-if="expanded" /><Maximize2 v-else />{{ expanded ? "退出全屏" : "全屏" }}
      </button>
    </div>
    <div class="stage">
      <div v-if="!item" class="empty">
        <Presentation />
        <h2>{{ lesson.title }}</h2>
        <p>{{ teacher ? "上传 PPTX 或从课程资料中选择讲义" : "等待老师展示课件，可先签到和提问" }}</p>
        <button class="btn" v-if="teacher" @click="emit('upload')">选择课件</button>
      </div>
      <SlidePage v-else :key="page" :item="item" :page="page" />
      <div
        class="ink-layer"
        v-if="drawing || strokes.length"
        :class="{ drawing }"
        ref="sheet"
        @pointerdown="ink($event, true)"
        @pointermove="ink($event)"
        @lostpointercapture="pointer = null"
      >
        <svg viewBox="0 0 1000 1000" preserveAspectRatio="none">
          <polyline
            v-for="line in strokes"
            :points="line"
            vector-effect="non-scaling-stroke"
            stroke="#fe4e21"
            fill="none"
            stroke-width="3"
            stroke-linecap="round"
            stroke-linejoin="round"
          />
        </svg>
      </div>
      <div class="ink-menu inline" v-if="drawing">
        本机批注
        <button class="icon" aria-label="撤销" @click="strokes.pop()"><Undo2 /></button>
        <button class="icon" aria-label="清空本页批注" @click="lines[page] = []"><Trash2 /></button>
        <button class="icon" aria-label="完成批注" @click="drawing = false"><X /></button>
      </div>
      <div class="thumbs" v-if="grid">
        <button
          class="thumb"
          v-for="(body, i) in pages"
          :key="i"
          :class="{ chosen: page === i + 1 }"
          @click="step(i + 1)"
        >
          <img v-if="item.slides" loading="lazy" :src="root + base + '/files/' + item.slides[i]" alt="" />
          <span v-else>{{ body.slice(0, 55) }}</span>
          <b>{{ i + 1 }}</b>
        </button>
      </div>
    </div>
    <div class="deck-controls" v-if="item">
      <button @click="grid = !grid"><LayoutGrid />{{ grid ? "关闭缩略图" : "缩略图" }}</button>
      <div class="inline">
        <button class="outline" aria-label="上一页" :disabled="page <= 1 || busy" @click="step(page - 1)">
          <ChevronLeft />
        </button>
        <span class="counter">{{ page }} / {{ pages.length }}</span>
        <button
          class="btn"
          aria-label="下一页"
          :disabled="page >= pages.length || busy"
          @click="step(page + 1)"
        >
          <ChevronRight />
        </button>
      </div>
      <button v-if="!teacher && !follow" class="link" @click="emit('follow')"><Radio />跟随教师</button>
      <button
        v-else
        :class="{ accent: drawing }"
        title="仅本机可见，离开课堂页面后清空"
        @click="toggleDrawing"
      >
        <PencilLine />{{ drawing ? "结束批注" : "批注" }}
      </button>
    </div>
  </section>
</template>
