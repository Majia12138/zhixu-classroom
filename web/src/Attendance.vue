<script setup lang="ts">
import { computed, inject, ref } from "vue"
import { ScanLine, Maximize2, CheckCircle2, X, ChevronRight } from "lucide-vue-next"
import { root, dt } from "./api"
const { d, base, teacher, act, time, cid, busy } = inject<any>("course")
const props = defineProps<{ lesson: any; history?: boolean }>()
const mode = ref(""),
  code = ref(""),
  filter = ref("全部")
defineExpose({
  project: () => {
    mode.value = "投屏"
  },
})
const total = computed(() => props.lesson.roster?.length ?? d.value.size)
const percent = computed(() => (total.value ? Math.round((props.lesson.signs / total.value) * 100) : 0))
const left = computed(() => Math.max(0, Math.ceil(props.lesson.sign_until - time.value)))
const qr = computed(
  () => root + base.value + "/lesson-qr?lesson=" + props.lesson.id + "&validUntil=" + props.lesson.sign_until,
)
async function checkin(start: boolean) {
  if (
    await act(
      start ? "reopenCheckin" : "stopCheckin",
      { lesson: props.lesson.id },
      start ? "新签到码已生成，5 分钟内有效" : "本轮签到已结束",
    )
  )
    mode.value = start ? "投屏" : ""
}
const link = computed(
  () => location.origin + "/web/?checkin=" + [cid.value, props.lesson.id, props.lesson.signCode].join("."),
)
const rows = computed(() =>
  (props.lesson.roster || []).filter(
    (r: any) => filter.value === "全部" || !!r.at === (filter.value === "已签到"),
  ),
)
</script>
<template>
  <button v-if="history" class="link" @click="mode = '名单'">查看签到名单</button>
  <section v-else class="attendance card">
    <div v-if="teacher" class="row">
      <div class="grow">
        <h2 class="inline"><ScanLine />{{ lesson.requiresCode ? "扫码签到" : "课堂签到" }}</h2>
        <div class="count">
          <b :key="lesson.signs">{{ lesson.signs }}</b> / {{ total }} 已签到
        </div>
        <div class="inline">
          <div class="meter grow"><div :style="{ width: percent + '%' }"></div></div>
          <small>{{ percent }}%</small>
        </div>
        <div class="row">
          <button class="link" @click="mode = '名单'">查看名单 <ChevronRight /></button
          ><small>{{ left ? dt(lesson.sign_until).slice(-5) + " 截止" : "签到已结束" }}</small>
        </div>
        <button v-if="lesson.requiresCode && !left" class="link" :disabled="busy" @click="checkin(true)">
          开启 5 分钟补签
        </button>
      </div>
      <button
        v-if="lesson.signCode && left"
        class="codebox"
        :data-checkin="link"
        aria-label="放大签到码"
        @click="mode = '投屏'"
      >
        <Maximize2 /><img :src="qr" alt="签到二维码" title="点击放大签到码" /><strong class="sign-code">{{
          lesson.signCode
        }}</strong>
      </button>
    </div>
    <template v-else>
      <h2 class="inline">
        <CheckCircle2 v-if="lesson.signed" /><ScanLine v-else />{{
          lesson.signed ? "已签到" : left ? "课堂签到" : "签到已结束"
        }}
      </h2>
      <p>{{ lesson.title }} · {{ d.teacher }}</p>
      <div class="row" v-if="!lesson.signed && left">
        <input
          v-if="lesson.requiresCode"
          v-model="code"
          maxlength="8"
          placeholder="输入 8 位签到码"
          aria-label="签到码"
        />
        <button
          class="btn"
          :disabled="busy || (lesson.requiresCode && code.trim().length !== 8)"
          @click="act('sign', { lesson: lesson.id, code: code.trim().toUpperCase() }, '签到成功')"
        >
          立即签到
        </button>
      </div>
      <small v-else>{{ lesson.signs }} 人已签到</small>
    </template>
  </section>
  <div v-if="mode" class="veil" @click.self="mode = ''">
    <div class="dialog stack">
      <div class="row">
        <h2>{{ lesson.title }} · {{ mode === "投屏" ? "扫码签到" : "签到名单" }}</h2>
        <button class="icon" aria-label="关闭签到窗口" @click="mode = ''"><X /></button>
      </div>
      <div v-if="mode === '投屏'" class="center">
        <template v-if="lesson.signCode && left"
          ><img :src="qr" class="large-code" alt="本节课签到码" />
          <h1>{{ lesson.signCode }}</h1>
          <p>扫码登录后确认签到，或在电脑课堂输入上方签到码</p>
          <strong
            >{{ lesson.signs }} / {{ total }} 已签到 · 剩余 {{ Math.floor(left / 60) }} 分
            {{ left % 60 }} 秒</strong
          >
        </template>
        <p v-else>本次签到已结束</p>
        <div v-if="lesson.requiresCode">
          <button class="soft" :disabled="busy" @click="checkin(!left)">
            {{ left ? "提前结束签到" : "开启 5 分钟补签" }}
          </button>
        </div>
      </div>
      <template v-else>
        <div class="tabs">
          <button
            v-for="k in ['全部', '已签到', '未签到']"
            :class="{ active: k === filter }"
            @click="filter = k"
          >
            {{ k }} {{ k === "全部" ? total : k === "已签到" ? lesson.signs : total - lesson.signs }}
          </button>
        </div>
        <div class="roll-list">
          <div class="row" v-for="r in rows" :key="r.uid">
            <span>{{ r.name }} · {{ r.number }}</span
            ><small :class="{ accent: r.at }">{{ r.at ? dt(r.at) : "未签到" }}</small>
          </div>
          <p v-if="!rows.length">暂无对应学生</p>
        </div>
      </template>
    </div>
  </div>
</template>
