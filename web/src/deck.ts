// Check the central directory before allocating a deck in the teacher's browser.
function inspect(buffer: ArrayBuffer) {
  const view = new DataView(buffer)
  const u32 = (i: number) => view.getUint32(i, true)
  const u16 = (i: number) => view.getUint16(i, true)
  const invalid = () => {
    throw Error("无法读取此课件，请用 PowerPoint 或 WPS 另存为未加密的 .pptx")
  }
  let end = buffer.byteLength - 22
  const limit = Math.max(0, end - 65535)
  while (end >= limit && u32(end) !== 0x06054b50) end--
  if (end < limit || u16(end + 10) > 5000) invalid()
  let offset = u32(end + 16),
    size = 0,
    slides = 0
  for (let i = 0; i < u16(end + 10); i++) {
    if (offset + 46 > end || u32(offset) !== 0x02014b50 || u16(offset + 8) & 1) invalid()
    const n = u16(offset + 28)
    if (offset + 46 + n > end) invalid()
    const path = new TextDecoder().decode(new Uint8Array(buffer, offset + 46, n))
    if (/^ppt\/slides\/slide\d+\.xml$/.test(path)) slides++
    size += u32(offset + 24)
    if (size > 120 * 1024 * 1024) throw Error("解压后的课件超过 120 MB，请压缩图片后重试")
    offset += 46 + n + u16(offset + 30) + u16(offset + 32)
  }
  if (!slides) invalid()
  if (slides > 80) throw Error("课件最多 80 页，请拆分后再上传")
}

export async function renderDeck(file: File, progress: (msg: string) => void, active: () => boolean) {
  if (!/\.pptx$/i.test(file.name)) throw Error("请将旧版 .ppt 文件另存为 .pptx 再上传")
  if (file.size > 30 * 1024 * 1024) throw Error("原文件请控制在 30 MB 以内")
  if (!window.DecompressionStream) throw Error("请使用新版 Edge 或 Chrome 浏览器打开课件")
  const data = await file.arrayBuffer()
  inspect(data)
  const { default: Renderer } = await import("pptx-browser")
  const renderer = new Renderer()
  await renderer.load(data)
  const info = renderer.getInfo()
  if (!(info.aspectRatio >= 0.35 && info.aspectRatio <= 4 && info.slideCount >= 1 && info.slideCount <= 80))
    throw Error("课件尺寸或页数异常，请检查并重新保存")
  const canvas = document.createElement("canvas")
  const pages: Blob[] = []
  try {
    for (let i = 0; i < info.slideCount; i++) {
      if (!active()) return []
      progress("正在转换第 " + (i + 1) + " / " + info.slideCount + " 页")
      await renderer.renderSlide(i, canvas, Math.round(1440 * Math.min(1, info.aspectRatio)))
      const blob = await new Promise<Blob>((ok, fail) =>
        canvas.toBlob((b) => (b ? ok(b) : fail(Error("生成预览失败"))), "image/jpeg", 0.88),
      )
      if (blob.size > 2097152) throw Error("第 " + (i + 1) + " 页超过 2 MB，请压缩图片")
      pages.push(blob)
    }
    return pages
  } finally {
    canvas.width = canvas.height = 0
  }
}
