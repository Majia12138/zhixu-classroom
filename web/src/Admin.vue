<script setup lang="ts">
import { NativeField } from "./Native"
import { ref, inject, onMounted } from "vue"
import { api, root } from "./api"
const { run, flash } = inject<any>("course")
const data = ref<any>(),
  search = ref(""),
  form = ref<any>({ role: "student", term: "2026 秋季" }),
  msg = ref(""),
  person = ref<any>(),
  phone = ref(""),
  proof = ref("")
async function refresh() {
  data.value = await api("/admin")
}
onMounted(() => run(refresh))
function save(url: string, p: any = {}, method = "POST") {
  run(async () => {
    const r = await api("/admin/" + url, p, method)
    msg.value = r.code
      ? "一次性凭证（仅显示一次） " + r.code
      : r.invite
        ? "邀请码 " + r.invite
        : r.results
          ? r.results.join("\n")
          : "已更新"
    person.value = null
    await refresh()
    flash("操作成功", "success")
    window.scrollTo(0, 0)
  })
}
function upload(e: any) {
  const f = e.target.files[0]
  if (f) {
    const fd = new FormData()
    fd.append("file", f)
    save("roster", fd)
    e.target.value = ""
  }
}
function editAccount(user: any) {
  person.value = user
  phone.value = ""
  proof.value = ""
}
</script>
<template>
  <div class="page-title">
    <h1>教务管理</h1>
    <a class="soft" :href="root + '/export/0'">导出学生名单</a>
  </div>
  <div class="stack" v-if="data">
    <pre v-if="msg" class="paper">{{ msg }}</pre>
    <section class="card stack">
      <h2>新增账号或教学班</h2>
      <div class="fields">
        <select v-model="form.role">
          <option value="student">学生</option>
          <option value="teacher">教师</option>
          <option value="class">教学班</option></select
        ><input v-model="form.name" placeholder="姓名或班级名称" />
        <template v-if="form.role === 'class'"
          ><input v-model="form.term" placeholder="学期" /><select v-model="form.teacher">
            <option v-for="u in data.users.filter((x: any) => x.role === 'teacher')" :value="u.id">
              {{ u.name }}
            </option>
          </select></template
        >
        <template v-else
          ><input v-model="form.number" placeholder="学号或教职工号" /><select
            v-if="form.role === 'student'"
            v-model="form.cid"
          >
            <option v-for="c in data.classes" :value="c.id">
              {{ c.id }} · {{ c.name }} · {{ c.invite }}
            </option>
          </select></template
        >
      </div>
      <button class="btn" @click="save('add', form)">确认添加</button
      ><label
        >批量导入 XLSX · 学号、姓名、班级编号<NativeField type="file" accept=".xlsx" @change="upload"
      /></label>
    </section>
    <section class="card stack">
      <h2>账号名单</h2>
      <input placeholder="搜索姓名、学号" v-model="search" />
      <div
        v-for="u in data.users.filter((x: any) => x.role !== 'admin' && (x.name + x.number).includes(search))"
        class="student-row"
      >
        <strong>{{ u.name }}</strong><span>{{ u.number }}</span
        ><small class="grow">{{ u.phone || "未绑定" }}</small
        ><button v-if="u.role === 'student'" class="link" @click="editAccount(u)">管理手机</button
        ><button class="soft" @click="save('users/' + u.id + '/reset-code')">
          {{ u.activated ? "发重置码" : "发激活码" }}</button
        ><button class="link" @click="save('users/' + u.id + '/toggle')">
          {{ u.active ? "停用" : "启用" }}
        </button>
      </div>
    </section>
    <div class="veil" v-if="person">
      <div class="dialog stack">
        <h2>{{ person.name }} · 绑定管理</h2>
        <p>核验学生身份和号码归属后再办理。留空并确认将解绑原号码。</p>
        <input v-model="phone" placeholder="新手机号" /><input v-model="proof" placeholder="核验记录编号" />
        <div class="actions">
          <button class="soft" @click="person = null">取消</button
          ><button
            class="btn"
            @click="save('users/' + person.id + '/phone', { phone: phone || null, proofId: proof }, 'PUT')"
          >
            {{ phone ? "确认绑定" : "确认解绑" }}
          </button>
        </div>
      </div>
    </div>
  </div>
</template>
