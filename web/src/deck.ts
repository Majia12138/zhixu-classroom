import { openArchive } from "./deckArchive"
export const pagesPerRelease = 300
export const maxDeckMB = 1024

function jpeg(canvas: HTMLCanvasElement, quality: number) {
  return new Promise<Blob>((ok, fail) =>
    canvas.toBlob((b) => (b ? ok(b) : fail(Error("生成预览失败"))), "image/jpeg", quality),
  )
}

export type Deck = Awaited<ReturnType<typeof openDeck>>
export async function openDeck(file: File, signal: AbortSignal) {
  if (!/\.pptx$/i.test(file.name)) throw Error("请将旧版 .ppt 文件另存为 .pptx 再打开")
  if (file.size > maxDeckMB * 1024 ** 2) throw Error("原文件超过 1 GB，请移除内嵌视频或拆分后重试")
  if (!window.DecompressionStream) throw Error("请用新版 Edge 或 Chrome 浏览器打开课件")
  const source = await openArchive(file, signal)
  const [{ default: Renderer }, { ZipWriter }] = await Promise.all([
    import("pptx-browser"),
    import("pptx-browser/zip-writer"),
  ])
  // Feed the renderer a small per-page package via its public API. The manifest still
  // contains the full slide order, so its original position remains the rendering index.
  async function render(index: number) {
    signal.throwIfAborted()
    if (!Number.isInteger(index) || index < 0 || index >= source.count) throw Error("页码无效")
    const parts = await source.page(index)
    const writer = new ZipWriter()
    for (const [path, bytes] of parts) await writer.addBytes(path, bytes, false)
    const renderer = new Renderer()
    const canvas = document.createElement("canvas")
    try {
      signal.throwIfAborted()
      await renderer.load(await writer.finalize())
      const info = renderer.getInfo()
      if (!(info.aspectRatio >= 0.35 && info.aspectRatio <= 4 && info.slideCount === source.count))
        throw Error("课件尺寸或页数异常，请检查并重新保存")
      signal.throwIfAborted()
      await renderer.renderSlide(index, canvas, Math.round(1440 * Math.min(1, info.aspectRatio)))
      for (const quality of [0.88, 0.76, 0.62]) {
        signal.throwIfAborted()
        const blob = await jpeg(canvas, quality)
        if (blob.size <= 2097152) return blob
      }
      throw Error("第 " + (index + 1) + " 页压缩后仍超过 2 MB，请简化本页")
    } finally {
      renderer.destroy()
      canvas.width = canvas.height = 0
    }
  }
  return { count: source.count, render }
}
