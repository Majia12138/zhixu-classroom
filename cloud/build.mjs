import { build } from "esbuild"
import { readFileSync, mkdirSync, writeFileSync, cpSync, readdirSync } from "node:fs"
const assets = {}
for (const name of readdirSync("public-src", { recursive: true, withFileTypes: true })) {
  if (!name.isFile()) continue
  const file = (name.parentPath + "/" + name.name).replaceAll("\\", "/")
  const url = "/" + file.slice("public-src/".length)
  if (!/\.(js|css|html|svg)$/.test(url)) throw Error("Unexpected asset " + file)
  assets[url] = readFileSync(file, "utf8")
}
if (!assets["/web/index.html"] || !assets["/m/index.html"]) throw Error("Build the two web clients first")
mkdirSync("dist/server", { recursive: true })
mkdirSync("dist/.openai", { recursive: true })
cpSync(".openai/hosting.json", "dist/.openai/hosting.json")
cpSync("drizzle", "dist/drizzle", { recursive: true })
await build({
  entryPoints: ["worker/index.js"],
  outfile: "dist/server/index.js",
  format: "esm",
  bundle: true,
  platform: "browser",
  target: "es2022",
  minify: true,
  define: { __FILES__: JSON.stringify(assets) },
})
