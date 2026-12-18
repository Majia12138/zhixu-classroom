import { createApp } from "vue"
import { ElMessage } from "element-plus"
import "element-plus/es/components/message/style/css"
import App from "./App.vue"
import DeskHeader from "./DeskHeader.vue"
import DeskRoom from "./DeskRoom.vue"
import DeckUpload from "./DeckUpload.vue"
import SlidePage from "./SlidePage.vue"
import "./desktop.css"
import "./studio.css"
import "./finish.css"
import "./classroom.css"
import PathAdvice from "./PathAdvice.vue"

createApp(App)
  .provide("desktop", { DeskHeader, DeskRoom, DeckUpload, SlidePage, PathAdvice })
  .provide("flash", (message: string, type: string) => ElMessage({ message, type: type as any }))
  .mount("#app")
