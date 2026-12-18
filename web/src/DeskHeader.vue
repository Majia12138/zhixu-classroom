<script setup lang="ts">
import { inject, computed } from "vue"
import { ChevronDown, Bell, Smartphone, WifiOff, GraduationCap } from "lucide-vue-next"
const { me, teacher, d, view, modal, nav, unread, cls, cap, online, cid, go, time } = inject<any>("course")
const room = computed(() => view.value === "互动课堂")
const elapsed = computed(() => {
  const n = Math.max(0, Math.floor(time.value - (d.value?.live?.opened || time.value)))
  return [Math.floor(n / 3600), Math.floor(n / 60) % 60, n % 60]
    .map((v) => String(v).padStart(2, "0"))
    .join(":")
})
</script>
<template>
  <div class="topbar">
    <div class="bar-content">
      <button class="brand" @click="go(nav[0][0])"><span class="seal"></span>知序课堂</button>
      <nav aria-label="主导航">
        <button
          v-for="[page] in nav"
          :key="page"
          :class="{ active: page === view }"
          :aria-current="page === view ? 'page' : undefined"
          @click="go(page)"
        >
          {{ page === "首页" ? (teacher ? "教学首页" : "学习首页") : page }}
          <b v-if="page === '答疑讨论' && unread">{{ unread > 99 ? "99+" : unread }}</b>
          <i v-if="page === '互动课堂' && d?.live && !room"></i>
        </button>
      </nav>
      <div class="account">
        <span v-if="cid && !online" class="warn" title="正在重新连接"><WifiOff /></span>
        <button
          v-if="cap.mobileUrl"
          class="icon"
          title="手机访问"
          aria-label="手机访问"
          @click="modal = '手机访问'"
        >
          <Smartphone />
        </button>
        <button
          v-if="d"
          class="icon inbox-bell"
          aria-label="站内通知"
          title="站内通知"
          @click="modal = '站内通知'"
        >
          <Bell /><b v-if="d.unread">{{ d.unread > 99 ? "99+" : d.unread }}</b>
        </button>
        <button class="user" title="个人中心" @click="modal = '个人中心'">
          <span class="avatar" :class="{ instructor: teacher }">{{ me.name[0] }}</span
          ><span class="ellipsis">{{ me.name }}</span
          ><ChevronDown />
        </button>
      </div>
    </div>
  </div>
  <div class="desk-context" v-if="me.role !== 'admin'">
    <div v-if="room" class="campus-banner">
      <button @click="modal = '我的班级'">
        东北大学 · 浑南校区 <span>/</span> {{ cls?.name || "选择班级" }} <ChevronDown />
      </button>
      <div class="inline">
        <h1>Python 编程与数据分析基础</h1>
        <span v-if="d?.live" class="broadcast"
          ><i /> 上课中 <time>{{ elapsed }}</time></span
        >
      </div>
    </div>
    <div v-else class="course-line">
      <button class="class-toggle" @click="modal = '我的班级'">
        <GraduationCap />{{ cls?.name || "我的班级" }}<ChevronDown />
      </button>
      <span class="ellipsis">Python 编程与数据分析基础</span><small>{{ cls?.term }}</small>
      <div class="grow" />
      <button v-if="d?.live" class="link" @click="go('互动课堂')">
        <i class="pulse" />进入课堂 {{ elapsed }}
      </button>
      <small v-else>东北大学 · 浑南校区</small>
    </div>
  </div>
</template>
