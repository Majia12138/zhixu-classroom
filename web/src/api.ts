export const root = "/api/v1"
let csrf = ""
export function key() {
  return Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-")
}
export async function api(
  path: string,
  body?: any,
  method = body === undefined ? "GET" : "POST",
  token = key(),
) {
  const data = body instanceof FormData
  const resp = await fetch(root + path, {
    method,
    headers: {
      ...(data ? {} : { "Content-Type": "application/json" }),
      "X-CSRF-Token": csrf,
      "Idempotency-Key": token,
    },
    body: data ? body : JSON.stringify(body),
  })
  if (resp.status === 204) return {}
  const type = resp.headers.get("content-type") || ""
  if (!type.includes("json")) throw Error("服务暂不可用，请检查网络后重试")
  const result = await resp.json()
  if (!resp.ok) {
    if (resp.status === 401 && !path.includes("auth")) window.dispatchEvent(new Event("session-lost"))
    throw Error(typeof result.detail === "string" ? result.detail : result.message || "请核对输入并重试")
  }
  if (result.csrf) csrf = result.csrf
  return result
}
export const dt = (ts: number) =>
  ts
    ? new Date(ts * 1000).toLocaleString("zh-CN", {
        timeZone: "Asia/Shanghai",
        month: "numeric",
        day: "numeric",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      })
    : "—"
export const dateInput = (ts: number) => new Date((ts + 28800) * 1000).toISOString().slice(0, 16)
export const stamp = (str: string) => Math.floor(Date.parse(str + "+08:00") / 1000)
export const pct = (n: any) => (n == null ? "未评估" : n + "%")
export const answer = (q: any, v: any) => (q.choices.length ? q.choices[v] || "未作答" : v || "未作答")
