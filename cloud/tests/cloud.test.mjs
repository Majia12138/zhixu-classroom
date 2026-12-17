import test from "node:test"
import { readFileSync } from "node:fs"
import { DatabaseSync } from "node:sqlite"
import app from "../worker/index.js"
import { lifecycle } from "./lifecycle.mjs"

const db = new DatabaseSync(":memory:")
db.exec(readFileSync("drizzle/0000_classroom.sql", "utf8"))
const files = new Map()
const env = {
  DB: {
    prepare(q) {
      const st = db.prepare(q)
      let args = []
      return {
        bind(...a) {
          args = a.map((x) => (x instanceof ArrayBuffer ? new Uint8Array(x) : x))
          return this
        },
        async first() {
          return st.get(...args)
        },
        async run() {
          return { meta: st.run(...args) }
        },
      }
    },
  },
  BUCKET: {
    async put(n, s) {
      files.set(n, await new Response(s).arrayBuffer())
    },
    async head(n) {
      return files.has(n)
    },
    async get(n) {
      return { body: files.get(n), size: files.get(n).byteLength }
    },
  },
}
test("Private cloud classroom lifecycle", t => lifecycle(t, app, env))
