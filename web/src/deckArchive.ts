// Read the directory first and only expand ZIP parts used by the selected slide.
// These are classic single-disk OOXML packages. ZIP64 and encrypted packages are rejected.
const MB = 1024 ** 2
const MAX_DIRECTORY = 8 * MB
const MAX_XML = 8 * MB
const MAX_PAGE = 64 * MB
const decoder = new TextDecoder()
type Entry = { offset: number; packed: number; size: number; method: number }
const fail = (): never => {
  throw new Error("课件目录异常，请用 PowerPoint 或 WPS 另存为未加密的 .pptx")
}
const read = async (file: File, start: number, size: number) => {
  if (start < 0 || size < 0 || start + size > file.size) fail()
  return new DataView(await file.slice(start, start + size).arrayBuffer())
}

async function directory(file: File) {
  const tailLength = Math.min(65557, file.size)
  const tail = await read(file, file.size - tailLength, tailLength)
  let end = tailLength - 22
  while (
    end >= 0 &&
    (tail.getUint32(end, true) !== 0x06054b50 || end + 22 + tail.getUint16(end + 20, true) !== tailLength)
  )
    end--
  if (end < 0 || tail.getUint32(end + 4, true) !== 0) fail()
  const n = tail.getUint16(end + 10, true)
  const size = tail.getUint32(end + 12, true),
    offset = tail.getUint32(end + 16, true)
  if (n > 20000 || size > MAX_DIRECTORY || offset + size > file.size - tailLength + end) fail()
  const cd = await read(file, offset, size)
  const files = new Map<string, Entry>()
  for (let i = 0, pos = 0; i < n; i++) {
    if (pos + 46 > size || cd.getUint32(pos, true) !== 0x02014b50 || cd.getUint16(pos + 8, true) & 1) fail()
    const len = cd.getUint16(pos + 28, true)
    if (pos + 46 + len > size) fail()
    const name = decoder.decode(new Uint8Array(cd.buffer, pos + 46, len))
    const entry = {
      offset: cd.getUint32(pos + 42, true),
      packed: cd.getUint32(pos + 20, true),
      size: cd.getUint32(pos + 24, true),
      method: cd.getUint16(pos + 10, true),
    }
    if (files.has(name) || entry.offset + entry.packed > offset) fail()
    files.set(name, entry)
    pos += 46 + len + cd.getUint16(pos + 30, true) + cd.getUint16(pos + 32, true)
  }
  return files
}

async function unpack(file: File, entry: Entry, signal: AbortSignal) {
  const { offset, packed, size, method } = entry
  if ((method !== 8 && method !== 0) || packed > MAX_PAGE || size > MAX_PAGE) fail()
  const head = await read(file, offset, 30)
  if (head.getUint32(0, true) !== 0x04034b50 || head.getUint16(8, true) !== method) fail()
  const start = offset + 30 + head.getUint16(26, true) + head.getUint16(28, true)
  if (start + packed > file.size) fail()
  const input = file.slice(start, start + packed)
  if (!method) {
    if (size !== packed) fail()
    return new Uint8Array(await input.arrayBuffer())
  }
  const bytes = new Uint8Array(size)
  const reader = input.stream().pipeThrough(new DecompressionStream("deflate-raw")).getReader()
  let used = 0
  try {
    while (true) {
      signal.throwIfAborted()
      const { done, value } = await reader.read()
      if (done) break
      if (used + value.byteLength > size) fail()
      bytes.set(value, used)
      used += value.byteLength
    }
    if (used !== size) fail()
    return bytes
  } finally {
    await reader.cancel().catch(() => {})
  }
}
function xml(bytes: Uint8Array) {
  const content = decoder.decode(bytes)
  if (/<!DOCTYPE/i.test(content)) fail()
  const doc = new DOMParser().parseFromString(content, "application/xml")
  if (doc.getElementsByTagName("parsererror").length) fail()
  return doc
}
const rels = (path: string) => path.replace(/[^/]+$/, "_rels/$&.rels")
function links(part: string, bytes: Uint8Array) {
  const targets = new Map<string, { path: string; kind: string }>()
  for (const el of Array.from(xml(bytes).getElementsByTagNameNS("*", "Relationship"))) {
    const target = el.getAttribute("Target")
    if (!target || el.getAttribute("TargetMode") === "External" || target.includes(":")) continue
    const parts = target.startsWith("/") ? [] : part.split("/").slice(0, -1)
    for (const segment of target.split("/")) {
      if (segment === "..") parts.pop()
      else if (segment && segment !== ".") parts.push(segment)
    }
    const path = parts.join("/")
    if (path.startsWith("ppt/"))
      targets.set(el.getAttribute("Id") || "", {
        path,
        kind: el.getAttribute("Type")?.split("/").pop() || "",
      })
  }
  return targets
}

export async function openArchive(file: File, signal: AbortSignal) {
  const entries = await directory(file)
  const cache = new Map<string, Uint8Array>()
  let cached = 0
  const pres = "ppt/presentation.xml"
  async function get(path: string) {
    signal.throwIfAborted()
    const existing = cache.get(path)
    if (existing) return existing
    const entry = entries.get(path)
    if (!entry) throw Error("缺少课件内容，请重新保存文件")
    if (/\.(xml|rels)$/i.test(path) && entry.size > MAX_XML)
      throw Error("页面结构过大，请简化本页的图形或表格")
    const data = await unpack(file, entry, signal)
    if (cached + data.length < 8 * MB && !path.startsWith("ppt/slides/")) {
      cache.set(path, data)
      cached += data.length
    }
    return data
  }
  const root = await get(pres)
  const rootLinks = links(pres, await get(rels(pres)))
  const list = xml(root).getElementsByTagNameNS("*", "sldIdLst")[0]
  if (!list) fail()
  const slides = Array.from(list.children)
    .filter((el) => el.localName === "sldId")
    .map((el) => {
      const link = rootLinks.get(el.getAttribute("r:id") || el.getAttribute("id") || "")
      if (!link || link.kind !== "slide" || !entries.has(link.path)) fail()
      return link.path
    })
  if (!slides.length || slides.length > 2000) throw Error("请选择 1 至 2000 页的 PPTX 课件")
  // Collect only visual dependencies. Never traverse hyperlinks, notes, audio, video or OLE data.
  const visual = new Set([
    "image",
    "theme",
    "chart",
    "chartStyle",
    "chartColorStyle",
    "diagramData",
    "diagramLayout",
    "diagramQuickStyle",
    "diagramColors",
    "diagramDrawing",
  ])
  async function page(index: number) {
    const content = new Map<string, Uint8Array>()
    let size = 0
    async function include(path: string) {
      const entry = entries.get(path)
      if (!entry) fail()
      size += entry.size
      if (size > MAX_PAGE || content.size > 1000)
        throw Error("第 " + (index + 1) + " 页素材超过单页处理范围，请压缩本页图片")
      const data = await get(path)
      content.set(path, data)
      return data
    }
    async function visit(path: string, depth = 0) {
      if (content.has(path) || !entries.has(path)) return
      if (depth > 10) fail()
      await include(path)
      if (!entries.has(rels(path))) return
      const relBytes = await include(rels(path))
      const children = path === pres ? rootLinks : links(path, relBytes)
      for (const link of children.values()) {
        if (
          visual.has(link.kind) ||
          link.kind === "slideMaster" ||
          (link.kind === "slideLayout" && path === slides[index])
        ) {
          await visit(link.path, depth + 1)
        }
      }
    }
    await visit(pres)
    await visit(slides[index])
    return content
  }
  return { count: slides.length, page }
}
