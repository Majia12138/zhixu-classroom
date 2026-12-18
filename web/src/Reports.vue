<script setup lang="ts">
import { inject, ref, computed } from "vue"
import { root, pct, answer } from "./api"
import { ArrowRight, Download, MessagesSquare, ClipboardList } from "lucide-vue-next"
const { me, d, cid, teacher, chat, learn, assign, work } = inject<any>("course")
const desktop = inject<any>("desktop", null)
const uid = ref(0),
  search = ref(""),
  filter = ref(false)
const person = computed(() =>
  teacher.value ? d.value.reports.find((a: any) => a.uid === uid.value) : d.value.reports[0],
)
function review(r: any) {
  return desktop && r.plan.find((p: any) => !p.passed && r.sources?.[p.node]?.includes("随堂测验"))?.node
}
const watch = computed(() =>
  d.value.reports.filter((r: any) => r.watch.length || r.missed.length || review(r)),
)
const cohort = computed(() =>
  Object.keys(d.value.nodes)
    .map((k) => {
      const scores = d.value.reports.map((r: any) => r.marks[k]).filter((v: any) => v != null)
      const weak = scores.filter((v: number) => v < 60).length
      return {
        node: k,
        weak,
        count: scores.length,
        mean: scores.length
          ? Math.round(scores.reduce((s: number, n: number) => s + n, 0) / scores.length)
          : null,
      }
    })
    .sort((a, b) => b.weak - a.weak),
)
const errors = computed(() =>
  d.value.tasks.flatMap((t: any) => {
    const a = t.rows.find((r: any) => r.uid === person.value.uid)
    return a?.grade
      ? t.questions.flatMap((q: any, i: number) =>
          a.scores[i] < q.points ? [{ q, task: t, row: a, i }] : [],
        )
      : []
  }),
)
</script>
<template>
  <div class="page-title">
    <div>
      <h1>{{ teacher ? "班级学情" : "学习报告" }}</h1>
      <p>根据已发布成绩更新，未交和待批改的任务不计零分。</p>
    </div>
    <a v-if="teacher" class="soft" :href="root + '/export/' + cid"><Download />导出成绩</a>
  </div>
  <div class="stack">
    <section class="card stack" v-if="teacher">
      <div class="row">
        <h2>学生进展</h2>
        <button class="soft" @click="filter = !filter">
          {{ filter ? "查看所有学生" : "重点跟进 · " + watch.length }}
        </button>
      </div>
      <small
        >同一知识点连续两次低于 60%，或有逾期未交任务，列入跟进名单。{{
          desktop ? "随堂测验公布后，目标路径内掌握度低于 60% 的相关章节也会提示跟进。" : ""
        }}</small
      ><input v-model="search" placeholder="查找学生" />
      <div
        class="student-row"
        v-for="r in (filter ? watch : d.reports).filter((s: any) => s.name.includes(search))"
      >
        <button class="link" @click="uid = r.uid">{{ r.name }}</button><span
          >阶段 {{ r.score ?? "—" }} 分</span
        ><span>已交 {{ r.complete }} / {{ r.total }}</span
        ><small class="grow"
          >{{ r.watch.map((k: string) => d.nodes[k][0]).join("、") }}
          {{ r.missed.length ? "逾期 " + r.missed.length + " 项" : "" }}
          {{ review(r) ? "随堂巩固 · " + d.nodes[review(r)][0] : "" }}</small
        ><button class="link" @click="chat('学习反馈', r.uid)">私聊</button
        ><button
          class="soft"
          @click="
            assign(r.uid, r.watch[0] || review(r) || r.plan.find((p: any) => !p.passed)?.node || 'group')
          "
        >
          布置补练
        </button>
      </div>
    </section>
    <section v-if="teacher && !person" class="card">
      <h2>全班知识点掌握情况</h2>
      <p>只统计已有评估记录的学生。按未达标人数排序，可直接给全班布置练习。</p>
      <div class="results muted">
        <span>知识点</span><span>低于 60%</span><span>平均掌握度</span><span class="last">已评估</span>
      </div>
      <button class="results wide" v-for="k in cohort" :key="k.node" @click="assign(undefined, k.node)">
        <strong>{{ d.nodes[k.node][0] }}</strong><span>{{ k.weak }} 人</span>
        <div>
          {{ pct(k.mean) }}
          <div class="bar"><span :style="{ width: (k.mean || 0) + '%' }"></span></div>
        </div>
        <small class="last">{{ k.count }} 人 · 出题</small>
      </button>
    </section>
    <section v-if="teacher && !person" class="card">
      <h2>班级正确率</h2>
      <p>有效答卷中答对的客观题次占比。点开任务可查看逐题统计。</p>
      <div class="results muted">
        <span>任务</span><span>已交 / 应交</span><span>正确率</span><span class="last">批改</span>
      </div>
      <button class="results wide" v-for="t in d.tasks" @click="work(t)">
        <strong>{{ t.title }}</strong><span>{{ t.submitted }} / {{ t.count }}</span>
        <div>
          {{ pct(t.accuracy) }}
          <div class="bar"><span :style="{ width: (t.accuracy || 0) + '%' }"></span></div>
        </div>
        <small class="last">{{ t.pending }} 份待批</small>
      </button>
    </section>
    <template v-if="person">
      <section class="card stack">
        <div class="row">
          <h2>{{ person.name }} · 当前学情</h2>
          <button v-if="teacher" class="link" @click="uid = 0">收起</button>
        </div>
        <div class="stats">
          <div>
            <small>阶段成绩</small>
            <h2>{{ person.score ?? "—" }}</h2>
          </div>
          <div>
            <small>任务完成率</small>
            <h2>{{ pct(person.rate) }}</h2>
          </div>
          <div>
            <small>错题与失分</small>
            <h2>{{ errors.length }}</h2>
          </div>
        </div>
        <p>
          目标 · {{ d.goals[person.goal] || "课程大纲" }}　下一步 ·
          {{ d.nodes[person.plan.find((p: any) => !p.passed)?.node]?.[0] || "综合应用" }}
        </p>
        <p v-if="person.missed.length" class="warn">逾期未交 · {{ person.missed.join("、") }}</p>
        <h3>知识点掌握度</h3>
        <small v-if="desktop">掌握度包含已公布的随堂客观题。变化值只比较正式任务与上次任务或入课诊断。</small>
        <div v-for="(v, k) in person.marks" class="metric">
          <span
            >{{ d.nodes[k][0]
            }}<small v-if="desktop" class="mark-source">{{ person.sources?.[k] }}</small></span
          >
          <div class="meter"><div :style="{ width: v + '%' }"></div></div>
          <b>{{ v }}%</b
          ><small>{{
            person.change[k] != null
              ? (person.change[k] >= 0 ? "+" : "") + person.change[k] + " 个百分点"
              : "首次评估"
          }}</small>
        </div>
        <p v-if="!Object.keys(person.marks).length">还没有测评记录。</p>
        <div class="actions">
          <span class="pill" v-for="(v, k) in person.dimensions">{{ k }} · {{ v }} 分</span>
        </div>
      </section>
      <section class="card stack">
        <h2>错题与改进建议</h2>
        <p v-if="!errors.length">暂无已批改的错题。</p>
        <div class="question" v-for="{ q, task, row, i } in errors">
          <h3>{{ q.text }}</h3>
          <p>原回答　{{ answer(q, row.answers[i]) }}</p>
          <p v-if="q.choices.length">正确答案　{{ q.choices[q.correct] }}</p>
          <p>{{ q.explain }}</p>
          <div class="callout">教师点评 · {{ row.note }}</div>
          <div class="actions">
            <button class="link" @click="teacher ? assign(person.uid, q.node) : learn(q.node)">
              {{ teacher ? "布置补练" : "复习知识点" }}<ArrowRight /></button
            ><button
              class="link"
              @click="chat((task.title + ' · ' + q.text).slice(0, 180), teacher ? person.uid : undefined)"
            >
              <MessagesSquare />{{ teacher ? "联系学生" : "追问老师" }}
            </button>
          </div>
        </div>
      </section>
    </template>
    <section class="card stack">
      <h2>每周学习快照</h2>
      <p>每周一汇总截至上周日的学习情况。新加入的学生在下次汇总时收到首份周报。</p>
      <details v-for="r in d.weekly">
        <summary>{{ r.week }} · {{ teacher ? "班级均分" : "阶段成绩" }} {{ r.score ?? "—" }}</summary>
        <p v-for="line in r.lines">{{ line }}</p>
      </details>
    </section>
  </div>
</template>
