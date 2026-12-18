import { updateBoard } from "./board.js"
import {
  check,
  allow,
  field,
  int,
  lookup,
  token,
  NODES,
  GOALS,
  BANK,
  blank,
  now,
  studentIds,
  inform,
  sum,
  plan,
} from "./core.js"
function validate(q) {
  check(
    q &&
      Object.hasOwn(NODES, q.node) &&
      Array.isArray(q.choices) &&
      [0, 2, 3, 4, 5, 6].includes(q.choices.length) &&
      q.choices.every((c) => typeof c === "string" && c.trim() && c.length <= 200),
    "请核对题目和选项",
  )
  return {
    node: q.node,
    text: field(q, "text", 2000),
    explain: field(q, "explain", 1000, true),
    points: int(q.points, 1, 100),
    correct: q.choices.length ? int(q.correct, 0, q.choices.length - 1) : null,
    choices: q.choices,
  }
}
export function write(g, u, op, p) {
  const id = u.id,
    teacher = g.teacher === id,
    m = g.members[id],
    time = now()
  const conflict = (ok, msg) => allow(ok, msg, 409)
  function student(uid) {
    allow(g.members[int(uid)]?.joined)
    return uid
  }
  function live() {
    const l = g.lessons[0]
    conflict(l && !l.closed && l.id === p.lesson, "课堂已结束或已切换")
    return l
  }
  function page(asset) {
    return int(p.page, 1, lookup(g.resources, asset).body.split("\n---\n").length)
  }
  if (op === "read") {
    let count = 0
    for (const n of g.notices)
      if (n.uid === id && n.unread && n.time <= time && (p.id == null || p.id === n.id)) {
        n.unread = false
        count++
      }
    return { count }
  }
  if (["goal", "diagnose"].includes(op)) {
    allow(m)
    conflict(m.rev === p.rev, "目标已改变，请刷新")
    check(p.goal == null || (typeof p.goal === "string" && Object.hasOwn(GOALS, p.goal)))
    m.goal = p.goal ?? null
    if (op === "diagnose") {
      check(Array.isArray(p.answers) && p.answers.length === 6, "请完成诊断题")
      m.diagnosis = Object.fromEntries(
        BANK.slice(0, 6).map((q, i) => [
          q.node,
          int(p.answers[i], 0, q.choices.length - 1) === q.correct ? 100 : 0,
        ]),
      )
    }
    return { rev: ++m.rev }
  }
  if (op === "graph") {
    allow(teacher)
    plan(p.graph, null, {})
    g.graph = p.graph
  } else if (op === "invite") {
    allow(teacher)
    g.invite = token(5).toUpperCase()
  } else if (op === "resources") {
    allow(teacher)
    check(Object.hasOwn(NODES, p.node))
    g.resources.unshift({
      id: ++g.seq,
      node: p.node,
      slides: p.slides || null,
      body: p.slides
        ? p.slides.map((_, i) => "第 " + (i + 1) + " 页").join("\n---\n")
        : field(p, "body", 20000),
      title: field(p, "title"),
      file: p.file || null,
    })
    return { id: g.seq }
  } else if (op === "reading") {
    allow(m)
    const a = lookup(g.resources, p.asset),
      pos = (m.positions[a.id] ??= { page: 1, rev: 0, done: false, segments: {} })
    conflict(p.rev === pos.rev, "其他设备已更新阅读进度，请重新打开")
    pos.page = page(a.id)
    if (a.file?.endsWith(".mp4")) {
      const length = int(p.duration, 1, 43200)
      for (const i of (p.seconds || []).slice(0, 120)) {
        int(i, 0, length - 1)
        pos.segments[i] = (pos.segments[i] || 0) + 1
      }
      pos.done ||= Object.keys(pos.segments).length >= length * 0.9
    } else if (p.done) {
      check(pos.page === a.body.split("\n---\n").length, "请读至最后一页")
      pos.done = true
    }
    return { rev: ++pos.rev, page: pos.page, done: pos.done }
  } else if (op === "publish") {
    allow(teacher)
    check(["作业", "测验", "考试", "报告", "补练", "课堂练习"].includes(p.kind))
    const opens = int(p.opens || time),
      deadline = int(p.deadline)
    check(deadline > Math.max(opens, time), "截止时间需晚于当前和开放时间")
    check(
      Array.isArray(p.questions) && p.questions.length > 0 && p.questions.length <= 40,
      "请设置 1 至 40 道题目",
    )
    const rows = (p.uid ? [student(p.uid)] : studentIds(g)).map(blank)
    check(rows.length, "班级尚无学生")
    const t = {
      id: ++g.seq,
      opens,
      deadline,
      title: field(p, "title"),
      kind: p.kind,
      instructions: field(p, "instructions", 3000, true),
      retry: !!p.retry,
      questions: p.questions.map(validate),
      rows,
    }
    g.tasks.unshift(t)
    rows.forEach((r) => inform(g, r.uid, "task", t.id, "新" + t.kind + " · " + t.title, opens))
    return { task: t.id }
  } else if (["draft", "submit"].includes(op)) {
    allow(m)
    const t = lookup(g.tasks, p.task),
      r = t.rows.find((a) => a.uid === id)
    allow(r)
    conflict(t.opens <= time && time < t.deadline, "任务未开放或已截止")
    conflict(!r.submission || (t.retry && !r.grade), "本次提交已锁定")
    conflict((p.version ?? 0) === r.version, "已有更新的提交，请刷新")
    check(Array.isArray(p.answers) && p.answers.length === t.questions.length)
    p.answers.forEach((v, i) => {
      if (v != null) {
        let q = t.questions[i]
        if (q.choices.length) int(v, 0, q.choices.length - 1)
        else check(typeof v === "string" && v.length <= 8000)
      }
    })
    if (op === "draft") {
      r.draft = p.answers
      return {}
    }
    check(p.file || p.answers.some((v) => v != null && v !== ""), "请选择答案或填写内容")
    Object.assign(r, {
      submission: ++g.seq,
      version: r.version + 1,
      submitted: time,
      answers: p.answers,
      file: p.file || null,
      draft: null,
    })
    inform(g, g.teacher, "task", t.id, u.name + " 已提交 · " + t.title)
    return { submission: r.submission, version: r.version, created: time }
  } else if (op === "grade") {
    allow(teacher)
    int(p.submission)
    const t = g.tasks.find((t) => t.rows.some((r) => r.submission === p.submission))
    conflict(t, "学生已重交，需重新批改")
    const r = t.rows.find((a) => a.submission === p.submission)
    conflict((p.grade ?? null) === r.grade, "已有新成绩，请重新打开")
    check(Array.isArray(p.scores) && p.scores.length === t.questions.length)
    const scores = t.questions.map((q, i) =>
      q.choices.length ? (r.answers[i] === q.correct ? q.points : 0) : int(p.scores[i], 0, q.points),
    )
    inform(g, r.uid, "task", t.id, (r.grade ? "教师已更新成绩 · " : "教师已批改 · ") + t.title)
    Object.assign(r, {
      grade: ++g.seq,
      graded: time,
      scores,
      points: sum(scores),
      note: field(p, "note", 2000),
    })
    return { grade: r.grade }
  } else if (op === "start") {
    allow(teacher)
    conflict(!g.lessons.length || g.lessons[0].closed, "已有课堂进行中")
    if (p.asset) lookup(g.resources, p.asset)
    const l = {
      id: ++g.seq,
      title: field(p, "title", 100),
      sign_until: time + int(p.minutes ?? 15, 1, 180) * 60,
      opened: time,
      closed: null,
      asset: p.asset || null,
      round: 1,
      page: 1,
      attendees: [],
      signCode: p.checkin === "qr" ? token(4).toUpperCase() : null,
      signedAt: {},
      marks: [],
      activities: [],
    }
    g.lessons.unshift(l)
    studentIds(g).forEach((uid) => inform(g, uid, "lesson", l.id, "老师已开课 · " + l.title))
  } else if (op === "stopCheckin" || op === "reopenCheckin") {
    allow(teacher)
    const l = live()
    conflict(l.signCode, "本节没有开启扫码签到")
    if (op === "stopCheckin") {
      conflict(l.sign_until > time, "签到已结束")
      l.sign_until = time
    } else {
      conflict(l.sign_until <= time, "签到仍在进行")
      l.signCode = token(4).toUpperCase()
      l.sign_until = time + 300
    }
  } else if (op === "session") {
    updateBoard(live(), id, teacher, p)
  } else if (["poll", "vote", "finishPoll"].includes(op)) {
    const l = live()
    const polls = (l.polls ??= [])
    const current = polls[0]
    if (op === "poll") {
      allow(teacher)
      conflict(!current || current.ended, "请先结束上一次投票")
      check(
        Array.isArray(p.options) && p.options.length >= 2 && p.options.length <= 6,
        "请设置 2 至 6 个选项",
      )
      const options = p.options.map((choice) => field({ choice }, "choice", 60))
      check(new Set(options).size === options.length, "选项不可重复")
      polls.unshift({ id: ++g.seq, question: field(p, "question", 160), options, votes: {}, ended: false })
    } else {
      conflict(current && !current.ended && current.id === p.poll, "投票已结束")
      if (op === "finishPoll") {
        allow(teacher)
        current.ended = true
      } else {
        allow(m && l.attendees.includes(id), "请先签到")
        conflict(current.votes[id] == null, "已经投过票")
        current.votes[id] = int(p.choice, 0, current.options.length - 1)
      }
    }
  } else if (["sign", "mark", "end", "page", "draw", "race", "buzz", "resetDraw", "project"].includes(op)) {
    const l = live()
    if (op === "mark") {
      allow(m)
      page(l.asset)
      check(["puzzled", "saved"].includes(p.kind) && typeof p.on === "boolean")
      let a = l.marks.find((a) => a.uid === id && a.page === p.page)
      if (!a) {
        a = { uid: id, page: p.page }
        l.marks.push(a)
      }
      a[p.kind] = p.on
      return { page: p.page, kind: p.kind, on: p.on }
    }
    if (op === "sign") {
      allow(m)
      if (!l.attendees.includes(id)) {
        conflict(time < l.sign_until, "签到时间已过")
        allow(m.joined || l.signCode)
        if (l.signCode)
          allow(
            field(p, "code", 12, true).toUpperCase() === l.signCode,
            "请扫描教师展示的本节课二维码，或在电脑端输入正确的签到码",
          )
        m.joined = true
        ;(l.signedAt ??= {})[id] = time
        l.attendees.push(id)
      }
    } else if (op === "buzz") {
      allow(m)
      conflict(l.attendees.includes(id), "请先签到")
      let a = lookup(l.activities, p.activity)
      conflict(a.mode === "race" && !a.winner && time < a.ends, "抢答已结束")
      a.winner = id
    } else {
      allow(teacher)
      if (op === "end") {
        l.closed = time
        for (const t of g.threads) if (t.lesson === l.id) t.closed = true
      } else if (op === "project") {
        conflict(!l.asset, "课堂已有课件，请刷新")
        l.asset = lookup(g.resources, p.asset).id
        l.page = 1
      } else if (op === "page") l.page = page(l.asset)
      else if (op === "resetDraw") l.round++
      else {
        let winner = null,
          ends = time
        if (op === "draw") {
          const pool = l.attendees.filter(
            (uid) => !l.activities.some((a) => a.round === l.round && a.mode === "draw" && a.winner === uid),
          )
          check(pool.length, "暂无可抽取的签到学生，请等待签到或重置本轮")
          winner = pool[crypto.getRandomValues(new Uint32Array(1))[0] % pool.length]
        } else {
          conflict(
            !l.activities.some((a) => a.mode === "race" && !a.winner && a.ends > time),
            "已有抢答进行中",
          )
          ends += int(p.seconds ?? 30, 5, 300)
        }
        l.activities.unshift({
          id: ++g.seq,
          mode: op,
          prompt: field(p, "prompt", 500),
          round: l.round,
          winner,
          ends,
        })
      }
    }
  } else if (["ask", "reply", "resolve", "seen", "pin", "close", "assist"].includes(op)) {
    let t
    if (op === "ask") {
      const scope = p.scope
      check(["private", "class", "discussion"].includes(scope))
      t = {
        id: ++g.seq,
        scope,
        owner: teacher && scope === "private" ? student(p.uid) : id,
        lesson: scope === "class" ? live().id : null,
        context: field(p, "context", 180, true),
        closed: false,
        pinned: false,
        resolved: false,
        messages: [],
        seen: {},
      }
      g.threads.push(t)
    } else t = lookup(g.threads, p.thread)
    allow(teacher || t.owner === id || t.scope !== "private")
    let last = t.messages.at(-1)
    if (["ask", "reply", "assist"].includes(op)) {
      conflict(!t.closed, "讨论已经关闭")
      const ai = op === "assist"
      const exam = g.tasks.some(
        (t) => t.kind === "考试" && t.opens <= time && time < t.deadline && t.rows.some((r) => r.uid === id),
      )
      allow(!exam || (t.scope === "private" && !ai), "考试期间请使用私聊")
      let text
      if (ai) {
        allow(
          m && t.scope === "private" && !t.resolved && last.uid === id && !last.ai,
          "请先发送一条新的问题",
        )
        const words = [
          /变量|条件|语法|循环|if |\/\//i,
          /列表|下标|字典|键名/,
          /表格|csv|read_csv|表头/i,
          /缺考|缺失|空值|零分|均分|dropna|fillna/i,
          /分组|聚合|groupby|count/i,
          /画图|图表|柱状图|可视化/,
        ]
        const v = Object.values(NODES)[words.findIndex((re) => re.test(last.text + " " + t.context))]
        text = v
          ? "课程讲义提示 · " + v[0] + "\n" + v[3] + "\n" + v[5] + "\n可继续追问老师。"
          : "没有找到对应的课程资料，问题已保留在老师的待答列表。"
      } else text = field(p, "text", 2000)
      t.resolved = false
      const msg = { id: ++g.seq, name: ai ? "课程助手" : u.name, uid: id, text, created: time, ai }
      t.messages.push(msg)
      if (!ai && t.scope === "private")
        inform(
          g,
          teacher ? t.owner : g.teacher,
          "thread",
          t.id,
          u.name + " 发来私聊 · " + (t.context || "师生答疑"),
        )
      if (t.scope === "discussion" && id !== t.owner)
        inform(g, t.owner, "thread", t.id, u.name + " 回复讨论 · " + (t.context || "班级讨论"))
      return { thread: t.id, message: msg.id }
    }
    if (op === "seen") {
      lookup(t.messages, p.last)
      t.seen[id] = Math.max(t.seen[id] || 0, p.last)
      if (last.id === p.last)
        for (const n of g.notices)
          if (n.uid === id && n.kind === "thread" && n.target === t.id) n.unread = false
    } else if (op === "resolve") {
      allow(t.owner === id)
      conflict(last.id === p.last, "有新回复，请先阅读")
      t.resolved = !t.resolved
    } else {
      allow(teacher && t.scope === "discussion")
      if (op === "pin") t.pinned = !t.pinned
      else t.closed = !t.closed
    }
  } else check(false, "未知操作", 404)
  return {}
}
