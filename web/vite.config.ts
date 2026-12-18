import { defineConfig } from "vite"
import vue from "@vitejs/plugin-vue"
export default defineConfig({
  base: "/web/",
  // Don't query an external font service when a classroom PC lacks an Office font.
  optimizeDeps: { exclude: ["pptx-browser"] },
  plugins: [
    vue(),
    {
      name: "desktop-local-pptx-fonts",
      enforce: "pre",
      transform(source, id) {
        if (!id.replaceAll("\\", "/").endsWith("/pptx-browser/src/index.js")) return
        const call = "await loadGoogleFontsFor(usedFonts, this.themeData);"
        if (!source.includes(call)) this.error("Check pptx-browser font loading after library update")
        return source.replaceAll(call, "")
      },
    },
  ],
  server: { proxy: { "/api": { target: "http://127.0.0.1:8137", ws: true } } },
})
