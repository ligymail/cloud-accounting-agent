<script setup>
import { computed, onUnmounted, reactive, ref } from 'vue'
import { api } from '../api'

const emit = defineEmits(['authed'])
const mode = ref('login') // login | register | reset
const form = reactive({
  company_name: '',
  name: '',
  phone: '',
  password: '',
  sms_code: '',
  new_password: '',
})
const error = ref('')
const notice = ref('')
const loading = ref(false)
const sending = ref(false)
const countdown = ref(0)
const showPassword = ref(false)
let timer = null

const scene = computed(() => (mode.value === 'register' ? 'register' : 'reset'))
const phoneValid = computed(() => /^1\d{10}$/.test(form.phone))
const title = computed(() => {
  if (mode.value === 'register') return '创建企业账套'
  if (mode.value === 'reset') return '找回密码'
  return '欢迎回来'
})
const subtitle = computed(() => {
  if (mode.value === 'register') return '填写企业信息，立即开始智能记账'
  if (mode.value === 'reset') return '验证手机号后设置新密码'
  return '登录后继续管理你的生意'
})

function startCountdown() {
  countdown.value = 60
  clearInterval(timer)
  timer = setInterval(() => {
    countdown.value -= 1
    if (countdown.value <= 0) clearInterval(timer)
  }, 1000)
}

function switchMode(m) {
  mode.value = m
  error.value = ''
  notice.value = ''
}

async function sendCode() {
  error.value = ''
  notice.value = ''
  if (!phoneValid.value) {
    error.value = '请输入正确的 11 位手机号'
    return
  }
  sending.value = true
  try {
    const r = await api.sendSms({ phone: form.phone, scene: scene.value })
    notice.value = r.mock_code
      ? `验证码已发送（联调模式验证码：${r.mock_code}）`
      : '验证码已发送，请注意查收'
    startCountdown()
  } catch (e) {
    error.value = e.message
  } finally {
    sending.value = false
  }
}

async function submit() {
  error.value = ''
  notice.value = ''
  if (!phoneValid.value) {
    error.value = '请输入正确的 11 位手机号'
    return
  }
  if (mode.value === 'register') {
    if (!form.company_name.trim()) {
      error.value = '请输入企业名称'
      return
    }
    if (!form.name.trim()) {
      error.value = '请输入用户姓名'
      return
    }
  }
  if (mode.value !== 'login' && !form.sms_code.trim()) {
    error.value = '请输入短信验证码'
    return
  }
  const pwd = mode.value === 'reset' ? form.new_password : form.password
  if (!pwd || pwd.length < 6) {
    error.value = '密码至少 6 位'
    return
  }

  loading.value = true
  try {
    if (mode.value === 'login') {
      const r = await api.login({ identifier: form.phone, password: form.password })
      finish(r)
    } else if (mode.value === 'register') {
      const r = await api.register({
        company_name: form.company_name.trim(),
        name: form.name.trim(),
        phone: form.phone,
        sms_code: form.sms_code.trim(),
        password: form.password,
      })
      finish(r)
    } else {
      await api.resetPassword({
        phone: form.phone,
        sms_code: form.sms_code.trim(),
        new_password: form.new_password,
      })
      notice.value = '密码已重置，请使用新密码登录'
      mode.value = 'login'
      form.password = ''
    }
  } catch (e) {
    error.value = e.message
  } finally {
    loading.value = false
  }
}

function finish(r) {
  localStorage.setItem('token', r.token)
  localStorage.setItem('tenant_id', r.tenant_id)
  localStorage.setItem('user_name', r.name)
  localStorage.setItem('user_phone', r.phone || form.phone)
  localStorage.setItem('user_role', r.role || 'owner')
  localStorage.setItem('ui_mode', (r.role || 'owner') === 'accountant' ? 'pro' : 'boss')
  emit('authed')
}

onUnmounted(() => clearInterval(timer))
</script>

