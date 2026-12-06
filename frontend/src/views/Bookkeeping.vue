<script setup>
import { inject, nextTick, onMounted, ref } from 'vue'
import { api } from '../api'
import VoucherEntry from './VoucherEntry.vue'

const tenantId = inject('tenantId')
const mode = ref('chat')
const autoCount = ref(0)
const messages = ref([
  {
    role: 'agent',
    content_type: 'text',
    content: '早上好，我是云账 AI 会计助手。可以问我：这个月赚多少 / 要交多少税 / 有什么风险 / 待办有哪些。',
    payload: null,
  },
])
const input = ref('')
const loading = ref(false)
const scrollRef = ref(null)

const chips = ['这个月赚多少', '要交多少税', '有什么风险', '待办有哪些']

async function send(text) {
  const msg = text || input.value.trim()
  if (!msg || loading.value) return
  input.value = ''
  messages.value.push({ role: 'user', content_type: 'text', content: msg, payload: null })
  loading.value = true
  try {
    const r = await api.chat({ tenant_id: tenantId.value, message: msg })
    for (const m of r.messages.filter((x) => x.role === 'agent')) {
      messages.value.push(m)
    }
  } catch (e) {
    messages.value.push({ role: 'agent', content_type: 'text', content: '抱歉，出错了：' + e.message, payload: null })
  } finally {
    loading.value = false
    scroll()
  }
}

function scroll() {
  nextTick(() => {
    if (scrollRef.value) scrollRef.value.scrollTop = scrollRef.value.scrollHeight
  })
}

onMounted(async () => {
  try {
    const vs = await api.listVouchers(tenantId.value)
    autoCount.value = vs.filter((v) => v.status === 'confirmed').length
  } catch (e) {
    console.error(e)
  }
})
</script>

<template>
  <VoucherEntry v-if="mode === 'entry'" @back="mode = 'chat'" @done="mode = 'chat'" />
  <div v-else style="display: flex; flex-direction: column; height: 100%">
    <div class="chat-top">
      <div class="logo">云</div>
      <div style="flex: 1; min-width: 0">
        <div class="co">AI 好会计</div>
        <div class="co-sub"><span class="online-dot"></span>在线 · 已入账 {{ autoCount }} 笔</div>
      </div>
      <div class="credit-pill">A 级</div>
      <button class="btn btn-soft btn-sm" style="margin-left: 6px" @click="mode = 'entry'">＋ 记一笔</button>
    </div>

    <div ref="scrollRef" class="chat-scroll">
      <div class="time-stamp">今天</div>
      <div v-for="(m, i) in messages" :key="i" class="msg-row" :class="m.role">
        <div v-if="m.role === 'agent'" class="agent-avatar">云</div>
        <div class="msg-col">
          <div v-if="m.content" class="bubble" :class="m.role">{{ m.content }}</div>

          <div v-if="m.content_type === 'kpi_card' && m.payload" class="a-card">
            <div class="ac-h"><div class="h-ic" style="background: var(--info-bg); color: var(--info)">▤</div><div class="h-t">{{ m.payload.title }}</div></div>
            <div v-for="(k, j) in m.payload.kpis" :key="j" class="sum-row" style="cursor: default">
              <div style="flex: 1"><div class="sr-t">{{ k.label }}</div></div>
              <div class="f-amt in" style="font-size: 13px">{{ k.value }}</div>
            </div>
          </div>

          <div v-if="m.content_type === 'summary_card' && m.payload" class="a-card">
            <div class="ac-h"><div class="h-ic" style="background: var(--success-bg); color: var(--success)">☰</div><div class="h-t">{{ m.payload.title }}</div></div>
            <div v-for="(r, j) in m.payload.rows" :key="j" class="sum-row" style="cursor: default">
              <div><div class="sr-t">{{ r.label }}</div><div class="sr-s">{{ r.sub }}</div></div>
            </div>
          </div>

          <div v-if="m.content_type === 'confirm_card' && m.payload" class="confirm-card">
            <div class="cc-head"><span class="tag low">低置信度</span><span class="c-t">{{ m.payload.title }}</span></div>
            <div class="cc-body">{{ m.payload.reason }}</div>
            <div class="cc-actions">
              <div class="btn btn-primary btn-sm" style="flex: 1">确认</div>
              <div class="btn btn-ghost btn-sm" style="flex: 1">修改科目</div>
            </div>
          </div>
        </div>
      </div>
      <div v-if="loading" class="msg-row agent">
        <div class="agent-avatar">云</div>
        <div class="msg-col"><div class="bubble agent">思考中…</div></div>
      </div>
    </div>

    <div class="composer">
      <div class="quick-chips">
        <span v-for="c in chips" :key="c" class="qchip" @click="send(c)">{{ c }}</span>
      </div>
      <div class="inp-wrap">
        <input v-model="input" placeholder="问我任何财务问题…" @keyup.enter="send()" />
        <div class="mic">🎤</div>
        <div class="send" @click="send()">➤</div>
      </div>
    </div>
  </div>
</template>
