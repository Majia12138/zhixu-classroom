import assert from "node:assert/strict"
import { sha } from "../worker/users.js"
import { xlsx, roster } from "../worker/io.js"
import { token } from "../worker/core.js"

export async function lifecycle(t, app, env) {
  const codes = Object.fromEntries(
    ["admin", "T1001", ...Array.from({ length: 6 }, (_, i) => String(2026001 + i))].map((id) => [
      id,
      token(),
    ]),
  )
  const digests = {}
  for (let [n, c] of Object.entries(codes)) digests[n] = await sha(c)
  env.ACTIVATION_HASHES = JSON.stringify(digests)
  const pw = token()
  const origin = "https://classroom.example"
  function client() {
    let cookie = "",
      csrf = ""
    async function send(path, body, status = 200, key = token(), method = body == null ? "GET" : "POST") {
      const form = body instanceof FormData
      const resp = await app.fetch(
        new Request(origin + "/api/v1/" + path, {
          method,
          headers: {
            cookie,
            "x-csrf-token": csrf,
            "Idempotency-Key": key,
            origin,
            ...(form ? {} : { "content-type": "application/json" }),
          },
          body: form ? body : JSON.stringify(body),
        }),
        env,
      )
      if (Array.isArray(status) ? !status.includes(resp.status) : resp.status !== status)
        assert.fail(
          path + " expected " + status + " got " + resp.status + " " + (await resp.text()).slice(0, 200),
        )
      if (resp.headers.has("set-cookie")) cookie = resp.headers.get("set-cookie").split(";")[0]
      if (!resp.headers.get("content-type")?.includes("json")) return resp
      const result = await resp.json()
      if (result.csrf) csrf = result.csrf
      return result
    }
    async function start(n, code = codes[n]) {
      const p = { studentNo: n, code, password: pw }
      await send("auth/activate", p)
      await send("auth/activate", p, 422)
      await send("auth/login", { identifier: n, password: pw })
      return send("auth/me")
    }
    const cls = "classes/1/"
    return {
      send,
      start,
      state: () => send(cls + "state"),
      act: (op, p = {}, ...extra) => send(cls + "actions/" + op, p, ...extra),
    }
  }
  const teacher = client(),
    student = client(),
    other = client(),
    admin = client()
  await t.test("Password login, activation, isolation and QR", async () => {
    const cap = await teacher.send("auth/capabilities")
    assert.equal(cap.demo, false)
    assert.equal(cap.mobileUrl, origin + "/m/")
    assert.match(await (await teacher.send("mobile-qr")).text(), /<svg/)
    await teacher.send("auth/login", { identifier: "T1001", password: "invalid" }, 401)
    await teacher.send("auth/me", undefined, 401)
    await teacher.start("T1001")
    await student.start("2026001")
    await other.start("2026002")
    await admin.start("admin")
    await student.send("admin", undefined, 403)
    await student.act("start", {}, 403)
    const st = await student.state()
    assert.equal(st.reports.length, 1)
    assert.equal(st.bank[0].correct, undefined)
    assert.equal(st.weekly.length, 1)
    assert.equal(st.reports[0].plan.find((n) => !n.passed).node, "clean")
  })
  await t.test("Path, reading, adaptive practice", async () => {
    await other.act("diagnose", { answers: [1, 0, 2, 1, 0, 2], rev: 0, goal: "group" })
    assert.equal((await other.state()).reports[0].plan.length, 5)
    await other.act("goal", { goal: "chart", rev: 0 }, 409)
    await other.act("reading", { asset: 1, page: 2, rev: 0 })
    await other.act("reading", { asset: 1, page: 3, rev: 0 }, 409)
    assert.equal((await other.send("classes/1/practice/clean")).correct, undefined)
  })
  await t.test("Teacher and student messages, delivery, protected scope", async () => {
    const post = { text: "缺考为什么要用空值？", scope: "private" }
    const a = await student.act("ask", post, 200, "same")
    assert.deepEqual(await student.act("ask", post, 200, "same"), a)
    await other.act("reply", { thread: a.thread, text: "x" }, 403)
    assert.equal((await other.state()).threads.length, 0)
    await student.send("classes/1/assist", { thread: a.thread })
    const r = await teacher.act("reply", { thread: a.thread, text: "要区分缺考和零分" })
    await student.act("seen", { thread: r.thread, last: r.message })
    await student.act("resolve", { thread: r.thread, last: r.message })
    assert.equal((await teacher.state()).threads[0].resolved, true)
    await other.act("ask", { scope: "discussion", text: "分组均值" })
    assert.equal((await student.state()).threads.length, 2)
  })
  await t.test("Attendance, slide feedback, simultaneous buzz, review", async () => {
    await teacher.act("start", { title: "数据清洗", asset: 4, checkin: "qr" })
    const { id: lesson, signCode: oldCode } = (await teacher.state()).live
    const publicLive = (await student.state()).live
    assert.equal(publicLive.signCode, undefined)
    assert.equal(publicLive.roster, undefined)
    const scan = "classes/1/lesson-qr?lesson=" + lesson
    await student.send(scan, undefined, 403)
    assert.match(await (await teacher.send(scan)).text(), /<svg/)
    await student.act("sign", { lesson }, 403)
    await student.act("sign", { lesson, code: "invalid" }, 403)
    await student.act("stopCheckin", { lesson }, 403)
    await teacher.act("stopCheckin", { lesson })
    await student.act("sign", { lesson, code: oldCode }, 409)
    await teacher.act("reopenCheckin", { lesson })
    await student.act("sign", { lesson, code: oldCode }, 403)
    const code = (await teacher.state()).live.signCode
    await Promise.all([student.act("sign", { lesson, code }), other.act("sign", { lesson, code })])
    await student.act("sign", { lesson, code })
    assert.equal((await teacher.state()).live.roster.filter((r) => r.at).length, 2)
    await teacher.act("poll", { lesson, question: "跟得上吗？", options: ["是", "否"] })
    const { id: poll } = (await student.state()).live.polls[0]
    await student.act("vote", { lesson, poll, choice: 0 })
    await student.act("vote", { lesson, poll, choice: 1 }, 409)
    assert.deepEqual((await teacher.state()).live.polls[0].counts, [1, 0])
    assert.equal((await other.state()).live.polls[0].votes, undefined)
    await teacher.act("finishPoll", { lesson, poll })
    await other.act("vote", { lesson, poll, choice: 1 }, 409)
    await teacher.act("page", { lesson, page: 2 })
    await other.act("mark", { lesson, page: 2, kind: "saved", on: true })
    await teacher.act("draw", { lesson, prompt: "如何处理缺失值？" })
    await teacher.act("race", { lesson, prompt: "如何统计均值？" })
    const live = (await teacher.state()).live
    assert.equal(live.signs, 2)
    assert.equal(live.flags[0].saved, 1)
    const activity = live.activities[0].id
    const answers = await Promise.all(
      [student, other].map(async (c) => {
        const result = await c.act("buzz", { lesson, activity }, [200, 409])
        return result.detail ? 0 : 1
      }),
    )
    assert.equal(answers[0] + answers[1], 1)
    await teacher.act("end", { lesson })
    assert.equal((await other.state()).history[0].flags[0].saved, 1)
    await teacher.send(scan, undefined, 409)
    await student.act("sign", { lesson, code }, 409)
  })
  await t.test("Targeted exercise, grading, notifications, mastery and exports", async () => {
    const q = (await teacher.state()).bank.filter((q) => q.node === "clean")
    const { task } = await teacher.act("publish", {
      title: "补练",
      deadline: Math.floor(Date.now() / 1000) + 3600,
      kind: "补练",
      questions: q,
      uid: 3,
    })
    assert.equal(
      (await other.state()).tasks.some((t) => t.id === task),
      false,
    )
    assert.equal((await student.state()).tasks[0].questions[0].correct, undefined)
    const { submission } = await student.act("submit", { task, version: 0, answers: q.map((k) => k.correct) })
    await teacher.act("grade", { submission, scores: q.map(() => 0), note: "完成得很好" })
    assert.equal((await student.state()).reports[0].marks.clean, 100)
    assert.equal((await teacher.state()).tasks[0].accuracy, 100)
    await student.send("export/1", undefined, 403)
    assert.ok((await (await teacher.send("export/1")).arrayBuffer()).byteLength > 500)
  })
  await t.test("Classroom files are private", async () => {
    const form = new FormData()
    form.append("file", new File(["%PDF-1.6"], "example.pdf"))
    const { file } = await teacher.send("classes/1/upload", form)
    await student.send("classes/1/files/" + file, undefined, 403)
    await teacher.send("classes/1/resources", { node: "clean", body: "复习", title: "课堂讲义", file })
    assert.equal(await (await student.send("classes/1/files/" + file)).text(), "%PDF-1.6")
  })
  await t.test("Slide photos, private scope, on-air projection and page bounds", async () => {
    const form = new FormData()
    form.append("file", new File([new Uint8Array([255, 216, 255, 1, 255, 217])], "p.jpg"))
    await student.send("classes/1/upload", form, 422)
    const first = (await teacher.send("classes/1/upload", form)).file
    await student.send("classes/1/files/" + first, undefined, 403)
    const second = (await teacher.send("classes/1/upload", form)).file
    const doc = { title: "投影一", node: "clean", slides: [first, second] }
    await teacher.send("classes/1/resources", { ...doc, slides: Array(301).fill(first) }, 422)
    await teacher.send("classes/1/resources", { ...doc, slides: Array(300).fill(first) })
    await teacher.send("classes/1/resources", { ...doc, slides: ["../bad.jpg"] }, 422)
    const { id: asset } = await teacher.send("classes/1/resources", doc)
    assert.equal((await student.send("classes/1/files/" + first)).headers.get("content-type"), "image/jpeg")
    await teacher.act("start", { title: "放映测试" })
    const { id: lesson } = (await teacher.state()).live
    await student.act("project", { lesson, asset }, 403)
    await teacher.act("project", { lesson, asset })
    await teacher.act("page", { lesson, page: 2 })
    assert.equal((await student.state()).live.page, 2)
    await teacher.act("page", { lesson, page: 3 }, 422)
    await teacher.act("end", { lesson })
  })
  await t.test(
    "Live quiz grading, role filters, grouping, moderated submissions and path evidence",
    async () => {
      await teacher.act("start", { title: "课堂练习" })
      const { id: lesson } = (await teacher.state()).live
      const initial = (await student.state()).reports[0]
      const q = {
        lesson,
        event: "sendQuiz",
        kind: "多选",
        node: "syntax",
        text: "哪些是整数？",
        choices: ["1", "1.5", "2"],
        correct: "02",
        explain: "整数",
        seconds: 60,
      }
      const answer = { lesson, event: "answer", quiz: 1, value: "20" }
      await teacher.act("session", q)
      await student.act("session", answer, 403)
      for (const user of [student, other]) await user.act("sign", { lesson })
      await student.act("session", q, 403)
      await teacher.act("session", q, 409)
      await student.act("session", { ...answer, value: "55" }, 422)
      await student.act("session", answer)
      await student.act("session", answer, 409)
      const hidden = (await student.state()).live.board.quizzes[0]
      assert.equal(hidden.mine, "02")
      for (const k of ["correct", "explain", "counts", "rows", "answers", "right"])
        assert.equal(hidden[k], undefined)
      assert.deepEqual((await teacher.state()).live.board.quizzes[0].counts, [1, 0, 1])
      const result = { lesson, quiz: 1, event: "revealQuiz" }
      await teacher.act("session", result, 409)
      await teacher.act("session", { ...result, event: "extendQuiz" })
      await teacher.act("session", { ...result, event: "stopQuiz" })
      await other.act("session", answer, 409)
      assert.deepEqual((await student.state()).reports[0].marks, initial.marks)
      await teacher.act("session", result)
      const r = (await student.state()).reports[0]
      assert.match(r.sources.syntax, /1 次随堂测验/)
      assert.equal(r.score, initial.score)
      assert.doesNotMatch((await other.state()).reports[0].sources.syntax, /随堂测验/)
      assert.equal((await other.state()).live.board.quizzes[0].rows, undefined)
      await teacher.act("session", { lesson, event: "group", count: 2 })
      assert.notEqual((await other.state()).live.board.myGroup, (await student.state()).live.board.myGroup)
      await student.act("session", { lesson, event: "post", text: "解法" })
      assert.deepEqual((await other.state()).live.board.posts, [])
      await teacher.act("session", { lesson, event: "sharePost", post: 1, anonymous: true })
      const post = (await other.state()).live.board.posts[0]
      assert.equal(post.name, "匿名同学")
      assert.equal(post.uid, undefined)
      await teacher.act("session", { lesson, event: "sharePost", post: 0 })
      assert.deepEqual((await other.state()).live.board.posts, [])
      let quiz = 1
      for (const [kind, correct, value] of [
        ["简答", "参考", "说明"],
        ["判断", "0", "1"],
        ["填空", "abc", "abc"],
        ["单选", "0", "1"],
      ]) {
        quiz++
        await teacher.act("session", { ...q, kind, correct, seconds: 0 })
        await student.act("session", { ...answer, quiz, value })
        await teacher.act("session", { ...result, quiz, event: "stopQuiz" })
        await teacher.act("session", { ...result, quiz })
        if (quiz === 2) assert.deepEqual((await student.state()).reports[0].marks, r.marks)
      }
      await teacher.act("end", { lesson })
      const s = await student.state()
      assert.equal(s.history[0].board.quizzes.length, 5)
      assert.equal(s.history[0].board.quizzes[3].right, null)
      assert.equal(s.history[0].board.quizzes[0].right, 0)
      assert.match(s.reports[0].sources.syntax, /3 次随堂测验/)
      assert.equal(s.reports[0].plan[0].passed, false)
      assert.equal(s.reports[0].score, initial.score)
    },
  )
  await t.test("Enrollment, invitation, XLSX, phone and revocation", async () => {
    const { code } = await admin.send("admin/add", { role: "student", name: "学生", number: "0088", cid: 1 })
    const x = client(),
      me = await x.start("0088", code)

    await x.send("classes/1/state", undefined, 403)
    await x.send("join", { invite: (await teacher.state()).invite, confirm: 1 })
    assert.equal((await x.state()).size, 7)
    const rows = [
      ["学号", "姓名", "班级编号"],
      ["00109", "小王", "1"],
    ]
    const file = new File([await xlsx(rows).arrayBuffer()], "test.xlsx")
    assert.deepEqual(await roster(file), rows.slice(1))
    const form = new FormData()
    form.append("file", file)
    assert.ok((await admin.send("admin/roster", form)).results[0].includes("成功"))
    await admin.send(
      "admin/users/" + me.id + "/phone",
      { phone: "13800000009", proofId: "test" },
      200,
      token(),
      "PUT",
    )
    await x.send("auth/me", undefined, 401)
    await x.send("auth/login", { identifier: "13800000009", password: pw })
    await x.send("auth/logout", {}, 204)
    await x.send("auth/me", undefined, 401)
  })
}
