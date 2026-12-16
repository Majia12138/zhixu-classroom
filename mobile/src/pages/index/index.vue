<script setup lang="ts">
import { provide } from "vue"

import Course from "../../../../web/src/App.vue"
provide("flash", (title: string) => uni.showToast({ title, icon: "none", duration: 2200 }))
</script>
<template>
  <view><Course mobile /></view>
</template>
