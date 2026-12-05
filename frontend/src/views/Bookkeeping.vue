<script setup>
import { inject, nextTick, ref } from 'vue'
import { api } from '../api'

const tenantId = inject('tenantId')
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
    nextTick(() => scrollRef.value && (scrollRef.value.scrollTop = scrollRef.value.scrollHeight))
  }
}
</script>

<template>
  <div style="display: flex; flex-direction: column; height: 100%">
    <div class="topbar">
      <div>
        <div class="title">AI 记账</div>
        <div class="sub">对话式记账与查账</div>
      </div>
      <span class="tag info" style="margin-left:auto">在线</span>
    </div>

    <div ref="scrollRef" class="chat" style="flex: 1; overflow-y: auto; padding-bottom: 8px">
      <div v-for="(m, i) in messages" :key="i" class="msg" :class="m.role">
        <div v-if="m.role === 'agent'" class="avatar">云</div>
        <div class="bubble-wrap">
          <div v-if="m.content" class="bubble" :class="m.role">{{ m.content }}</div>

          <!-- KPI 卡 -->
          <div v-if="m.content_type === 'kpi_card' && m.payload" class="card" style="margin-top: 8px">
            <div class="label">{{ m.payload.title }}</div>
            <div v-for="(k, j) in m.payload.kpis" :key="j" class="row">
              <div class="grow"><div class="t">{{ k.label }}</div></div>
              <div class="amt">{{ k.value }}</div>
            </div>
          </div>

          <!-- 摘要卡 -->
          <div v-if="m.content_type === 'summary_card' && m.payload" class="card" style="margin-top: 8px">
            <div class="label">{{ m.payload.title }}</div>
            <div v-for="(r, j) in m.payload.rows" :key="j" class="row">
              <div class="grow">
                <div class="t">{{ r.label }}</div>
                <div class="s">{{ r.sub }}</div>
              </div>
            </div>
          </div>
        </div>
      </div>
      <div v-if="loading" class="msg agent">
        <div class="avatar">云</div>
        <div class="bubble">思考中…</div>
      </div>
    </div>

    <div style="flex-shrink: 0; padding-bottom: 12px">
      <div style="display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 8px">
        <span
          v-for="c in chips"
          :key="c"
          class="tag info"
          style="cursor: pointer; padding: 5px 10px"
          @click="send(c)"
        >{{ c }}</span>
      </div>
      <div class="chat-input">
        <input
          v-model="input"
          placeholder="问我任何账务问题…"
          @keyup.enter="send()"
        />
        <button class="btn btn-primary" style="width: auto; padding: 12px 20px" @click="send()">发送</button>
      </div>
    </div>
  </div>
</template>
