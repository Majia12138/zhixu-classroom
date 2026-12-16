import { defineConfig } from "vite"
import vue from "@vitejs/plugin-vue"
export default defineConfig({
  base: "/web/",
  plugins: [vue()],
  server: { proxy: { "/api": { target: "http://127.0.0.1:8137", ws: true } } },
})
