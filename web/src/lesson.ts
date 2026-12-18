// The text fallback also works in the existing mobile reader.
export const example = {
  id: -1,
  node: "chart",
  title: "折线图与趋势分析",
  body: [
    "折线图与趋势分析\n浑南校区图书馆 · 入馆人数（教学模拟数据）\n08:00,54\n10:00,180\n12:00,123\n14:00,246\n16:00,386\n18:00,265\n20:00,169",
    "用 Matplotlib 绘制趋势图\n\nimport matplotlib.pyplot as plt\n\nhours = [8, 10, 12, 14, 16, 18, 20]\nvisits = [54, 180, 123, 246, 386, 265, 169]\nplt.plot(hours, visits, marker='o')\nplt.show()",
    "从图表中能读出什么？\n\n1. 哪个时刻的入馆人数最多？\n2. 从中午到高峰，入馆人数增加了多少？\n3. 这些数据能说明图书馆有多少空座位吗？为什么？",
  ].join("\n---\n"),
}

export function timeSeries(text: string) {
  const [title, subtitle, ...rows] = text.trim().split("\n")
  if (
    !title ||
    !subtitle ||
    rows.length < 3 ||
    rows.length > 10 ||
    !rows.every((s) => /^([01]\d|2[0-3]):[0-5]\d,\d{1,5}$/.test(s))
  )
    return null
  const samples = rows.map((s) => {
    const [label, number] = s.split(",")
    return { label, value: Number(number), minutes: Number(label.slice(0, 2)) * 60 + Number(label.slice(-2)) }
  })
  if (samples.some((s, i) => i > 0 && s.minutes <= samples[i - 1].minutes)) return null
  const max = Math.max(...samples.map((s) => s.value))
  const step = Math.max(1, Math.ceil(max / 4))
  const magnitude = 10 ** Math.floor(Math.log10(step))
  const tick = Math.ceil(step / magnitude) * magnitude
  const peak = samples.findIndex((s) => s.value === max)
  const span = samples.at(-1)!.minutes - samples[0].minutes
  const points = samples.map((s) => ({
    ...s,
    x: 88 + (740 * (s.minutes - samples[0].minutes)) / span,
    y: 238 - (174 * s.value) / (tick * 4),
  }))
  return { title, subtitle, points, tick, peak }
}
