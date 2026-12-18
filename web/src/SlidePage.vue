<script setup lang="ts">
import { computed, inject, ref, watch } from "vue"
import Trend from "./Trend.vue"
import { timeSeries } from "./lesson"
import { root } from "./api"
const props = defineProps<{ item: any; page: number }>()
const { base } = inject<any>("course")
const body = computed(() => props.item?.body.split("\n---\n")[props.page - 1] || "")
const chart = computed(() => timeSeries(body.value))
const retry = ref(0),
  error = ref(false),
  loading = ref(true)
const url = computed(
  () => root + base.value + "/files/" + props.item.slides?.[props.page - 1] + "?v=" + retry.value,
)
watch(url, () => {
  error.value = false
  loading.value = true
})
</script>
<template>
  <div v-if="item?.slides?.length" class="slide-photo">
    <img
      v-if="!error"
      :key="url"
      :src="url"
      :alt="item.title + ' · 第 ' + page + ' 页'"
      @load="loading = false"
      @error="error = true"
    />
    <span v-if="loading && !error" role="status">第 {{ page }} 页加载中…</span>
    <button v-if="error" class="soft" @click="retry++">本页加载失败，点击重试</button>
  </div>
  <Trend v-else-if="chart" :chart="chart" />
  <pre v-else class="paper">{{ body }}</pre>
</template>
