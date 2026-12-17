import { createServer } from "node:http"
import { gzipSync } from "node:zlib"

export function classroomServer(app, env, origin) {
  // Resolve redirects and QR codes against the configured gateway, not arbitrary client headers.
  if (!/^https:\/\/[a-z0-9.-]+$/.test(origin || "") || new URL(origin).origin !== origin)
    throw Error("请设置 ZHIXU_ORIGIN 为 https 开头、不带末尾斜杠的网关地址")
  return createServer(async (req, res) => {
    function fail(status, detail) {
      res.writeHead(status, { "content-type": "application/json", "cache-control": "no-store" })
      res.end(JSON.stringify({ detail }))
    }
    try {
      if (!/^\/(?![\\/])/.test(req.url)) return fail(400, "请求路径错误")
      const method = req.method
      if (!["GET", "HEAD", "POST", "PUT"].includes(method)) return fail(405, "无效请求")
      const target = new URL(origin + req.url)
      if (target.origin !== origin) return fail(400, "请求路径错误")
      // CloudBase can rewrite a 302 from the domain root. Serve the selected
      // index directly instead. Both builds use absolute asset and API URLs.
      if (target.pathname === "/" || target.pathname === "/go/" || target.pathname === "/go") {
        target.pathname = /Mobile|Android|iPhone/i.test(req.headers["user-agent"] || "") ? "/m/" : "/web/"
      }
      const headers = new Headers()
      for (const k of ["content-type", "cookie", "x-csrf-token", "idempotency-key", "origin", "sec-fetch-site", "user-agent", "range"])
        if (typeof req.headers[k] === "string") headers.set(k, req.headers[k])
      let body
      if (method === "POST" || method === "PUT") {
        const multipart = headers.get("content-type")?.startsWith("multipart/form-data")
        const max = multipart ? 2097152 + 16384 : 1048575
        const msg = multipart ? "体验环境单个附件限 2 MB" : "请求过大"
        if (Number(req.headers["content-length"]) > max) return fail(413, msg)
        const parts = []
        let length = 0
        for await (const chunk of req) {
          length += chunk.length
          if (length > max) return fail(413, msg)
          parts.push(chunk)
        }
        body = Buffer.concat(parts)
        headers.set("content-length", String(length))
      }
      const request = new Request(target, { headers, method: method === "HEAD" ? "GET" : method, body })
      const response = await app.fetch(request, env)
      const out = Object.fromEntries(response.headers)
      let buffer = Buffer.from(await response.arrayBuffer())
      if (/^(text\/|image\/svg)/.test(out["content-type"] || "") && buffer.length > 1024) {
        out.vary = "Accept-Encoding"
        if (/(?:^|,\s*)gzip(?:,|$)/i.test(req.headers["accept-encoding"] || "")) {
          buffer = gzipSync(buffer, { level: 4 })
          out["content-encoding"] = "gzip"
        }
      }
      if (![204, 304].includes(response.status)) out["content-length"] = buffer.length
      res.writeHead(response.status, out)
      res.end(method === "HEAD" ? undefined : buffer)
    } catch {
      if (!res.headersSent) fail(500, "课堂服务暂不可用")
      else res.destroy()
    }
  })
}
