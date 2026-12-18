// Only the server can call this fixed RPC on its own CloudBase environment.
export function rpcFor(env, send = fetch) {
  const { TCB_ENV: id, CLOUDBASE_APIKEY: key } = env
  if (!/^[a-z0-9][a-z0-9-]{1,62}$/.test(id || "") || !key) throw Error("CloudBase 配置未完成")
  const endpoint = "https://" + id + ".api.tcloudbasegateway.com/v1/rdb/rest/rpc/zhixu_classroom"
  return async (op, args = {}) => {
    const response = await send(endpoint, {
      method: "POST",
      headers: { authorization: "Bearer " + key, "content-type": "application/json" },
      redirect: "error",
      signal: AbortSignal.timeout(2400),
      body: JSON.stringify({ op, args }),
    })
    if (!response.ok) {
      console.error("CloudBase database", op, response.status)
      throw Object.assign(Error("课堂数据库暂不可用，请稍后重试"), { status: 503 })
    }
    return response.json()
  }
}
const base64 = data => Buffer.from(data).toString("base64")

export function bindings(call, hashes) {
  const store = {
    health: () => call("health"),
    async read() {
      const row = await call("read")
      if (row) row.payload = Buffer.from(row.payload, "base64")
      return row
    },
    seed: data => call("seed", { data: base64(data) }),
    save: (data, rev) => call("save", { data: base64(data), rev }),
    ticket: (digest, time) => call("ticket", { digest, time }),
    logout: digest => call("logout", { digest }),
    login: args => call("login", args),
    throttle: (key, time) => call("throttle", { key, time }),
    clear: key => call("clear", { key }),
  }
  const BUCKET = {
    async put(name, stream) {
      const bytes = await new Response(stream).arrayBuffer()
      if (bytes.byteLength > 2097152) throw Object.assign(Error("体验环境单个附件限 2 MB"), { status: 413 })
      await call("put", { name, data: base64(bytes) })
    },
    head: name => call("head", { name }),
    heads: names => call("heads", { names }),
    async get(name, { range }) {
      const row = await call("get", { name })
      if (!row) return null
      const body = Buffer.from(row.data, "base64"), size = body.length
      const parts = /^bytes=(\d*)-(\d*)$/.exec(range.get("range") || "")
      if (!parts || !(parts[1] || parts[2])) return { body, size }
      const offset = parts[1] ? Number(parts[1]) : Math.max(0, size - Number(parts[2]))
      const end = parts[1] && parts[2] ? Math.min(Number(parts[2]) + 1, size) : size
      if (end <= offset) throw Object.assign(Error("无效的文件范围"), { status: 416 })
      return { size, body: body.subarray(offset, end), range: { offset, length: end - offset } }
    },
  }
  return { store, BUCKET, ACTIVATION_HASHES: hashes }
}
