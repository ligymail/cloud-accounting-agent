<script setup>
import { ref } from 'vue'
import { api } from '../api'

const emit = defineEmits(['authed'])
const mode = ref('login')
const form = ref({ company_name: '', username: '', password: '', name: '' })
const error = ref('')
const loading = ref(false)

async function submit() {
  error.value = ''
  loading.value = true
  try {
    const r =
      mode.value === 'login'
        ? await api.login({ username: form.value.username, password: form.value.password })
        : await api.register(form.value)
    localStorage.setItem('token', r.token)
    localStorage.setItem('tenant_id', r.tenant_id)
    localStorage.setItem('user_name', r.name)
    emit('authed')
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

async function tryDemo() {
  loading.value = true
  error.value = ''
  try {
    const r = await api.bootstrap()
    localStorage.setItem('tenant_id', r.tenant_id)
    localStorage.setItem('token', r.token)
    emit('authed')
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div style="padding: 40px 16px; display: flex; flex-direction: column; min-height: 100%">
    <div style="text-align: center; margin-bottom: 32px">
      <div style="font-size: 34px; font-weight: 800; background: linear-gradient(90deg, var(--blue), var(--cyan)); -webkit-background-clip: text; background-clip: text; color: transparent">云账</div>
      <div style="color: var(--text-2); font-size: 14px; margin-top: 6px">小企业的 AI 好会计</div>
    </div>

    <div style="display: flex; gap: 8px; margin-bottom: 20px">
      <button class="btn" :class="mode === 'login' ? 'btn-primary' : 'btn-ghost'" @click="mode = 'login'">登录</button>
      <button class="btn" :class="mode === 'register' ? 'btn-primary' : 'btn-ghost'" @click="mode = 'register'">注册企业</button>
    </div>

    <div class="card" style="padding: 20px">
      <div v-if="mode === 'register'" class="field">
        <label>企业名称</label>
        <input v-model="form.company_name" placeholder="如：某某科技有限公司" />
      </div>
      <div v-if="mode === 'register'" class="field">
        <label>联系人姓名</label>
        <input v-model="form.name" placeholder="你的姓名" />
      </div>
      <div class="field">
        <label>登录账号</label>
        <input v-model="form.username" placeholder="3-50 位字母数字" />
      </div>
      <div class="field">
        <label>密码</label>
        <input v-model="form.password" type="password" placeholder="至少 6 位" />
      </div>

      <div v-if="error" style="color: var(--danger); font-size: 13px; margin: 8px 0">{{ error }}</div>

      <button class="btn btn-primary" style="margin-top: 16px" :disabled="loading" @click="submit">
        {{ loading ? '处理中…' : mode === 'login' ? '登录' : '注册并创建企业' }}
      </button>
    </div>

    <button class="btn btn-ghost" style="margin-top: 16px" :disabled="loading" @click="tryDemo">
      体验演示数据（无需注册）
    </button>
  </div>
</template>

<style scoped>
.field { margin-bottom: 14px; }
.field label { display: block; font-size: 12px; color: var(--text-2); margin-bottom: 6px; }
.field input {
  width: 100%; background: var(--surface); border: 1px solid var(--border);
  border-radius: 10px; padding: 11px 12px; color: var(--text); font-size: 14px; outline: none;
}
.field input:focus { border-color: var(--cyan); }
</style>
