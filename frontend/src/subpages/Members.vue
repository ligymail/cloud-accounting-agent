<script setup>
import { inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'

const tenantId = inject('tenantId')
const users = ref([])
const showForm = ref(false)
const msg = ref('')
const saving = ref(false)
const form = ref({ name: '', phone: '', password: '', role: 'accountant' })

async function load() {
  users.value = await api.listUsers(tenantId.value)
}

async function submit() {
  msg.value = ''
  if (!form.value.name || !form.value.phone || form.value.password.length < 6) {
    msg.value = '请填写姓名、手机号，密码至少 6 位'
    return
  }
  saving.value = true
  try {
    await api.createUser(tenantId.value, { ...form.value })
    form.value = { name: '', phone: '', password: '', role: 'accountant' }
    showForm.value = false
    await load()
  } catch (e) {
    msg.value = e.message
  } finally {
    saving.value = false
  }
}

async function changeRole(u, role) {
  msg.value = ''
  try {
    await api.updateUser(tenantId.value, u.id, { role })
    await load()
  } catch (e) {
    msg.value = e.message
    await load()
  }
}

onMounted(load)
</script>

<template>
  <div>
    <SubHeader title="操作员与权限">
      <span class="tag info" style="cursor: pointer" @click="showForm = !showForm">＋ 新增操作员</span>
    </SubHeader>

    <div class="card" style="padding: 10px 14px; margin-bottom: 12px; color: var(--text-3); font-size: 12px; line-height: 1.6">
      管理员：全部权限；会计：记账、审核、结账、附件；员工：仅查看。
    </div>

    <div v-if="showForm" class="card" style="padding: 14px; margin-bottom: 12px">
      <div class="field"><label>姓名</label><input v-model="form.name" placeholder="操作员姓名" /></div>
      <div class="field"><label>手机号（登录账号）</label><input v-model="form.phone" maxlength="11" placeholder="手机号" /></div>
      <div class="field"><label>初始密码</label><input v-model="form.password" type="password" placeholder="至少 6 位" /></div>
      <div class="field">
        <label>角色</label>
        <select v-model="form.role">
          <option value="accountant">会计</option>
          <option value="employee">员工</option>
        </select>
      </div>
      <div v-if="msg" class="s" style="color: var(--danger); margin: 8px 0">{{ msg }}</div>
      <button class="btn btn-primary" :disabled="saving" @click="submit">{{ saving ? '保存中…' : '保存操作员' }}</button>
    </div>

    <div v-if="msg && !showForm" class="card" style="padding: 10px 14px; margin-bottom: 12px; color: var(--danger); font-size: 13px">{{ msg }}</div>

    <template v-if="users.length">
      <div v-for="u in users" :key="u.id" class="card" style="padding: 12px 14px; margin-bottom: 8px; display: flex; align-items: center; justify-content: space-between">
        <div>
          <div style="font-size: 14px; font-weight: 600">{{ u.name }}</div>
          <div style="font-size: 12px; color: var(--text-3)">{{ u.phone || '—' }}</div>
        </div>
        <span v-if="u.role === 'owner'" class="tag high">{{ u.role_label }}</span>
        <select v-else :value="u.role" style="width: 96px" @change="changeRole(u, $event.target.value)">
          <option value="accountant">会计</option>
          <option value="employee">员工</option>
        </select>
      </div>
    </template>
    <div v-else class="empty">暂无操作员</div>
  </div>
</template>
