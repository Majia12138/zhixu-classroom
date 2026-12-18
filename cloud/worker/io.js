import QR from "qrcode/lib/core/qrcode.js"
import { unzipSync, zipSync, strToU8, strFromU8 } from "fflate"
import { check, allow, token } from "./core.js"

export function qr(url) {
  const a = QR.create(url, { errorCorrectionLevel: "M" }).modules,
    side = a.size + 8
  let d = ""
  for (let y = 0; y < a.size; y++)
    for (let x = 0; x < a.size; x++) if (a.get(y, x)) d += "M" + (x + 4) + " " + (y + 4) + "h1v1h-1z"
  return new Response(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ' +
      side +
      " " +
      side +
      '" shape-rendering="crispEdges"><rect width="100%" height="100%" fill="white"/><path d="' +
      d +
      '"/></svg>',
    { headers: { "content-type": "image/svg+xml", "cache-control": "private,no-store" } },
  )
}
export async function upload(g, u, file, bucket) {
  const suffix = file?.name?.toLowerCase().match(/\.[a-z0-9]+$/)?.[0]
  check(
    (u.id === g.teacher ? [".txt", ".pdf", ".mp4", ".docx", ".pptx", ".jpg"] : [".docx", ".pdf"]).includes(
      suffix,
    ),
    "文件类型不受支持",
  )
  check(file.size > 0 && file.size <= 50 * 1024 * 1024, "文件须在 50 MB 以内")
  if (suffix === ".jpg") {
    check(file.size <= 2097152, "课件页面超过 2 MB")
    const bytes = new Uint8Array(await file.arrayBuffer())
    check(
      bytes[0] === 255 &&
        bytes[1] === 216 &&
        bytes[2] === 255 &&
        bytes.at(-2) === 255 &&
        bytes.at(-1) === 217,
      "课件页面格式不正确",
    )
  }
  const name = g.id + "_" + u.id + "_" + token() + suffix
  await bucket.put(name, file.stream())
  return { file: name }
}
export async function download(g, u, name, bucket, request) {
  allow(
    g.resources.some((a) => a.file === name || a.slides?.includes(name)) ||
      g.tasks.some((t) => t.rows.some((r) => r.file === name && (g.teacher === u.id || r.uid === u.id))),
  )
  const file = await bucket.get(name, { range: request.headers })
  check(file, "没有找到附件", 404)
  const h = {
    "cache-control": "private, no-store",
    "x-content-type-options": "nosniff",
    "accept-ranges": "bytes",
    "content-type": name.endsWith(".mp4")
      ? "video/mp4"
      : name.endsWith(".jpg")
        ? "image/jpeg"
        : "application/octet-stream",
  }
  if (!name.endsWith(".mp4") && !name.endsWith(".jpg"))
    h["content-disposition"] = 'attachment; filename="' + name + '"'
  const r = file.range
  if (r && r.offset != null && r.length != null) {
    h["content-range"] = "bytes " + r.offset + "-" + (r.offset + r.length - 1) + "/" + file.size
    h["content-length"] = String(r.length)
    return new Response(file.body, { status: 206, headers: h })
  }
  h["content-length"] = String(file.size)
  return new Response(file.body, { headers: h })
}
const escape = (s) =>
  String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/[\x00-\x08\x0B-\x1F]/g, "")
const decode = (s) =>
  s
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&apos;/g, "'")
    .replace(/&amp;/g, "&")
export function xlsx(rows) {
  const xml = rows
    .map(
      (row) =>
        "<row>" +
        row
          .map((v) =>
            typeof v === "number"
              ? "<c><v>" + v + "</v></c>"
              : '<c t="inlineStr"><is><t>' + escape(v) + "</t></is></c>",
          )
          .join("") +
        "</row>",
    )
    .join("")
  const sch = "http://schemas.openxmlformats.org/",
    ns = sch + "spreadsheetml/2006/main",
    rel = sch + "officeDocument/2006/relationships",
    pack = sch + "package/2006/",
    mime = "application/vnd.openxmlformats-officedocument.spreadsheetml"
  const links = (type, file) =>
    strToU8(
      '<Relationships xmlns="' +
        pack +
        'relationships"><Relationship Id="rId1" Type="' +
        rel +
        "/" +
        type +
        '" Target="' +
        file +
        '"/></Relationships>',
    )
  const bytes = zipSync({
    "[Content_Types].xml": strToU8(
      '<Types xmlns="' +
        pack +
        'content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="' +
        mime +
        '.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="' +
        mime +
        '.worksheet+xml"/></Types>',
    ),
    "_rels/.rels": links("officeDocument", "xl/workbook.xml"),
    "xl/_rels/workbook.xml.rels": links("worksheet", "worksheets/sheet1.xml"),
    "xl/workbook.xml": strToU8(
      '<workbook xmlns="' +
        ns +
        '" xmlns:r="' +
        rel +
        '"><sheets><sheet name="知序课堂" sheetId="1" r:id="rId1"/></sheets></workbook>',
    ),
    "xl/worksheets/sheet1.xml": strToU8(
      '<worksheet xmlns="' + ns + '"><sheetData>' + xml + "</sheetData></worksheet>",
    ),
  })
  return new Response(bytes, {
    headers: {
      "content-type": mime + ".sheet",
      "content-disposition": 'attachment; filename="course.xlsx"',
      "cache-control": "private,no-store",
    },
  })
}
export async function roster(file) {
  check(file?.size <= 2000000, "请上传 2 MB 以内的 XLSX")
  try {
    const files = unzipSync(new Uint8Array(await file.arrayBuffer()), {
      filter: (f) =>
        ["xl/worksheets/sheet1.xml", "xl/sharedStrings.xml"].includes(f.name) && f.originalSize <= 4000000,
    })
    const values = (s) => [...s.matchAll(/<t\b[^>]*>([\s\S]*?)<\/t>/g)].map((m) => decode(m[1])).join("")
    const shared = [
      ...strFromU8(files["xl/sharedStrings.xml"] || new Uint8Array()).matchAll(
        /<si\b[^>]*>([\s\S]*?)<\/si>/g,
      ),
    ].map((m) => values(m[1]))
    const rows = [
      ...strFromU8(files["xl/worksheets/sheet1.xml"]).matchAll(/<row\b[^>]*>([\s\S]*?)<\/row>/g),
    ].map((m) => {
      const row = []
      for (const [, attrs, body] of m[1].matchAll(/<c\b([^>]*)>([\s\S]*?)<\/c>/g)) {
        const col = attrs.match(/\br="([A-Z]+)\d+"/)?.[1],
          i = col ? ["A", "B", "C"].indexOf(col) : row.length
        if (i < 0 || i > 2) continue
        const val = body.match(/<v>([\s\S]*?)<\/v>/)?.[1] ?? values(body)
        row[i] = String(/\bt="s"/.test(attrs) ? (shared[Number(val)] ?? "") : val).trim()
      }
      return row
    })
    check(rows.length <= 501 && rows[0].join(",") === "学号,姓名,班级编号")
    return rows.slice(1)
  } catch {
    check(false, "请上传首行为学号、姓名、班级编号的 XLSX，单次最多 500 人")
  }
}
