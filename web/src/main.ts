import { createApp } from "vue"
import { ElMessage } from "element-plus"
import "element-plus/es/components/message/style/css"
import App from "./App.vue"
createApp(App)
  .provide("flash", (message: string, type: string) => ElMessage({ message, type: type as any }))
  .mount("#app")
