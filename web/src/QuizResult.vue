<script setup lang="ts">
import { inject, ref } from "vue"
import { dt } from "./api"
const { teacher } = inject<any>("course")
const props = defineProps<{ q: any; history?: boolean }>()
const rows = ref(false)
function show(v: string | null) {
  if (v == null) return "未作答"
  return props.q.choices.length
    ? [...v].map((i) => "ABCDEF"[Number(i)] + " · " + props.q.choices[Number(i)]).join("，")
    : v
}
</script>
<template>
  <div class="quiz-result">
    <p v-if="!teacher">我的回答 · {{ show(q.mine) }}</p>
    <template v-if="q.released || (teacher && history)">
      <h3>{{ q.kind === "简答" ? "参考答案" : "正确答案" }} · {{ show(q.correct) }}</h3>
      <p v-if="q.explain">{{ q.explain }}</p>
      <strong v-if="q.right != null && q.submitted"
        >班级正确率 {{ Math.round((q.right * 100) / q.submitted) }}% · {{ q.right }} /
        {{ q.submitted }} 人答对</strong
      >
      <strong
        v-if="!teacher && q.mine != null && q.kind !== '简答'"
        :class="{ warn: q.mine !== q.correct }"
        >{{ q.mine === q.correct ? " · 回答正确" : " · 建议复习" }}</strong
      >
      <small v-if="q.kind === '简答'">简答题供师生对照，不自动判分。</small>
    </template>
    <p v-else-if="q.ended">{{ teacher ? "公布后，学生可查看答案与解析。" : "已收答，老师尚未公布答案。" }}</p>
    <template v-if="teacher && q.submitted">
      <button class="link" @click="rows = !rows">{{ rows ? "收起明细" : "查看明细（含姓名）" }}</button>
      <div v-if="rows" class="quiz-log">
        <div v-for="a in q.rows" :key="a.uid">
          <b>{{ a.name }}</b>　{{ show(a.value) }} <small>{{ dt(a.at) }}</small>
        </div>
      </div>
    </template>
  </div>
</template>
