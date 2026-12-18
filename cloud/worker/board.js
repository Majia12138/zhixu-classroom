import { allow, check, field, int, now, NODES } from "./core.js"

const hasEnded = (q, time) => !!q.stopped || (!!q.until && q.until <= time)
const kinds = ["单选", "多选", "判断", "填空", "简答"]
function answer(q, p, key) {
  const v = field(p, key, q.choices.length ? 6 : 800)
  if (q.choices.length) {
    const digits = Array.from(v)
    check(
      digits.every((c) => /^[0-5]$/.test(c) && Number(c) < q.choices.length) &&
        new Set(digits).size === v.length &&
        (q.kind === "多选" || v.length === 1),
      "选项无效",
    )
    return digits.sort().join("")
  }
  return v
}
export function updateBoard(l, uid, teacher, p) {
  const b = (l.board ??= { quizzes: [], posts: [], groups: [] }),
    t = now(),
    event = p.event
  const q = b.quizzes[0]
  if (!teacher) allow(l.attendees.includes(uid), "请先签到")
  if (event === "post") {
    allow(!teacher)
    check(b.posts.filter((a) => a.uid === uid).length < 10, "本节课最多投稿 10 次")
    b.posts.unshift({ id: b.posts.length + 1, uid, text: field(p, "text", 1000), at: t, page: l.page })
    return
  }
  if (event === "answer") {
    allow(!teacher)
    allow(q && q.id === p.quiz && !hasEnded(q, t), "本题已收答或已切换", 409)
    allow(!q.answers[uid], "已提交，请勿重复作答", 409)
    q.answers[uid] = { value: answer(q, p, "value"), at: t }
    return
  }
  allow(teacher)
  if (event === "sendQuiz") {
    allow(!q || hasEnded(q, t), "请先结束当前答题", 409)
    check(kinds.includes(p.kind) && Object.hasOwn(NODES, p.node), "请检查题型与知识点")
    const seconds = int(p.seconds, 0, 3600)
    check(seconds === 0 || seconds >= 10, "限时至少 10 秒")
    const data = {
      id: b.quizzes.length + 1,
      kind: p.kind,
      node: p.node,
      text: field(p, "text", 1000),
      explain: field(p, "explain", 1000, true),
      page: l.page,
      sent: t,
      until: seconds ? t + seconds : 0,
      answers: {},
      choices: [],
    }
    if (data.kind === "判断") data.choices = ["正确", "错误"]
    else if (["单选", "多选"].includes(data.kind)) {
      check(
        Array.isArray(p.choices) && p.choices.length >= 2 && p.choices.length <= 6,
        "请填写 2 至 6 个选项",
      )
      data.choices = p.choices.map((v) => field({ v }, "v", 180))
      check(new Set(data.choices).size === data.choices.length, "选项不可重复")
    }
    data.correct = answer(data, p, "correct")
    b.quizzes.unshift(data)
  } else if (["stopQuiz", "extendQuiz", "revealQuiz"].includes(event)) {
    allow(q && q.id === p.quiz, "题目已切换", 409)
    if (event === "stopQuiz") {
      allow(!hasEnded(q, t), "已收答", 409)
      q.stopped = t
    } else if (event === "extendQuiz") {
      allow(!q.stopped && !q.released && q.until, "本题无法延时", 409)
      q.until = Math.max(t, q.until) + 30
    } else {
      allow(hasEnded(q, t) && !q.released, "请先收答，且不要重复公布", 409)
      q.released = t
    }
  } else if (event === "sharePost") {
    check(p.post === 0 || b.posts.some((a) => a.id === p.post), "投稿不存在")
    b.share = p.post
    b.anonymous = p.anonymous !== false
  } else if (event === "group") {
    const students = [...l.attendees],
      count = int(p.count, 2, Math.min(20, students.length))
    for (let i = students.length - 1; i > 0; i--) {
      const j = crypto.getRandomValues(new Uint32Array(1))[0] % (i + 1)
      ;[students[i], students[j]] = [students[j], students[i]]
    }
    b.groups = Array.from({ length: count }, (_, i) => students.filter((_, k) => k % count === i))
  } else check(false, "未知课堂操作")
}
export function boardView(b, uid, teacher, closed, names) {
  const quizzes = (b.quizzes || []).map(({ answers, correct, explain, ...q }) => {
    const result = {
      ...q,
      ended: !!closed || hasEnded(q, now()),
      submitted: Object.keys(answers).length,
      mine: answers[uid]?.value ?? null,
    }
    if (teacher || q.released) {
      const rows = Object.values(answers)
      result.correct = correct
      result.explain = explain
      result.counts = q.choices.map((_, i) => rows.filter((r) => r.value.includes(i)).length)
      result.right = q.kind === "简答" ? null : rows.filter((r) => r.value === correct).length
    }
    if (teacher)
      result.rows = Object.entries(answers).map(([id, a]) => ({ name: names[id], uid: Number(id), ...a }))
    return result
  })
  return {
    quizzes,
    groups: (b.groups || []).map((group) => group.map((i) => names[i])),
    myGroup: (b.groups || []).findIndex((group) => group.includes(uid)) + 1,
    posts: (b.posts || [])
      .filter((a) => teacher || a.uid === uid || a.id === b.share)
      .map(({ uid: owner, ...a }) => ({
        ...a,
        mine: uid === owner,
        name: teacher || !b.anonymous || owner === uid ? names[owner] : "匿名同学",
      })),
    share: closed ? 0 : b.share || 0,
    anonymous: b.anonymous !== false,
  }
}

// Only released, automatically graded answers affect recommendations. Preserve official grade totals.
export function includeQuizzes(g, uid, cutoff, marks, evidence) {
  const scores = {}
  for (const l of g.lessons) {
    for (const q of l.board?.quizzes || []) {
      const a = q.answers[uid]
      if (
        !q.released ||
        q.released >= cutoff ||
        !a ||
        q.kind === "简答" ||
        a.at < (evidence[q.node]?.[0]?.[0] || 0)
      )
        continue
      const values = (scores[q.node] ??= [])
      if (values.length < 3) values.push(a.value === q.correct ? 100 : 0)
    }
  }
  const sources = {}
  for (const k of Object.keys(NODES)) {
    const values = scores[k] || [],
      n = values.length
    const source = evidence[k] ? "已批改任务" : marks[k] != null ? "入课诊断" : ""
    if (marks[k] != null) values.push(marks[k])
    if (n) marks[k] = Math.round((values.reduce((a, b) => a + b, 0) / values.length) * 10) / 10
    sources[k] = [source, n ? n + " 次随堂测验" : ""].filter(Boolean).join(" + ")
  }
  return sources
}
