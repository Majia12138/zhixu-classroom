<script setup lang="ts">
import { computed, ref } from "vue"
import { ChartSpline } from "lucide-vue-next"
import { timeSeries } from "./lesson"
const props = defineProps<{ chart: NonNullable<ReturnType<typeof timeSeries>> }>()
const at = ref(-1)
const focus = computed(() => props.chart.points[at.value] || props.chart.points[props.chart.peak])
const path = computed(() =>
  props.chart.points.reduce((path, p, i, items) => {
    if (!i) return "M" + p.x + " " + p.y
    const prev = items[i - 1],
      x = (prev.x + p.x) / 2
    return path + " C" + x + " " + prev.y + " " + x + " " + p.y + " " + p.x + " " + p.y
  }, ""),
)
</script>
<template>
  <figure class="trend">
    <figcaption><ChartSpline />数据可视化</figcaption>
    <h2>{{ chart.title }}</h2>
    <p>{{ chart.subtitle }}</p>
    <svg viewBox="0 0 900 288" :aria-label="chart.title" @mouseleave="at = -1">
      <defs>
        <linearGradient id="trendFill" x1="0" y1="0" x2="0" y2="1">
          <stop stop-color="#348dff" stop-opacity=".44" />
          <stop offset="1" stop-color="#4f9dff" stop-opacity=".03" />
        </linearGradient>
      </defs>
      <g v-for="i in [0, 1, 2, 3, 4]" :transform="'translate(0 ' + (238 - i * 43.5) + ')'">
        <path d="M75 0 H852" stroke="#a9c5e8" stroke-dasharray="6 5" />
        <text x="60" y="6" text-anchor="end">{{ i * chart.tick }}</text>
      </g>
      <path :d="path + ' L828 238 H88 Z'" fill="url(#trendFill)" />
      <path :d="path" stroke="#075bef" fill="none" stroke-width="5" />
      <line :x1="focus.x" :y1="focus.y" :x2="focus.x" y2="238" stroke="#357df6" stroke-dasharray="5 6" />
      <g
        v-for="(pt, i) in chart.points"
        :key="pt.label"
        :transform="'translate(' + pt.x + ' 0)'"
        tabindex="0"
        :aria-label="pt.label + ' ' + pt.value"
        @focus="at = i"
        @blur="at = -1"
        @mouseenter="at = i"
        @click="at = i"
      >
        <rect x="-32" y="0" width="64" height="270" fill="transparent" />
        <circle
          :cx="0"
          :cy="pt.y"
          :r="pt === focus ? 11 : 7"
          :fill="pt === focus ? '#ff8b16' : 'white'"
          :stroke="pt === focus ? 'white' : '#1458e9'"
          stroke-width="3"
        />
        <text x="0" y="267" text-anchor="middle">{{ pt.label }}</text>
      </g>
      <g :transform="'translate(' + focus.x + ' ' + focus.y + ')'" pointer-events="none">
        <rect x="-49" y="-56" width="98" height="35" rx="9" fill="#115bf1" />
        <text x="0" y="-32" text-anchor="middle" fill="#fff" font-weight="700">
          {{ focus.value }}{{ chart.subtitle.includes("人数") ? " 人" : "" }}
        </text>
      </g>
    </svg>
    <div class="skyline"></div>
  </figure>
</template>
