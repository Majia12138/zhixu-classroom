<script setup lang="ts">
import { inject, ref, shallowRef, onUnmounted, computed } from "vue"
import { FileUp, ChevronLeft, ChevronRight, X } from "lucide-vue-next"
import { NativeField } from "./Native"
import { api } from "./api"
import { renderDeck } from "./deck"
const { d, base, load, flash } = inject<any>("course")
const props = defineProps<{ node?: string; label?: string }>()
const emit = defineEmits(["ready", "editing"])
const pages = shallowRef<Blob[]>([]),
  images = ref<string[]>([]),
  index = ref(0)
const title = ref(""),
  section = ref(""),
  progress = ref(""),
  error = ref(""),
  publishing = ref(false)
const pending = computed(() => !!progress.value || pages.value.length > 0)
let active = true,
  published: string[] = [],
  uploadKey = ""
function clear() {
  images.value.forEach((url) => URL.revokeObjectURL(url))
  pages.value = []
  images.value = []
  published = []
  index.value = 0
  error.value = ""
  progress.value = ""
  emit("editing", false)
}
onUnmounted(() => {
  active = false
  images.value.forEach((url) => URL.revokeObjectURL(url))
})
async function choose(e: Event) {
  const field = e.target as HTMLInputElement
  const file = field.files?.[0]
  if (!file) return
  field.value = ""
  clear()
  emit("editing", true)
  title.value = file.name.replace(/\.pptx$/i, "").slice(0, 100)
  section.value = props.node || Object.keys(d.value.nodes)[0]
  uploadKey = Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-")
  progress.value = "正在检查课件…"
  try {
    const converted = await renderDeck(
      file,
      (s) => (progress.value = s),
      () => active,
    )
    if (!active) return
    pages.value = converted
    images.value = converted.map((p) => URL.createObjectURL(p))
  } catch (e: any) {
    error.value = /[\u4e00-\u9fff]/.test(e.message)
      ? e.message
      : "无法转换，请用 PowerPoint 或 WPS 另存为未加密的 PPTX 后重试"
    emit("editing", false)
  } finally {
    progress.value = ""
  }
}
async function publish() {
  if (!title.value.trim() || publishing.value) return
  publishing.value = true
  error.value = ""
  const path = base.value
  try {
    for (let i = published.length; i < pages.value.length; i++) {
      if (!active) return
      progress.value = "上传第 " + (i + 1) + " / " + pages.value.length + " 页"
      const form = new FormData()
      form.append("file", pages.value[i], "slide.jpg")
      const { file } = await api(path + "/upload", form)
      published.push(file)
    }
    if (!active) return
    progress.value = "正在保存课件…"
    const { id } = await api(
      path + "/resources",
      { node: section.value, slides: published, title: title.value.trim() },
      "POST",
      uploadKey,
    )
    if (!active) return
    await load()
    if (!active) return
    const name = title.value.trim()
    clear()
    emit("ready", id, name, section.value)
    flash("课件已保存到本班课程资料", "success")
  } catch (e: any) {
    error.value = e.message || "上传失败，点击重试可继续上传"
  } finally {
    progress.value = ""
    publishing.value = false
  }
}
</script>
<template>
  <div class="deck-import">
    <label class="picker" v-if="!pending">
      <FileUp /><span><strong>上传 PPTX 课件</strong><small>最多 30 MB、80 页 · 预览后发布</small></span>
      <NativeField type="file" accept=".pptx" @change="choose" />
    </label>
    <div v-if="pages.length" class="deck-preview">
      <div class="row">
        <strong>核对课件预览</strong
        ><button class="icon" aria-label="取消上传" :disabled="publishing" @click="clear"><X /></button>
      </div>
      <img :src="images[index]" :alt="'预览第 ' + (index + 1) + ' 页'" />
      <div class="row">
        <button class="soft" :disabled="index === 0" @click="index--"><ChevronLeft />上一页</button>
        <strong>{{ index + 1 }} / {{ pages.length }}</strong>
        <button class="soft" :disabled="index === pages.length - 1" @click="index++">
          下一页<ChevronRight />
        </button>
      </div>
      <label>课件名称<input v-model="title" maxlength="100" :disabled="publishing" /></label>
      <label
        >所属知识点<select v-model="section" :disabled="publishing">
          <option v-for="(node, k) in d.nodes" :key="k" :value="k">{{ node[0] }}</option>
        </select></label
      >
      <small>按预览中的静态页面同步，不播放动画和音视频。仅上传页面图片，班级成员课后可回看。</small>
      <button class="btn" :disabled="!title.trim() || publishing" @click="publish">
        {{ publishing ? progress : error ? "重试上传" : label || "上传并选用" }}
      </button>
    </div>
    <div v-else-if="progress" class="callout" role="status">{{ progress }}</div>
    <p v-if="error" role="alert" class="scan-error">{{ error }}</p>
  </div>
</template>
