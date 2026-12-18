<script setup lang="ts">
import { computed, inject, ref } from "vue"
import { Download, X, SquareTerminal, MessagesSquare } from "lucide-vue-next"
const { d, chat } = inject<any>("course")
const r = computed(() => d.value.reports[0])
const goal = computed<string>(() => r.value.goal || "chart")
const beginner = computed(() => r.value.plan.some((p: any) => !p.passed))
const open = ref(false),
  choice = ref(-1)
const rows = [
  ["学号", "班级", "成绩"],
  ["S01", "A", "80"],
  ["S02", "A", ""],
  ["S03", "A", "0"],
  ["S04", "B", "90"],
  ["S05", "B", "70"],
  ["S06", "B", "80"],
]
const csv =
  "data:text/csv;charset=utf-8," +
  encodeURIComponent("\ufeff" + rows.map((row) => row.join(",")).join("\r\n"))
const base = "import pandas as pd\ndf = pd.read_csv('scores.csv')\nvalid = df.dropna(subset=['成绩'])"
const group = base + "\nstats = valid.groupby('班级')['成绩'].agg(['mean','count'])"
const packs: Record<
  string,
  {
    name: string
    task: string
    code: string
    question: string
    options: string[]
    index: number
    tip: string
    extra: string
  }
> = {
  clean: {
    name: "缺考名单与有效成绩",
    task: "找出缺考学生，清除缺考记录，保留真实零分。",
    code: base + "\nprint(df.loc[df['成绩'].isna(), '学号'])\nprint(valid['成绩'].count())",
    question: "清洗后应留下几条成绩？",
    options: ["4 条", "5 条", "6 条"],
    index: 1,
    tip: "S02 缺考，S03 的 0 分是有效成绩。只应删除一行。",
    extra: "将清洗结果另存为 valid.csv，核对缺考名单与原表人数。",
  },
  group: {
    name: "班级实考均分表",
    task: "统计每班的实考人数和均分。先确认零分是否被保留。",
    code: group + "\nprint(stats)",
    question: "A 班和 B 班的实考均分分别是多少？",
    options: ["40 分，80 分", "80 分，80 分", "26.7 分，80 分"],
    index: 0,
    tip: "A 班有 2 人实考，(80 + 0) ÷ 2 = 40。B 班有 3 人实考，均分为 80。",
    extra: "继续算全体实考学生均分。先用各班人数加权，再与直接求均值的结果核对。",
  },
  chart: {
    name: "班级成绩对比图",
    task: "用柱状图比较两个班的均分，纵轴范围固定为 0 到 100。",
    code:
      group +
      "\nimport matplotlib.pyplot as plt\nax = stats['mean'].plot.bar(ylim=(0, 100), rot=0)\nax.set(xlabel='Class', ylabel='Mean score')\nplt.tight_layout()\nplt.show()",
    question: "要让读者看懂两个班的对比，哪种处理最合适？",
    options: ["纵轴从 39 分开始", "缺考全部补零", "纵轴从零开始，并标明实考人数"],
    index: 2,
    tip: "A 班实考 2 人，B 班实考 3 人。零基线保留柱高比例，标注样本数能帮助读者理解差异。",
    extra: "把每组人数写在柱顶，将图表导出为 class_scores.png，并写一句结论。",
  },
}
const pack = computed(() => packs[goal.value])
const script = computed(() => "data:text/plain;charset=utf-8," + encodeURIComponent(pack.value.code + "\n"))
function start() {
  choice.value = -1
  open.value = true
}
</script>
<template>
  <button class="link" @click="start"><SquareTerminal />目标实训 · {{ pack.name }}</button>
  <div class="veil" v-if="open" @click.self="open = false">
    <section class="dialog stack goal-lab" role="dialog" aria-label="目标实训">
      <div class="row">
        <h2>{{ pack.name }}</h2>
        <button class="icon" aria-label="关闭实训" @click="open = false"><X /></button>
      </div>
      <p>{{ pack.task }} {{ beginner ? "可展开示例，逐行对照模拟数据。" : "先独立完成，再用示例核对。" }}</p>
      <div class="lab-grid">
        <div class="stack">
          <table>
            <tbody>
              <tr v-for="(row, i) in rows" :key="i">
                <td v-for="(v, j) in row" :key="j">{{ v || "空值" }}</td>
              </tr>
            </tbody>
          </table>
          <div class="actions">
            <a class="soft" :href="csv" download="scores.csv"><Download />模拟数据 CSV</a>
            <a class="soft" :href="script" :download="goal + '.py'"><Download />Python 示例</a>
          </div>
        </div>
        <div class="stack">
          <details :open="beginner">
            <summary>查看参考代码</summary>
            <p>
              下载两个文件到同一目录，在该目录用已安装 pandas{{ goal === "chart" ? " 和 matplotlib" : "" }} 的
              Python 运行 {{ goal }}.py。
            </p>
            <pre>{{ pack.code }}</pre>
          </details>
          <h3>{{ pack.question }}</h3>
          <button
            class="choice"
            v-for="(a, i) in pack.options"
            :key="i"
            :class="{ chosen: choice === i }"
            @click="choice = i"
          >
            {{ a }}
          </button>
          <div class="callout" v-if="choice >= 0" role="status">
            <strong>{{ choice === pack.index ? "回答正确" : "再核对一下" }}</strong>
            <p>{{ pack.tip }}</p>
          </div>
          <p v-if="!beginner || choice === pack.index"><strong>进阶练习　</strong>{{ pack.extra }}</p>
        </div>
      </div>
      <small>这次自检只用于练习，不影响掌握度和正式成绩。</small>
      <button class="link" @click="chat(pack.name + ' · ' + pack.question)">
        <MessagesSquare />带着实训问题问老师
      </button>
    </section>
  </div>
</template>
