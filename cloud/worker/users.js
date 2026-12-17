import { now, token, check, allow, int, field, lookup, account, group, member } from "./core.js"
const utf8 = new TextEncoder()
const hex = (bytes) => Array.from(new Uint8Array(bytes), (n) => n.toString(16).padStart(2, "0")).join("")
export async function sha(s) {
  return hex(await crypto.subtle.digest("SHA-256", utf8.encode(s)))
}
export async function password(text, salt) {
  const key = await crypto.subtle.importKey("raw", utf8.encode(text), "PBKDF2", false, ["deriveBits"])
  return hex(
    await crypto.subtle.deriveBits(
      { name: "PBKDF2", hash: "SHA-256", iterations: 100000, salt: utf8.encode(salt) },
      key,
      256,
    ),
  )
}
export function matches(a, b) {
  if (typeof a !== "string" || typeof b !== "string" || a.length !== b.length) return false
  let diff = 0
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i)
  return diff === 0
}
export function phone(u) {
  return u.phone ? u.phone.slice(0, 3) + "****" + u.phone.slice(-4) : null
}
export function profile(s, u) {
  return {
    id: u.id,
    name: u.name,
    role: u.role,
    phone: phone(u),
    classes: s.groups
      .filter((g) => g.teacher === u.id || g.members[u.id]?.joined)
      .map(({ id, name, term }) => ({ id, name, term, archived: false })),
  }
}
export function directory(s) {
  return {
    users: s.users.map((u) => ({
      id: u.id,
      name: u.name,
      number: u.number,
      phone: phone(u),
      role: u.role,
      active: u.active,
      activated: !!u.hash,
      classes: s.groups.filter((g) => g.members[u.id]).map((g) => g.id),
    })),
    classes: s.groups.map(({ id, name, teacher, term, invite }) => ({ id, name, teacher, term, invite })),
  }
}
async function issue(u) {
  const t = token(8),
    reset = !!u.hash
  u.code = {
    purpose: reset ? "reset" : "activate",
    digest: await sha(t),
    expires: now() + (reset ? 900 : 86400),
  }
  return t
}
async function enroll(s, p) {
  const number = field(p, "number", 60),
    name = field(p, "name", 50),
    role = p.role
  check(["student", "teacher"].includes(role))
  const g = role === "student" ? lookup(s.groups, p.cid) : null
  let u = s.users.find((a) => a.number === number),
    code = null
  check(!s.users.some((a) => a.phone === number), "登录标识已占用")
  if (u) check(g && u.role === role && u.name === name && !g.members[u.id], "账号已存在或姓名不符")
  else {
    u = account(s.users.length + 1, number, name, role)
    code = await issue(u)
    s.users.push(u)
  }
  if (g) g.members[u.id] = member(u.id)
  return code
}
export async function admin(s, u, path, p) {
  allow(u.role === "admin")
  if (path === "admin/add") {
    if (p.role === "class") {
      const t = lookup(s.users, p.teacher)
      check(t.role === "teacher" && t.active)
      const g = group(s.groups.length + 1, field(p, "name", 80), field(p, "term", 50), t.id)
      s.groups.push(g)
      return { invite: g.invite }
    }
    return { code: await enroll(s, p) }
  }
  if (path === "admin/roster") {
    const results = []
    for (const [i, [number, name, cid]] of p.entries()) {
      try {
        const code = await enroll(s, { number, name, cid: Number(cid), role: "student" })
        results.push("第" + (i + 2) + "行成功 " + (code || "原账号"))
      } catch (e) {
        if (!e.status) throw e
        results.push("第" + (i + 2) + "行失败 · " + e.message)
      }
    }
    return { results }
  }
  const m = path.match(/^admin\/users\/(\d+)\/(toggle|reset-code|phone)$/)
  check(m, "操作不存在", 404)
  const target = lookup(s.users, Number(m[1]))
  allow(target.id !== u.id)
  if (m[2] === "reset-code") return { code: await issue(target) }
  if (m[2] === "toggle") target.active = !target.active
  else {
    allow(target.role === "student")
    const proof = field(p, "proofId", 40)
    const n = p.phone
    if (n) {
      check(typeof n === "string" && /^1[0-9]{10}$/.test(n), "请填写有效的 11 位手机号")
      check(
        !s.users.some((a) => a.number === n || (a.phone === n && a.id !== target.id)),
        "手机号已占用",
        409,
      )
    }
    target.phone = n || null
    s.audit.push({ uid: u.id, target: target.id, proof, time: now(), action: "phone" })
  }
  target.gen++
  return { phone: phone(target) }
}
export async function activate(s, path, p) {
  const u = s.users.find((a) => a.number === field(p, "studentNo", 60))
  const code = await sha(field(p, "code", 128).toLowerCase())
  check(
    u?.active &&
      u.code?.purpose === path.split("/")[1] &&
      u.code.expires > now() &&
      matches(code, u.code.digest),
    "账号或凭证无效，请联系管理员",
  )
  const value = path === "auth/activate" ? p.password : p.newPassword
  check(typeof value === "string" && value.length >= 8 && value.length <= 128, "密码长度应为 8 至 128 位")
  u.salt = token()
  u.hash = await password(value, u.salt)
  delete u.code
  u.gen++
  return {}
}
