import { boardView, includeQuizzes } from "./board.js"
import { NODES, GOALS, BANK, plan, now, studentIds, inform, sum, hide } from "./core.js"
const pct = (x, y) => (y ? Math.round((x * 1000) / y) / 10 : null)
const namesOf = (s) => Object.fromEntries(s.users.map((u) => [u.id, u.name]))
export function assess(g, names, id, cutoff = now() + 1) {
  const teacher = id === g.teacher,
    students = teacher ? studentIds(g) : [id],
    tasks = []
  for (const t of g.tasks) {
    const rows = t.rows
      .filter((a) => students.includes(a.uid))
      .map(({ draft, ...r }) => ({ ...r, name: names[r.uid], ...(!teacher ? { draft } : {}) }))
    if (!teacher && (!rows.length || t.opens >= cutoff)) continue
    const submitted = rows.filter((r) => r.submission).length
    const correct = t.questions.map((q, i) =>
      q.choices.length ? rows.filter((r) => r.submission && r.answers[i] === q.correct).length : null,
    )
    const task = { ...t, rows, maximum: sum(t.questions.map((q) => q.points)) }
    if (teacher)
      Object.assign(task, {
        count: rows.length,
        submitted,
        pending: rows.filter((r) => r.submission && !r.grade).length,
        rates: correct.map((n) => (n == null ? null : pct(n, submitted))),
        accuracy: pct(sum(correct), submitted * correct.filter((n) => n != null).length),
      })
    else if (!rows[0].grade) task.questions = t.questions.map(hide)
    tasks.push(task)
  }
  const reports = students.map((uid) => {
    const { goal, diagnosis, rev } = g.members[uid],
      marks = { ...diagnosis },
      evidence = {},
      dims = {},
      missed = [],
      watch = [],
      change = {}
    let earned = 0,
      points = 0,
      complete = 0,
      total = 0
    function tally(map, k, n, m) {
      const pair = (map[k] ??= [0, 0])
      pair[0] += n
      pair[1] += m
    }
    for (const t of tasks) {
      const r = t.rows.find((a) => a.uid === uid)
      if (!r || t.opens >= cutoff) continue
      total++
      if (r.submission && r.submitted < cutoff) complete++
      else if (t.deadline < cutoff) missed.push(t.title)
      if (!r.grade || r.graded >= cutoff) continue
      earned += r.points
      points += t.maximum
      let per = {}
      t.questions.forEach((q, i) => {
        tally(per, q.node, r.scores[i], q.points)
        tally(dims, NODES[q.node][1], r.scores[i], q.points)
      })
      for (const [k, pair] of Object.entries(per))
        (evidence[k] ??= []).push([r.submitted, t.id, pct(...pair)])
    }
    for (const [k, events] of Object.entries(evidence)) {
      events.sort((a, b) => b[0] - a[0] || b[1] - a[1])
      const last = events[0][2],
        prev = events[1]?.[2] ?? marks[k]
      if (events.length > 1 && Math.max(last, prev) < 60) watch.push(k)
      if (prev != null) change[k] = Math.round(10 * (last - prev)) / 10
      marks[k] = last
    }
    const sources = includeQuizzes(g, uid, cutoff, marks, evidence)
    return {
      uid,
      sources,
      name: names[uid],
      goal,
      diagnosis,
      rev,
      marks,
      watch,
      change,
      missed,
      complete,
      total,
      rate: pct(complete, total),
      score: pct(earned, points),
      dimensions: Object.fromEntries(Object.entries(dims).map(([k, p]) => [k, pct(...p)])),
      plan: plan(g.graph, goal, marks),
    }
  })
  return { tasks, reports }
}
export function week(g, s) {
  const shanghai = new Date((now() + 28800) * 1000)
  shanghai.setUTCDate(shanghai.getUTCDate() - ((shanghai.getUTCDay() + 6) % 7))
  const week = shanghai.toISOString().slice(0, 10)
  if (g.week === week) return false
  g.week = week
  const end = Date.parse(week + "T00:00:00+08:00") / 1000,
    start = end - 604800
  const { tasks, reports } = assess(g, namesOf(s), g.teacher, end)
  function save(uid, score, lines) {
    const data = (g.weeks[uid] ??= [])
    data.unshift({ week, score, lines })
    data.splice(12)
    inform(g, uid, "report", ++g.seq, "上周学习报告已生成 · " + week)
  }
  for (const r of reports) {
    const reviews = tasks.flatMap((t) =>
      t.rows.filter((a) => a.uid === r.uid && a.graded >= start && a.graded < end).map((a) => [t, a]),
    )
    const k = r.plan.find((n) => !n.passed)?.node
    save(r.uid, r.score, [
      "截至周末已提交 " + r.complete + "/" + r.total + " 项",
      "上周收到 " + reviews.length + " 份批改",
      "下一步 · " + (NODES[k]?.[0] || "综合应用"),
      ...reviews
        .filter(([t, a]) => a.points < t.maximum)
        .slice(0, 5)
        .map(([t, a]) => t.title + " · " + a.note),
    ])
  }
  const graded = reports.map((r) => r.score).filter((n) => n != null),
    fresh = tasks.filter((t) => t.rows.some((a) => a.submitted >= start && a.submitted < end))
  save(g.teacher, graded.length ? Math.round((sum(graded) * 10) / graded.length) / 10 : null, [
    "上周有新提交的任务 " + fresh.length + " 项",
    ...["watch", "missed"].map(
      (k, i) =>
        (i ? "逾期未交 · " : "连续两次未达标 · ") +
        (reports
          .filter((r) => r[k].length)
          .map((r) => r.name)
          .join("、") || "无"),
    ),
    ...fresh
      .filter((t) => t.accuracy != null)
      .slice(0, 6)
      .map((t) => t.title + " · 客观题正确率 " + t.accuracy + "%"),
  ])
  return true
}
export function state(s, g, id, revision) {
  const teacher = id === g.teacher,
    names = namesOf(s),
    m = g.members[id]
  const threads = g.threads
    .filter((t) => teacher || t.owner === id || t.scope !== "private")
    .map(({ seen, ...t }) => ({
      ...t,
      name: names[t.owner],
      delivered: t.scope === "private" ? seen[teacher ? t.owner : g.teacher] || 0 : 0,
      unread: t.messages.filter((a) => a.uid !== id && a.id > (seen[id] || 0)).length,
    }))
    .sort((a, b) => b.pinned - a.pinned || b.messages.at(-1).id - a.messages.at(-1).id)
  const lessons = g.lessons
    .slice(0, 21)
    .map(({ attendees, marks, activities, signCode, signedAt, polls = [], board = {}, ...l }) => {
      const pages = {}
      for (const a of marks) {
        if ((!teacher && a.uid !== id) || (!a.saved && !a.puzzled)) continue
        let p = (pages[a.page] ??= { page: a.page, puzzled: 0, saved: 0 })
        if (a.puzzled) p.puzzled++
        if (a.saved) p.saved++
      }
      return {
        ...l,
        board: boardView(board, id, teacher, l.closed, names),
        polls: polls.map(({ votes, ...poll }) => ({
          ...poll,
          ended: !!l.closed || poll.ended,
          mine: votes[id] ?? null,
          counts: poll.options.map((_, i) => Object.values(votes).filter((v) => v === i).length),
        })),
        requiresCode: !!signCode,
        ...(teacher && !l.closed && l.sign_until > now() ? { signCode } : {}),
        ...(teacher
          ? {
              roster: s.users
                .filter((user) => g.members[user.id])
                .map((user) => ({
                  uid: user.id,
                  name: user.name,
                  number: user.number,
                  at: signedAt?.[user.id] ?? (attendees.includes(user.id) ? l.opened : null),
                })),
            }
          : {}),
        signs: attendees.length,
        signed: attendees.includes(id),
        present: teacher ? attendees.map((uid) => names[uid]) : [],
        flags: Object.values(pages),
        questions: threads.filter((t) => t.lesson === l.id).map((t) => t.id),
        activities: activities.map((a) => ({ ...a, winner: names[a.winner] || null, mine: a.winner === id })),
      }
    })
  const resources = g.resources.map((r) => ({
    ...r,
    ...(m?.positions[r.id] || { page: 1, rev: 0, done: false, segments: {} }),
  }))
  const notices = g.notices
    .filter((n) => n.uid === id && n.time <= now())
    .sort((a, b) => b.unread - a.unread || b.time - a.time || b.id - a.id)
  return {
    viewer: id,
    revision,
    serverTime: now(),
    size: studentIds(g).length,
    teacher: names[g.teacher],
    resources,
    goals: GOALS,
    nodes: NODES,
    bank: teacher ? BANK : BANK.slice(0, 6).map(hide),
    graph: g.graph,
    invite: teacher ? g.invite : null,
    live: lessons.find((l) => !l.closed) || null,
    history: lessons.filter((l) => l.closed).slice(0, 20),
    threads,
    notices: notices.slice(0, 50),
    unread: notices.filter((n) => n.unread).length,
    weekly: g.weeks[id] || [],
    ...assess(g, names, id),
  }
}
