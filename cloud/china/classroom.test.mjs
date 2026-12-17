import test from "node:test"
import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { once } from "node:events"
import { createRequire } from "node:module"
import { PGlite } from "@electric-sql/pglite"
import { lifecycle } from "../tests/lifecycle.mjs"
import { bindings } from "./postgres.mjs"

const { create } = createRequire(import.meta.url)("../../test-results/cn-release/functions/zhixu/index.js")
test("CloudBase HTTP package with local PostgreSQL", async t => {
  const db = new PGlite()
  t.after(() => db.close())
  await db.exec("CREATE ROLE anon; CREATE ROLE authenticated; CREATE ROLE service_role BYPASSRLS;")
  const schema = readFileSync(new URL("./schema.sql", import.meta.url), "utf8")
  await db.exec(schema)
  await db.exec(schema)
  const call = async (op, args = {}) => {
    const { rows } = await db.query("SELECT public.zhixu_classroom($1,$2::jsonb) AS result", [op, JSON.stringify(args)])
    return rows[0].result
  }
  await t.test("Private tables and RPC reject browser database roles", async () => {
    for (const role of ["anon", "authenticated"]) {
      await db.exec("SET ROLE " + role)
      await assert.rejects(call("read"), {code:"42501"})
      await assert.rejects(db.query("SELECT * FROM zhixu.logins"), {code:"42501"})
      await db.exec("RESET ROLE")
    }
    await assert.rejects(call("health"), {code:"42501"})
  })
  await db.exec("SET ROLE service_role")
  const config = { ZHIXU_ORIGIN: "https://classroom.example", TCB_ENV: "local-test", CLOUDBASE_APIKEY: "mock" }
  async function localRPC(url, request) {
    assert.equal(url, "https://local-test.api.tcloudbasegateway.com/v1/rdb/rest/rpc/zhixu_classroom")
    assert.equal(request.headers.authorization, "Bearer mock")
    assert.equal(request.redirect, "error")
    const { op, args } = JSON.parse(request.body)
    return Response.json(await call(op, args))
  }
  let base
  async function connect() {
    const { ACTIVATION_HASHES, ...production } = config
    production.ZHIXU_ACTIVATION_B64 = Buffer.from(ACTIVATION_HASHES).toString("base64")
    const server = create(production, localRPC).listen(0, "127.0.0.1")
    await once(server, "listening")
    t.after(() => server.close())
    base = "http://127.0.0.1:" + server.address().port
  }
  const client = {
    async fetch(request) {
      if (!base) await connect()
      const url = new URL(request.url)
      return fetch(base + url.pathname + url.search, {
        method: request.method, headers: request.headers,
        body: request.body && await request.arrayBuffer(),
      })
    },
  }
  await lifecycle(t, client, config)
  await t.test("Phone and desktop entry, assets, origin checks and persistence on restart", async () => {
    const before = await call("read")
    await connect()
    assert.equal((await call("read")).rev, before.rev)
    for (const [ua, path] of [["Android Mobile", "/m/"], ["Desktop", "/web/"]]) {
      const html = await (await fetch(base + path)).text()
      for (const route of ["/", "/go/", "/go?join=abc"]) {
        const r = await fetch(base + route, { headers: { "user-agent": ua }, redirect: "manual" })
        assert.equal(r.status, 200)
        assert.equal(await r.text(), html)
      }
      assert.match(html, /<script/)
      const scripts = [...html.matchAll(/src="([^"]+\.js)"/g)]
      assert.ok(scripts.length)
      for (const [, script] of scripts) {
        const url = new URL(script, base + path)
        assert.equal(url.origin, base)
        const js = await fetch(url)
        assert.equal(js.status, 200)
        assert.doesNotMatch(await js.text(), /(?:Teach|Learn|Admin)@123|CLOUDBASE_APIKEY/)
      }
    }
    assert.equal((await fetch(base + "/api/v1/health").then(r => r.json())).ok, true)
    assert.equal((await fetch(base + "/api/v1/auth/login", {method:"POST", headers:{origin:"https://evil.example"}})).status,403)
    assert.equal((await fetch(base + "/api/v1/classes/1/upload", {method:"POST", body: new Uint8Array(2130000)})).status,413)
    assert.equal((await fetch(base + "/schema.sql")).status, 404)
  })
  await t.test("Concurrent revision, expiration, file ranges and upload ceiling", async () => {
    const { store, BUCKET } = bindings(call)
    const { rev, payload } = await store.read()
    const writes = await Promise.all([store.save(payload, rev), store.save(payload, rev)])
    assert.equal(writes.filter(Boolean).length, 1)
    assert.equal((await store.throttle("try", 1)).attempts, 1)
    assert.equal((await store.throttle("try", 2)).attempts, 2)
    assert.equal((await store.throttle("try", 602)).attempts, 1)
    await BUCKET.put("clip", new Response("0123456789").body)
    const file = await BUCKET.get("clip", {range:new Headers({range:"bytes=2-5"})})
    assert.equal(file.body.toString(), "2345")
    await assert.rejects(BUCKET.put("big", new Response(new Uint8Array(2097153)).body), {status:413})
  })
})
