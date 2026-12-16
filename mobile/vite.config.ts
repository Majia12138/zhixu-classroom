import { defineConfig } from "vite"
import uni from "@dcloudio/vite-plugin-uni"
export default defineConfig({
  plugins: [uni()],
  resolve: { dedupe: ["vue"] },
  server: { fs: { allow: [".."] } },
})
