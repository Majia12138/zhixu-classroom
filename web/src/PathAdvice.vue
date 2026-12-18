<script setup lang="ts">
import { computed, inject } from "vue"
import GoalLab from "./GoalLab.vue"
import { Compass, Flag, FileText, ChevronRight, BookOpenCheck, CircleHelp } from "lucide-vue-next"
const { d, learn, work, time, chat } = inject<any>("course")
const props = defineProps<{ node?: string }>()
defineEmits(["diagnose", "goal", "open", "practice", "choose"])
const r = computed(() => d.value.reports[0])
const next = computed(() => r.value.plan.find((p: any) => !p.passed)?.node)
const key = computed<string>(() => props.node || next.value || r.value.goal || "chart")
const mark = computed(() => r.value.marks[key.value])
const data = computed(() => d.value.nodes[key.value])
const stage = computed(() =>
  mark.value == null ? "摸底" : mark.value < 60 ? "补基础" : mark.value < 85 ? "巩固" : "挑战",
)
const prereq = computed(() => d.value.graph[key.value].find((k: string) => !(r.value.marks[k] >= 60)))
const target = computed(() => d.value.goals[r.value.goal] || "完成全部课程")
const resource = computed(
  () =>
    d.value.resources
      .filter((a: any) => a.node === key.value && !a.done)
      .sort(
        (a: any, b: any) => Number(!!b.rev) - Number(!!a.rev) || Number(!!b.slides) - Number(!!a.slides),
      )[0],
)
const task = computed(
  () =>
    d.value.tasks
      .filter(
        (t: any) =>
          !t.rows[0].submission &&
          t.deadline > time.value &&
          t.questions.some((q: any) => q.node === key.value),
      )
      .sort((a: any, b: any) => a.deadline - b.deadline)[0],
)
const mistaken = computed(() => {
  const q = [d.value.live, ...d.value.history]
    .flatMap((l) => l?.board?.quizzes || [])
    .find((q) => q.node === key.value && q.released && q.kind !== "简答" && q.mine != null)
  return r.value.sources?.[key.value]?.includes("随堂测验") && q && q.mine !== q.correct ? q : null
})
const labels: Record<string, string> = {
  syntax: "语法",
  list: "容器",
  read: "读取",
  clean: "清洗",
  group: "分组",
  chart: "图表",
}
const projects: Record<string, string[]> = {
  syntax: ["把分数依次改成 59、60、61，核对及格线。", "再增加缺考分支，区分 0 分、缺考与不及格。"],
  list: [
    "用两个字典分别记录两名同学的姓名和成绩，再读出第二个人的成绩。",
    "从三条记录中找出有成绩的同学，保留真实零分。",
  ],
  read: [
    "打开成绩表，打印前五行并核对列名、数据类型。",
    "检查重复学号和成绩列里的非数字内容，列出需要复核的行。",
  ],
  clean: [
    "将样例中的 None 改成 0，比较两次计算的均值。",
    "对 [80, 0, None, 100] 分别计算实考人数与均分，解释为什么均分是 60。",
  ],
  group: [
    "按班级统计实考人数，再对照分组均值。",
    "一班 2 人均分 90，二班 8 人均分 70。用分组结果算出全年级均分 74。",
  ],
  chart: [
    "给柱状图补上分数单位，检查纵轴起点。",
    "给每个班的柱形标出实考人数，并解释人数差异对解读均分的影响。",
  ],
}
</script>
<template>
  <section class="card route-sheet">
    <div class="row">
      <h2 class="inline"><Compass />{{ node ? "学习建议" : "个性化学习路径" }}</h2>
      <button class="link" @click="$emit('goal')"><Flag />{{ target }}<ChevronRight /></button>
    </div>
    <div v-if="!node" class="route-track">
      <button
        v-for="k in Object.keys(d.nodes)"
        :key="k"
        :class="{ active: key === k, ok: r.marks[k] >= 60, out: !r.plan.some((p: any) => p.node === k) }"
        @click="learn(String(k))"
        :title="d.nodes[k][0] + ' · ' + (r.sources?.[k] || '暂未评估')"
      >
        <strong>{{ r.marks[k] == null ? "—" : r.marks[k] + "%" }}</strong>
        <span>{{ labels[k] }}</span>
      </button>
    </div>
    <div class="route-tip">
      <h3>
        <span>{{ stage }}</span>{{ data[0] }}
        <small>{{ mark == null ? "待评估" : mark + "% · " + (r.sources?.[key] || "") }}</small>
      </h3>
      <p v-if="prereq">
        这一步要先掌握{{ d.nodes[prereq][0] }}。<button
          class="link"
          @click="node ? $emit('choose', prereq) : learn(prereq)"
        >
          复习先修内容
        </button>
      </p>
      <p v-if="mark == null">{{ data[2] }}。先用 6 道题测出各章起点，未测的知识点会保留在路径中。</p>
      <p v-else-if="mark < 60">{{ data[5] }}</p>
      <p v-else>{{ projects[key][mark >= 85 ? 1 : 0] }}</p>
      <div v-if="mistaken" class="wrong-note">
        <strong>上次随堂错题</strong>　{{ mistaken.text }}
        <p>{{ mistaken.explain || data[5] }}</p>
        <button class="link" @click="chat(mistaken.text.slice(0, 160))">
          <CircleHelp />就这道题请教老师
        </button>
      </div>
      <button class="line" v-if="resource" @click="$emit('open', resource)">
        <FileText /><span
          >{{
            resource.rev ? "续读 · 第 " + resource.page + " 页" : resource.slides ? "回看课件" : "配套资料"
          }}
          · {{ resource.title }}</span
        ><ChevronRight />
      </button>
      <button v-if="task" class="line" @click="work(task)">
        <BookOpenCheck />对应练习 · {{ task.title }}<ChevronRight />
      </button>
      <div class="actions">
        <button v-if="r.diagnosis == null" class="btn" @click="$emit('diagnose')">测一测我的基础</button>
        <button v-if="!node" class="soft" @click="learn(key)">
          {{ mark >= 60 ? "查看实战示例" : "跟着例子学" }}<ChevronRight />
        </button>
        <button v-else class="soft" @click="$emit('practice')">练一道{{ data[0] }}题</button>
        <GoalLab :key="r.goal || 'syllabus'" />
        <button v-if="node && next && next !== key" class="link" @click="$emit('choose', next)">
          回到当前推荐
        </button>
      </div>
    </div>
    <details>
      <summary>为什么这样安排？</summary>
      <p>
        目标由你选择。系统按老师设置的先修顺序保留目标所需章节，优先推荐未测或低于 60%
        的知识点。掌握后跳过，全部达标后转入目标实战。
      </p>
      <p>
        每个知识点用最近一次已批改任务的得分率作为基础，暂无批改时用诊断结果。再与此后最近 3
        次已公布且已作答的客观随堂题等权平均。未答不计，简答题只供对照。掌握度不计入正式成绩。
      </p>
      <button class="link" @click="$emit('diagnose')">重新评估基础</button>
    </details>
  </section>
</template>
