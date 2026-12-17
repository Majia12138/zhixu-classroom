import { build } from "esbuild"
import { readFileSync, readdirSync, mkdirSync, writeFileSync } from "node:fs"
import { fileURLToPath } from "node:url"
import { join, relative } from "node:path"
import { execFileSync } from "node:child_process"

const root = fileURLToPath(new URL("../../", import.meta.url))
const py = process.env.PYTHON || (process.platform === "win32" ? ".venv/Scripts/python.exe" : "python3")
const course = execFileSync(py, ["-X", "utf8", "-c",
  "import json,runpy,pathlib; c=runpy.run_path('server/content.py'); print(json.dumps({k:c[k] for k in ('BANK','NODES','GRAPH','GOALS')} | {'VERSION':pathlib.Path('VERSION').read_text().strip()}))"
], { cwd: root })
writeFileSync(join(root, "cloud/worker/course.json"), course)
const assets = {}
for (const [client, folder] of [["web","web/dist"], ["m","mobile/dist/build/h5"]]) {
  const dir = join(root, folder)
  for (const entry of readdirSync(dir, { recursive: true, withFileTypes: true })) {
    if (!entry.isFile() || !/\.(js|css|html|svg)$/.test(entry.name)) continue
    const path = join(entry.parentPath, entry.name)
    const url = "/" + client + "/" + relative(dir, path).replaceAll("\\", "/")
    assets[url] = readFileSync(path, "utf8").replace(/(?:Teach|Learn|Admin)@123/g, "")
  }
  if (!assets["/" + client + "/index.html"]) throw Error("请先构建双端网页")
}
const out = join(root, "test-results/cn-release/functions/zhixu")
mkdirSync(out, { recursive: true })
const allowed = ["index.js", "scf_bootstrap"]
if (readdirSync(out).some(f => !allowed.includes(f))) throw Error("部署目录含非预期文件，已停止")
await build({
  absWorkingDir: root, entryPoints: ["cloud/china/server.mjs"],
  outfile: join(out, "index.js"), format: "cjs", platform: "node", target: "node24",
  footer: { js: "if (require.main === module) module.exports.create(process.env).listen(9000, '0.0.0.0')" },
  bundle: true, minify: true, legalComments: "inline", define: { __FILES__: JSON.stringify(assets) },
})
writeFileSync(join(out, "scf_bootstrap"), "#!/bin/bash\nexec node index.js\n", {mode: 0o755})
console.log("已构建 HTTP 云函数，包含 " + Object.keys(assets).length + " 个网页文件，未联网发布。")
