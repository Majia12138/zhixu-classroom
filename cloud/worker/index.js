import { d1 } from "./d1.js"
import { gzipSync, gunzipSync, strToU8, strFromU8 } from "fflate"
import { now, token, check, allow, field, lookup, int, init, BANK, VERSION, hide } from "./core.js"
import { sha, password, matches, activate, admin, profile, directory } from "./users.js"
import { state, week } from "./views.js"
import { write } from "./actions.js"
import { qr, download, upload, xlsx, roster } from "./io.js"

const json = (data, status = 200, extra = {}) =>
  Response.json(data, {
    status,
    headers: { "cache-control": "private,no-store", "x-content-type-options": "nosniff", ...extra },
  })
function staticFile(url, request) {
  let path = url.pathname
  if (path === "/") {
    url.pathname = /iPhone|Mobile|Android/i.test(request.headers.get("user-agent") || "") ? "/m/" : "/web/"
    return Response.redirect(url.href, 302)
  }
  if (path === "/m" || path === "/web") path += "/"
  if (path.endsWith("/")) path += "index.html"
  const content = __FILES__[path]
  if (typeof content !== "string") return new Response("Not found", { status: 404 })
  const ext = path.split(".").pop()
  return new Response(content, {
    headers: {
      "content-type":
        { js: "text/javascript", css: "text/css", html: "text/html", svg: "image/svg+xml" }[ext] +
        "; charset=utf-8",
      "cache-control": ext === "html" ? "no-store" : "public,max-age=86400",
      "referrer-policy": "same-origin",
      "x-content-type-options": "nosniff",
      "x-frame-options": "SAMEORIGIN",
    },
  })
}
function encode(s) {
  const bytes = strToU8(JSON.stringify(s))
  check(bytes.length < 12000000, "数据量已达当前课堂容量，请联系管理员", 507)
  const compressed = gzipSync(bytes, { level: 1 })
  check(compressed.length < 1850000, "课堂存储空间不足，请联系管理员", 507)
  return compressed.buffer.slice(compressed.byteOffset, compressed.byteOffset + compressed.length)
}
async function read(env, db) {
  let r = await db.read()
  if (!r) {
    const seed = init(JSON.parse(env.ACTIVATION_HASHES || "{}"))
    await db.seed(encode(seed))
    r = await db.read()
  }
  return { s: JSON.parse(strFromU8(gunzipSync(new Uint8Array(r.payload)))), rev: r.rev }
}
async function throttle(request, db, p) {
  const source = request.headers.get("cf-connecting-ip") || request.headers.get("x-real-ip") || ""
  const k = await sha(source + "|" + String(p.identifier || p.studentNo || "").slice(0, 80))
  const time = now()
  const row = await db.throttle(k, time)
  allow(row.attempts <= 10, "请求过于频繁，请稍后再试", 429)
  return k
}
async function run(request, env) {
  const url = new URL(request.url),
    method = request.method,
    db = env.store || d1(env.DB)
  if (!url.pathname.startsWith("/api/v1/")) return staticFile(url, request)
  const path = url.pathname.slice(8),
    get = method === "GET"
  const origin = request.headers.get("origin")
  if (!get) {
    allow(!origin || origin === url.origin, "请从本站提交")
    allow(["POST", "PUT"].includes(method), "无效请求", 405)
    allow(request.headers.get("sec-fetch-site") !== "cross-site")
  }
  if (path === "health") {
    return json({ version: VERSION, ok: await db.health() })
  }
  if (path === "auth/capabilities")
    return json({
      demo: false,
      password: true,
      cloud: true,
      wechat: false,
      ai: false,
      mobileUrl: url.origin + "/m/",
    })
  if (path === "mobile-qr") return qr(url.origin + "/m/")
  if (path === "auth/wechat/exchange")
    return json({ code: "WECHAT_DISABLED", detail: "微信登录暂未启用" }, 501)
  const authenticating = ["auth/login", "auth/activate", "auth/reset"].includes(path)
  const sid = (request.headers.get("cookie") || "").match(/(?:^|;\s*)__Host-zhixu=([a-f0-9]{64})\b/)?.[1]
  const digest = sid ? await sha(sid) : ""
  const revision = get && /^classes\/\d+\/revision$/.test(path)
  const ticket = digest ? await db.ticket(digest, now(), revision) : null
  if (!authenticating) {
    allow(ticket, "请先登录", 401)
    if (!get) allow(matches(ticket.csrf, request.headers.get("x-csrf-token")), "会话已切换，请刷新")
    if (path === "auth/logout" && !get) {
      await db.logout(digest)
      return new Response(null, {
        status: 204,
        headers: { "Set-Cookie": "__Host-zhixu=; Secure; HttpOnly; SameSite=Lax; Path=/; Max-Age=0" },
      })
    }
    if (revision) return json({ revision: ticket.rev ?? 0 })
  }
  const fileRoute = path === "admin/roster" || /^classes\/\d+\/upload$/.test(path)
  let p = {},
    file
  if (!get) {
    check(
      Number(request.headers.get("content-length") || 0) < (fileRoute ? 53 : 1) * 1024 * 1024,
      "请求过大",
      413,
    )
    if (fileRoute) {
      file = (await request.formData()).get("file")
      check(file, "请选择文件")
    } else {
      check(request.headers.get("content-type")?.includes("application/json"), "请使用 JSON", 415)
      p = await request.json()
      check(p && typeof p === "object" && !Array.isArray(p))
    }
  }
  const gate = authenticating ? await throttle(request, db, p) : null
  if (authenticating) allow(method === "POST", "无效请求", 405)
  // Re-evaluate the entire command against the latest committed version on contention.
  for (let attempt = 0; attempt < 10; attempt++) {
    const { s, rev } = await read(env, db)
    const u = ticket ? s.users.find((a) => a.id === ticket.uid) : null
    let result,
      changed = false
    if (authenticating) {
      if (path === "auth/login") {
        const number = field(p, "identifier", 80)
        check(typeof p.password === "string" && p.password.length <= 128)
        const a = s.users.find((v) => v.number === number || v.phone === number)
        const valid = matches(await password(p.password, a?.salt || token()), a?.hash)
        allow(a?.active && valid, "账号或密码错误", 401)
        const secret = token(32),
          csrf = token(24),
          expires = now() + 28800
        await db.login({
          time: now(),
          digest,
          sid: await sha(secret),
          uid: a.id,
          gen: a.gen,
          csrf,
          expires,
          gate,
        })
        return json({ csrf, userId: a.id, roles: [a.role], expiresAt: expires }, 200, {
          "Set-Cookie": "__Host-zhixu=" + secret + "; Secure; HttpOnly; SameSite=Lax; Path=/; Max-Age=28800",
        })
      }
      result = await activate(s, path, p)
      changed = true
    } else {
      allow(u?.active && ticket.gen === u.gen, "请先登录", 401)
      if (path === "auth/csrf") return json({ csrf: ticket.csrf })
      if (path === "auth/me") return json(profile(s, u))
      if (path === "admin" || path.startsWith("admin/")) {
        allow(u.role === "admin")
        if (get) return json(directory(s))
        result = await admin(s, u, path, path === "admin/roster" ? await roster(file) : p)
        changed = true
      } else if (path === "join" && !get) {
        const code = field(p, "invite").toUpperCase()
        const g = s.groups.find((g) => g.invite === code)
        allow(g?.members[u.id], "邀请码无效或不在本班名单中")
        if (p.confirm === g.id) {
          g.members[u.id].joined = true
          changed = true
        }
        result = { id: g.id, name: g.name, teacher: lookup(s.users, g.teacher).name }
      } else if (path === "export/0" && get) {
        allow(u.role === "admin")
        return xlsx([
          ["学号", "姓名", "班级编号"],
          ...directory(s).users.flatMap((u) => u.classes.map((c) => [u.number, u.name, c])),
        ])
      } else {
        const m = path.match(/^(?:classes|export)\/(\d+)(?:\/(.+))?$/)
        check(m, "无此接口", 404)
        const g = lookup(s.groups, Number(m[1])),
          teacher = g.teacher === u.id
        const op = m[2] || ""
        allow(
          teacher || g.members[u.id]?.joined || (op === "actions/sign" && !get && g.members[u.id]),
          "请联系老师确认你在班级名单内",
        )
        if (get && path.startsWith("export/")) {
          allow(teacher)
          const { tasks, reports } = state(s, g, u.id, rev)
          return xlsx([
            ["学生", "阶段成绩", "完成率(%)", "连续未达标", ...tasks.map((t) => t.title)],
            ...reports.map((r) => [
              r.name,
              r.score,
              r.rate,
              r.watch.join("、"),
              ...tasks.map((t) => t.rows.find((a) => a.uid === r.uid)?.points),
            ]),
          ])
        }
        if (get && op === "lesson-qr") {
          allow(teacher)
          const l = g.lessons[0]
          allow(
            l &&
              !l.closed &&
              l.signCode &&
              l.sign_until > now() &&
              l.id === Number(url.searchParams.get("lesson")),
            "本次签到已结束",
            409,
          )
          return qr(url.origin + "/web/?checkin=" + [g.id, l.id, l.signCode].join("."))
        }
        if (get && op === "qr") {
          allow(teacher)
          return qr(url.origin + "/m/?join=" + g.invite)
        }
        if (get && op.startsWith("files/")) return download(g, u, op.slice(6), env.BUCKET, request)
        if (!get && op === "upload") return json(await upload(g, u, file, env.BUCKET))
        if (op.startsWith("practice/")) {
          const q = BANK.findLast((q) => q.node === op.slice(9))
          check(q, "知识点不存在")
          if (get) return json(hide(q))
          const answer = int(p.answer, 0, q.choices.length - 1)
          return json({ answer, correct: answer === q.correct, explain: q.explain })
        }
        changed = week(g, s)
        if (get && op === "state") result = state(s, g, u.id, rev + Number(changed))
        else {
          check(
            !get && (op === "assist" || op === "resources" || /^actions\/[A-Za-z]+$/.test(op)),
            "无此接口",
            404,
          )
          const action = op.startsWith("actions/") ? op.slice(8) : op
          const key = field({ v: request.headers.get("Idempotency-Key") || token() }, "v", 128)
          const prior = g.keys.find((a) => a.key === key && a.uid === u.id && a.action === action)
          if (prior) return json(prior.result)
          if (p.file && ["resources", "submit"].includes(action)) {
            check(
              typeof p.file === "string" &&
                p.file.startsWith(g.id + "_" + u.id + "_") &&
                /^\d+_\d+_[a-f0-9]{32}\.(txt|pdf|docx|mp4|pptx)$/.test(p.file) &&
                (await env.BUCKET.head(p.file)),
              "附件无效",
            )
          }
          if (action === "resources" && p.slides != null) {
            allow(teacher)
            const pages = p.slides
            check(
              !p.file && Array.isArray(pages) && pages.length >= 1 && pages.length <= 300,
              "每次同步 1 至 300 页",
            )
            check(
              pages.every(
                (name) =>
                  typeof name === "string" &&
                  name.startsWith(g.id + "_" + u.id + "_") &&
                  /^\d+_\d+_[0-9a-f]{32}\.jpg$/.test(name),
              ),
              "课件页面无效",
            )
            const bucket = env.BUCKET
            const ok = bucket.heads
              ? await bucket.heads(pages)
              : (await Promise.all(pages.map((n) => bucket.head(n)))).every(Boolean)
            check(ok, "课件页面没有上传完整")
          }
          result = write(g, u, action, p)
          g.keys.unshift({ uid: u.id, action, key, result })
          g.keys.splice(256)
          changed = true
        }
      }
    }
    if (!changed) return json(result)
    if (await db.save(encode(s), rev)) {
      if (gate) await db.clear(gate)
      return json(result)
    }
  }
  return json({ detail: "操作繁忙，请刷新后重试" }, 409)
}
export default {
  async fetch(request, env) {
    try {
      return await run(request, env)
    } catch (e) {
      if (!e.status) console.error("Classroom request failed", e.name, e.stack?.split("\n")[1]?.slice(0, 130))
      return json({ detail: e.status ? e.message : "暂时无法处理，请稍后再试" }, e.status || 500)
    }
  },
}