<template>
  <div class="login-page">
    <div class="auth-shell">
      <div class="brand">
        <div class="brand-logo">云</div>
        <div>
          <div class="brand-name">云账</div>
          <div class="brand-sub">小企业的 AI 好会计</div>
        </div>
      </div>

      <div class="hero">
        <h1>老板不懂会计，也能把账记明白</h1>
        <p>说句话就能记账，算税、报税、账目体检都交给 AI。</p>
        <div class="hero-tags">
          <span>AI 记账</span><i></i><span>自动算税</span><i></i><span>账目体检</span>
        </div>
      </div>

      <div class="auth-card">
        <div v-if="mode !== 'reset'" class="auth-tabs">
          <button :class="{ active: mode === 'login' }" @click="switchMode('login')">登录</button>
          <button :class="{ active: mode === 'register' }" @click="switchMode('register')">注册企业</button>
        </div>

        <div class="auth-head">
          <div class="auth-title">{{ title }}</div>
          <div class="auth-sub">{{ subtitle }}</div>
        </div>

        <template v-if="mode === 'register'">
          <div class="auth-field">
            <label>企业名称</label>
            <input v-model="form.company_name" placeholder="如：杭州星辰科技有限公司" />
          </div>
          <div class="auth-field">
            <label>你的姓名</label>
            <input v-model="form.name" placeholder="请输入姓名" />
          </div>
        </template>

        <div class="auth-field">
          <label>手机号</label>
          <div class="input-wrap">
            <span class="prefix">+86</span>
            <input
              v-model="form.phone"
              type="tel"
              maxlength="11"
              placeholder="请输入 11 位手机号"
              autocomplete="tel"
            />
          </div>
        </div>

        <div v-if="mode !== 'login'" class="auth-field">
          <label>短信验证码</label>
          <div class="code-row">
            <input v-model="form.sms_code" maxlength="6" placeholder="请输入验证码" autocomplete="one-time-code" />
            <button class="code-btn" :disabled="sending || countdown > 0" @click="sendCode">
              {{ countdown > 0 ? `${countdown}s 后重发` : sending ? '发送中…' : '获取验证码' }}
            </button>
          </div>
        </div>

        <div v-if="mode !== 'reset'" class="auth-field">
          <label>{{ mode === 'register' ? '设置密码' : '密码' }}</label>
          <div class="input-wrap">
            <input
              v-model="form.password"
              :type="showPassword ? 'text' : 'password'"
              placeholder="至少 6 位"
              autocomplete="current-password"
            />
            <span class="eye" @click="showPassword = !showPassword">{{ showPassword ? '隐藏' : '显示' }}</span>
          </div>
        </div>

        <div v-if="mode === 'reset'" class="auth-field">
          <label>新密码</label>
          <div class="input-wrap">
            <input
              v-model="form.new_password"
              :type="showPassword ? 'text' : 'password'"
              placeholder="至少 6 位"
              autocomplete="new-password"
            />
            <span class="eye" @click="showPassword = !showPassword">{{ showPassword ? '隐藏' : '显示' }}</span>
          </div>
        </div>

        <div v-if="error" class="auth-msg error">{{ error }}</div>
        <div v-if="notice" class="auth-msg success">{{ notice }}</div>

        <button class="submit-btn" :disabled="loading" @click="submit">
          {{
            loading
              ? '处理中…'
              : mode === 'login'
                ? '登录'
                : mode === 'register'
                  ? '注册并创建企业'
                  : '重置密码'
          }}
        </button>

        <div class="auth-links">
          <span v-if="mode === 'login'" class="link" @click="switchMode('reset')">忘记密码</span>
          <span v-else-if="mode === 'reset'" class="link" @click="switchMode('login')">返回登录</span>
          <span v-else class="link" @click="switchMode('login')">已有账号，去登录</span>
          <span v-if="mode === 'login'" class="link" @click="switchMode('register')">注册企业</span>
        </div>
      </div>

      <div class="agreement">登录即表示同意《用户协议》和《隐私政策》</div>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  height: 100%;
  overflow-y: auto;
  -webkit-overflow-scrolling: touch;
  padding: 30px 18px 28px;
  display: flex;
  justify-content: center;
  background:
    radial-gradient(680px 420px at 8% -6%, rgba(59, 130, 246, 0.18), transparent 60%),
    radial-gradient(560px 420px at 108% 12%, rgba(34, 211, 238, 0.1), transparent 55%);
}
.auth-shell {
  width: 100%;
  max-width: 430px;
}
.brand {
  display: flex;
  align-items: center;
  gap: 11px;
  margin-bottom: 22px;
}
.brand-logo {
  width: 46px;
  height: 46px;
  border-radius: 14px;
  background: linear-gradient(135deg, #3b82f6, #22d3ee);
  color: #fff;
  font-size: 21px;
  font-weight: 800;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 8px 24px rgba(59, 130, 246, 0.3);
}
.brand-name {
  font-size: 19px;
  font-weight: 700;
  letter-spacing: 0.5px;
}
.brand-sub {
  font-size: 11.5px;
  color: var(--text-3);
  margin-top: 2px;
}
.hero h1 {
  font-size: 24px;
  line-height: 1.4;
  font-weight: 800;
  letter-spacing: 0.2px;
}
.hero p {
  font-size: 13px;
  line-height: 1.65;
  color: var(--text-2);
  margin-top: 8px;
}
.hero-tags {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 12px;
  font-size: 11.5px;
  color: var(--text-3);
}
.hero-tags i {
  width: 3px;
  height: 3px;
  border-radius: 50%;
  background: var(--text-3);
  opacity: 0.6;
}
.auth-card {
  background: var(--bg-elev);
  border: 1px solid rgba(160, 185, 235, 0.18);
  border-radius: 18px;
  padding: 18px 16px;
  margin-top: 30px;
  box-shadow: 0 18px 44px rgba(0, 0, 0, 0.38);
}
.auth-tabs {
  display: flex;
  gap: 4px;
  background: rgba(148, 163, 184, 0.1);
  border-radius: 11px;
  padding: 3px;
  margin-bottom: 16px;
}
.auth-tabs button {
  flex: 1;
  border: none;
  background: transparent;
  color: var(--text-3);
  font-size: 13px;
  font-weight: 600;
  padding: 8px 0;
  border-radius: 9px;
  font-family: var(--font);
}
.auth-tabs button.active {
  background: var(--bg-elev);
  color: var(--text);
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.2);
}
.auth-head {
  margin-bottom: 14px;
}
.auth-title {
  font-size: 17px;
  font-weight: 700;
}
.auth-sub {
  font-size: 12px;
  color: var(--text-3);
  margin-top: 4px;
}
.auth-field {
  margin-bottom: 12px;
}
.auth-field label {
  display: block;
  font-size: 12px;
  color: var(--text-2);
  margin-bottom: 6px;
}
.auth-field input {
  width: 100%;
  height: 44px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 11px;
  padding: 0 12px;
  color: var(--text);
  font-size: 14px;
  outline: none;
  font-family: var(--font);
}
.auth-field input:focus {
  border-color: var(--cyan);
}
.input-wrap {
  display: flex;
  align-items: center;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 11px;
  padding: 0 12px;
}
.input-wrap:focus-within {
  border-color: var(--cyan);
}
.input-wrap input {
  flex: 1;
  border: none;
  background: transparent;
  padding: 0;
}
.prefix {
  font-size: 13px;
  color: var(--text-3);
  padding-right: 9px;
  margin-right: 9px;
  border-right: 1px solid var(--border);
  flex-shrink: 0;
}
.eye {
  font-size: 12px;
  color: var(--text-3);
  flex-shrink: 0;
  padding-left: 8px;
}
.code-row {
  display: flex;
  gap: 8px;
}
.code-row input {
  flex: 1;
  min-width: 0;
}
.code-btn {
  border: 1px solid var(--border-2);
  background: var(--surface-2);
  color: var(--cyan);
  font-size: 12px;
  font-weight: 600;
  border-radius: 11px;
  padding: 0 12px;
  white-space: nowrap;
  font-family: var(--font);
}
.code-btn:disabled {
  color: var(--text-3);
}
.auth-msg {
  font-size: 12.5px;
  line-height: 1.55;
  margin: 2px 0 10px;
}
.auth-msg.error {
  color: var(--danger);
}
.auth-msg.success {
  color: var(--success);
}
.submit-btn {
  width: 100%;
  height: 46px;
  border: none;
  border-radius: 12px;
  background: linear-gradient(135deg, #3b82f6, #22d3ee);
  color: #fff;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.5px;
  margin-top: 4px;
  font-family: var(--font);
  box-shadow: 0 8px 22px rgba(59, 130, 246, 0.28);
}
.submit-btn:disabled {
  opacity: 0.65;
}
.auth-links {
  display: flex;
  justify-content: space-between;
  margin-top: 14px;
}
.link {
  font-size: 12px;
  color: var(--cyan);
}
.agreement {
  text-align: center;
  font-size: 10.5px;
  color: var(--text-3);
  margin-top: 16px;
  line-height: 1.6;
}
</style>
