import course from "./course.json" with { type: "json" }
export const { BANK, NODES, GRAPH, GOALS, VERSION } = course
export const now = () => Math.floor(Date.now() / 1000)
export const token = (len = 16) =>
  Array.from(crypto.getRandomValues(new Uint8Array(len)), (x) => x.toString(16).padStart(2, "0")).join("")
export function check(ok, msg = "请核对输入", status = 422) {
  if (!ok) throw Object.assign(new Error(msg), { status })
}
export function allow(ok, msg = "没有权限执行该操作", status = 403) {
  check(ok, msg, status)
}
export function field(p, key, n = 120, optional = false) {
  let s = p?.[key] ?? ""
  check(typeof s === "string" && s.length <= n && (optional || s.trim()), "请填写有效内容，最多 " + n + " 字")
  return s.trim()
}
export function int(n, min = 1, max = 2147483647) {
  check(Number.isInteger(n) && n >= min && n <= max, "数值或范围无效")
  return n
}
export const lookup = (list, id) => {
  let item = list.find((x) => x.id === int(id))
  check(item, "记录不存在", 404)
  return item
}
export const studentIds = (g) =>
  Object.values(g.members)
    .filter((m) => m.joined)
    .map((m) => m.uid)
export const member = (uid, joined = false) => ({
  uid,
  joined,
  goal: null,
  diagnosis: null,
  rev: 0,
  positions: {},
})
export function group(id, name, term, teacher) {
  const resources = Object.entries(NODES)
    .map(([node, [title, _, aim, body, sample, tip]], i) => ({
      id: i + 1,
      node,
      title: title + " · 课程讲义",
      body: aim + "\n\n" + body + "\n---\n示例代码\n\n" + sample + "\n---\n要点回顾\n\n" + tip,
      file: null,
    }))
    .reverse()
  return {
    id,
    name,
    term,
    teacher,
    invite: token(5).toUpperCase(),
    members: {},
    graph: GRAPH,
    resources,
    tasks: [],
    threads: [],
    lessons: [],
    notices: [],
    weeks: {},
    seq: 100,
    keys: [],
  }
}
export const account = (id, number, name, role) => ({
  id,
  number,
  name,
  role,
  active: true,
  phone: null,
  gen: 0,
})
export function init(digests) {
  const users = [account(1, "T1001", "陈老师", "teacher"), account(2, "admin", "教务管理员", "admin")]
  const g = group(1, "数据科学 01 班", "2026 秋季", 1)
  for (const [i, name] of ["林知夏", "周明远", "许宁", "陆晨", "沈安", "方思雨"].entries()) {
    const u = account(3 + i, String(2026001 + i), name, "student")
    users.push(u)
    const m = (g.members[u.id] = member(u.id, true))
    if (i !== 1) {
      m.goal = "group"
      m.diagnosis = { syntax: 100, list: 100, read: 100, clean: 0, group: 0, chart: 0 }
    }
  }
  for (const u of users) {
    check(/^[0-9a-f]{64}$/.test(digests?.[u.number]), "云端账号尚未配置", 503)
    u.code = { purpose: "activate", digest: digests[u.number], expires: now() + 30 * 86400 }
  }
  for (const [j, title] of ["表格读取与预处理", "缺失值处理随堂测验", "班级成绩统计实践"].entries()) {
    const questions = [
      [BANK[2], BANK[3]],
      [BANK[3], BANK[6]],
      [
        BANK[7],
        {
          node: "group",
          text: "写出分组统计各班实考均分的 Python 代码，并解释如何处理缺考。",
          choices: [],
          correct: null,
          explain: "按班级分组，对有效成绩列求平均。",
          points: 20,
        },
      ],
    ][j]
    const opens = now() - (8 - j * 4) * 86400 - 3600
    let t = {
      id: ++g.seq,
      title,
      questions,
      opens,
      kind: j === 1 ? "测验" : "作业",
      retry: j === 2,
      instructions: "请独立作答，并检查提交内容。",
      deadline: opens + 259200,
      rows: [],
    }
    for (const [i, uid] of studentIds(g).entries()) {
      const row = blank(uid)
      t.rows.push(row)
      if (i === 1 || (j === 2 && i !== 2) || (i === 5 && j === 1)) continue
      const answers =
        j === 0
          ? [2, [0, 3].includes(i) ? 0 : 1]
          : j === 1
            ? [[0, 3, 4].includes(i) ? 0 : 1, i === 3 ? 2 : 1]
            : [2, "df.groupby('班级')['成绩'].mean() 会忽略空值。"]
      Object.assign(row, { answers, submitted: opens + 600, version: 1, submission: ++g.seq })
      if (j === 2) continue
      const scores = questions.map((q, k) => (answers[k] === q.correct ? q.points : 0))
      Object.assign(row, {
        scores,
        grade: ++g.seq,
        graded: opens + 1200,
        points: sum(scores),
        note: scores.includes(0) ? "区分缺考和零分，再试一次均值计算。" : "思路清晰，可以继续分组统计。",
      })
    }
    g.tasks.unshift(t)
  }
  return { users, groups: [g], audit: [] }
}
export function blank(uid) {
  return {
    uid,
    answers: [],
    draft: null,
    file: null,
    version: 0,
    submission: null,
    submitted: null,
    graded: null,
    grade: null,
    scores: [],
    points: null,
    note: "",
  }
}
export const sum = (arr) => arr.reduce((a, b) => a + b, 0)
export const hide = (q) => ({ node: q.node, text: q.text, points: q.points, choices: q.choices })
export const inform = (g, uid, kind, target, label, time = now()) =>
  g.notices.unshift({ uid, kind, target, label, time, id: ++g.seq, unread: true })
export function plan(graph, goal, marks) {
  const rem = Object.keys(NODES),
    sorted = []
  check(
    graph &&
      Object.keys(graph).length === rem.length &&
      rem.every(
        (k) =>
          Array.isArray(graph[k]) && graph[k].length <= rem.length && graph[k].every((p) => rem.includes(p)),
      ),
    "无效的知识图谱",
  )
  while (rem.length) {
    const layer = rem
      .filter((n) => graph[n].every((pre) => sorted.includes(pre)))
      .sort((a, b) => (marks[a] ?? 60) - (marks[b] ?? 60))
    check(layer.length, "图谱存在循环依赖")
    for (const k of layer) {
      sorted.push(k)
      rem.splice(rem.indexOf(k), 1)
    }
  }
  const needed = new Set(goal ? [goal] : sorted)
  for (const k of [...sorted].reverse()) if (needed.has(k)) graph[k].forEach((t) => needed.add(t))
  return sorted
    .filter((k) => needed.has(k))
    .map((node) => ({
      node,
      mark: marks[node] ?? null,
      passed: marks[node] >= 60,
      reason:
        marks[node] == null
          ? "尚未评估，先了解基础"
          : "最近得分 " +
            marks[node] +
            "%" +
            (marks[node] >= 60 ? "，已达到 60% 标准" : "，建议巩固后再进阶"),
    }))
}
