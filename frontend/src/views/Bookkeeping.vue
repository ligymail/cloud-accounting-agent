<script setup>
import { inject, nextTick, onMounted, ref, watch } from 'vue'
import { api } from '../api'
import VoucherEntry from './VoucherEntry.vue'

const tenantId = inject('tenantId')
const uiMode = inject('uiMode')
const mode = ref('chat')
const autoCount = ref(0)
const messages = ref([
  {
    role: 'agent',
    content_type: 'text',
    content: '我是你的云账会计助手。点下方「记一笔」就能记账，也可以直接问我：这个月赚多少 / 要交多少税 / 有什么风险。',
    payload: null,
  },
])
const input = ref('')
const loading = ref(false)
const importing = ref(false)
const acting = ref(false)
const fileRef = ref(null)
const albumRef = ref(null)
const cameraRef = ref(null)
const attachOpen = ref(false)
const scrollRef = ref(null)
const conversationId = ref(localStorage.getItem('agent_conv_' + tenantId.value) || '')
const evidenceMap = ref({})
const evidenceInput = ref(null)
const evidenceTarget = ref(null)

const SCENES = [
  {
    key: 'receipt',
    icon: '↓',
    label: '收了钱',
    title: '收到客户回款',
    fields: [
      { key: 'party', label: '客户名称', placeholder: '例如：星辰贸易' },
      { key: 'amount', label: '回款金额（元）', type: 'number', placeholder: '例如：10000' },
    ],
    build: (f) => `收到客户${f.party}回款${f.amount}元`,
  },
  {
    key: 'pay',
    icon: '↑',
    label: '付了钱',
    title: '支付一笔支出',
    fields: [
      {
        key: 'use',
        label: '这笔钱花在哪',
        type: 'select',
        options: ['房租', '办公费', '广告费', '差旅报销', '供应商货款'],
      },
      { key: 'amount', label: '金额（元）', type: 'number', placeholder: '例如：5000' },
    ],
    build: (f) => {
      if (f.use === '房租') return `支付房租${f.amount}元，是1个月的房租`
      if (f.use === '差旅报销') return `报销差旅费${f.amount}元`
      if (f.use === '供应商货款') return `支付供应商货款${f.amount}元`
      return `支付${f.use}${f.amount}元`
    },
  },
  {
    key: 'sale',
    icon: '票',
    label: '开票',
    title: '给客户开票',
    fields: [
      { key: 'party', label: '客户名称', placeholder: '例如：中科院' },
      { key: 'amount', label: '开票金额（元）', type: 'number', placeholder: '例如：50000' },
      {
        key: 'paid',
        label: '客户付钱了吗',
        type: 'select',
        options: ['还没付（记欠款）', '已经付了'],
      },
    ],
    build: (f) => `给${f.party}开票${f.amount}元，${f.paid === '已经付了' ? '款已收' : '未收款'}`,
  },
  {
    key: 'invoice',
    icon: '进',
    label: '收票',
    title: '收到供应商发票',
    fields: [
      { key: 'party', label: '供应商名称', placeholder: '例如：云顶科技' },
      { key: 'amount', label: '发票金额（元）', type: 'number', placeholder: '例如：8000' },
      {
        key: 'paid',
        label: '这笔钱付了吗',
        type: 'select',
        options: ['还没付（记欠款）', '已经付了'],
      },
    ],
    build: (f) => `收到${f.party}发票${f.amount}元，${f.paid === '已经付了' ? '已付款' : '未付款'}`,
  },
  {
    key: 'salary',
    icon: '薪',
    label: '发工资',
    title: '发放工资',
    fields: [
      { key: 'amount', label: '应发工资（元）', type: 'number', placeholder: '例如：50000' },
    ],
    build: (f) => `发放工资${f.amount}元`,
  },
  {
    key: 'social',
    icon: '保',
    label: '交社保',
    title: '缴纳社保',
    fields: [
      {
        key: 'amount',
        label: '金额（元，可留空按已计提）',
        type: 'number',
        placeholder: '可留空',
        optional: true,
      },
    ],
    build: (f) => (f.amount ? `缴纳社保${f.amount}元` : '缴纳社保'),
  },
  {
    key: 'tax',
    icon: '税',
    label: '交税',
    title: '缴纳税费',
    fields: [
      { key: 'amount', label: '缴税金额（元）', type: 'number', placeholder: '例如：3000' },
    ],
    build: (f) => `缴纳增值税${f.amount}元`,
  },
]

const sceneOpen = ref(null)
const sceneForm = ref({})

function openScene(scene) {
  const form = {}
  for (const field of scene.fields || []) {
    form[field.key] = field.type === 'select' ? field.options[0] : ''
  }
  sceneForm.value = form
  sceneOpen.value = scene
}

function closeScene() {
  sceneOpen.value = null
}

function submitScene() {
  const scene = sceneOpen.value
  if (!scene) return
  for (const field of scene.fields || []) {
    const value = String(sceneForm.value[field.key] ?? '').trim()
    if (!value) {
      if (field.optional) continue
      sceneForm.value._err = `请填写${field.label}`
      return
    }
    if (field.type === 'number' && !(Number(value) > 0)) {
      sceneForm.value._err = `${field.label}需要大于 0`
      return
    }
  }
  const message = scene.build(sceneForm.value)
  closeScene()
  send(message)
}

function isProfessionalRow(label) {
  return ['分录', '借', '贷', '借方合计', '贷方合计'].includes(label)
}


async function send(text) {
  const msg = text || input.value.trim()
  if (!msg || loading.value) return
  input.value = ''
  messages.value.push({ role: 'user', content_type: 'text', content: msg, payload: null })
  loading.value = true
  try {
    const r = await api.chat({
      tenant_id: tenantId.value,
      message: msg,
      conversation_id: conversationId.value || undefined,
    })
    if (r.conversation_id) {
      conversationId.value = r.conversation_id
      localStorage.setItem('agent_conv_' + tenantId.value, r.conversation_id)
    }
    for (const m of r.messages.filter((x) => x.role === 'agent')) {
      messages.value.push(m)
    }
    try {
      const vs = await api.listVouchers(tenantId.value)
      autoCount.value = vs.filter((v) => v.status === 'confirmed').length
    } catch (_) {
      /* 忽略刷新失败，不影响对话 */
    }
  } catch (e) {
    messages.value.push({ role: 'agent', content_type: 'text', content: '抱歉，出错了：' + e.message, payload: null })
  } finally {
    loading.value = false
    scroll()
  }
}

function pickInvoice() {
  if (importing.value) return
  attachOpen.value = true
}

function pickFile() {
  attachOpen.value = false
  fileRef.value?.click()
}

function pickAlbum() {
  attachOpen.value = false
  albumRef.value?.click()
}

function pickCamera() {
  attachOpen.value = false
  cameraRef.value?.click()
}

async function onInvoiceFile(e) {
  const file = e.target.files?.[0]
  e.target.value = ''
  if (!file || importing.value) return
  messages.value.push({
    role: 'user',
    content_type: 'text',
    content: `导入数电票：${file.name}`,
    payload: null,
  })
  importing.value = true
  scroll()
  try {
    const r = await api.importInvoice(file, conversationId.value)
    if (r.conversation_id) {
      conversationId.value = r.conversation_id
      localStorage.setItem('agent_conv_' + tenantId.value, r.conversation_id)
    }
    for (const m of r.messages || []) messages.value.push(m)
  } catch (err) {
    messages.value.push({
      role: 'agent',
      content_type: 'text',
      content: `导入失败：${err.message}`,
      payload: null,
    })
  } finally {
    importing.value = false
    scroll()
  }
}

async function confirmAction(m, ok) {
  if (acting.value || !m.id) return
  acting.value = true
  const ev = evidenceMap.value[m.id] || { docs: [], reason: '' }
  try {
    const r = await api.confirmAgentAction({
      conversation_id: conversationId.value,
      message_id: m.id,
      confirm: ok,
      document_ids: ok ? ev.docs.map((d) => d.id) : [],
      exception_reason: ok ? ev.reason || undefined : undefined,
    })
    const idx = messages.value.findIndex((x) => x.id === m.id)
    const updated = (r.messages || []).find((x) => x.id === m.id)
    if (idx >= 0 && updated) messages.value[idx] = updated
    for (const x of (r.messages || []).filter((x) => x.id !== m.id)) messages.value.push(x)
    delete evidenceMap.value[m.id]
    try {
      const vs = await api.listVouchers(tenantId.value)
      autoCount.value = vs.filter((v) => v.status === 'confirmed').length
    } catch (_) {
      /* 忽略刷新失败，不影响确认结果 */
    }
  } catch (e) {
    messages.value.push({
      role: 'agent',
      content_type: 'text',
      content: '操作失败：' + e.message,
      payload: null,
    })
  } finally {
    acting.value = false
    scroll()
  }
}

function evState(id) {
  if (!evidenceMap.value[id]) {
    evidenceMap.value[id] = { docs: [], reason: '', uploading: false, error: '' }
  }
  return evidenceMap.value[id]
}

function pickEvidence(m) {
  evidenceTarget.value = m
  evidenceInput.value?.click()
}

async function onEvidenceFile(e) {
  const file = e.target.files?.[0]
  e.target.value = ''
  const m = evidenceTarget.value
  if (!file || !m) return
  const st = evState(m.id)
  st.uploading = true
  st.error = ''
  try {
    const doc = await api.uploadEvidence(file)
    st.docs.push(doc)
  } catch (err) {
    st.error = err.message
  } finally {
    st.uploading = false
  }
}

function markNoEvidence(m) {
  const st = evState(m.id)
  if (!st.reason) st.reason = '暂缺，月底前补'
}

function scroll() {
  nextTick(() => {
    requestAnimationFrame(() => {
      const el = scrollRef.value
      if (el) el.scrollTop = el.scrollHeight
    })
  })
}

watch([() => messages.value.length, loading], scroll, { flush: 'post' })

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
      <button v-if="uiMode === 'pro'" class="btn btn-soft btn-sm" style="margin-left: 6px" @click="mode = 'entry'">＋ 记一笔</button>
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
            <div class="cc-head">
              <span class="tag" :class="m.payload.status === 'pending' ? 'a' : m.payload.status === 'confirmed' ? 'g' : 'r'">
                {{ m.payload.status === 'pending' ? '待确认' : m.payload.status === 'confirmed' ? '已确认' : '已取消' }}
              </span>
              <span class="c-t">{{ m.payload.title }}</span>
            </div>
            <div class="cc-body">
              <div v-if="m.payload.business_impact && m.payload.business_impact.length" class="impact-list">
                <div v-for="(r, j) in m.payload.business_impact" :key="'impact' + j" class="impact-row">
                  <span class="impact-label">{{ r.label }}</span>
                  <span class="impact-value" :class="r.tone">{{ r.value }}</span>
                </div>
              </div>
              <div
                v-for="(r, j) in m.payload.rows || []"
                :key="j"
                v-show="uiMode === 'pro' || !isProfessionalRow(r.label)"
                class="sum-row"
                style="cursor: default"
              >
                <div><div class="sr-t">{{ r.label }}</div><div class="sr-s">{{ r.sub }}</div></div>
              </div>
            </div>
            <details
              v-if="m.payload.vouchers && m.payload.vouchers.length"
              class="cc-vouchers"
              :open="uiMode === 'pro'"
            >
              <summary>查看会计处理（专业）</summary>
              <div v-for="(v, vi) in m.payload.vouchers" :key="vi" class="cc-voucher">
                <div class="ccv-head">
                  <span>{{ vi + 1 }}. {{ v.summary }}</span>
                  <span>{{ v.date }}</span>
                </div>
                <div v-for="(e, ei) in v.entries" :key="ei" class="ccv-row">
                  <span v-if="e.direction === '贷'" class="ccv-indent"></span>
                  <span class="ccv-dir" :class="e.direction === '借' ? 'debit' : 'credit'">{{ e.direction }}</span>
                  <span class="ccv-acc">{{ e.account }}</span>
                  <span class="ccv-amt">¥{{ e.amount }}</span>
                </div>
                <div class="ccv-total">合计 <b>¥{{ v.total }}</b></div>
              </div>
            </details>
            <div v-if="m.payload.status === 'pending'" class="cc-evidence">
              <div class="cc-evidence-title">记账依据</div>
              <div class="cc-evidence-tip">有发票、回单或合同请上传；也可先记，月结前补齐。</div>
              <div v-if="evidenceMap[m.id]?.docs?.length" class="cc-evidence-docs">
                <span v-for="(d, di) in evidenceMap[m.id].docs" :key="di" class="cc-evidence-chip">
                  {{ d.type_label }} · {{ d.filename || '已上传' }}
                </span>
              </div>
              <div class="cc-evidence-actions">
                <button class="btn btn-soft btn-sm" @click="pickEvidence(m)">
                  {{ evidenceMap[m.id]?.uploading ? '上传中…' : '＋ 上传依据' }}
                </button>
                <button class="btn btn-ghost btn-sm" @click="markNoEvidence(m)">暂缺依据</button>
              </div>
              <input
                v-if="evidenceMap[m.id]?.reason"
                v-model="evidenceMap[m.id].reason"
                class="cc-evidence-reason"
                placeholder="说明暂缺原因，例如：供应商月底补票"
              />
              <div v-if="evidenceMap[m.id]?.error" class="cc-evidence-error">{{ evidenceMap[m.id].error }}</div>
            </div>
            <div v-if="m.payload.status === 'pending'" class="cc-actions">
              <div class="btn btn-primary btn-sm" style="flex: 1" @click="confirmAction(m, true)">
                {{ acting ? '处理中…' : '确认记账' }}
              </div>
              <div class="btn btn-ghost btn-sm" style="flex: 1" @click="confirmAction(m, false)">取消</div>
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
      <div v-if="uiMode === 'boss'" class="scene-bar">
        <div class="scene-label">记一笔</div>
        <div class="scene-chips">
          <span v-for="s in SCENES" :key="s.key" class="scene-chip" @click="openScene(s)">
            <i>{{ s.icon }}</i>{{ s.label }}
          </span>
        </div>
      </div>
      <input
        ref="fileRef"
        type="file"
        accept=".xml,.pdf,application/xml,application/pdf"
        style="display: none"
        @change="onInvoiceFile"
      />
      <input
        ref="evidenceInput"
        type="file"
        accept=".png,.jpg,.jpeg,.webp,.pdf,.xml"
        style="display: none"
        @change="onEvidenceFile"
      />
      <input
        ref="albumRef"
        type="file"
        accept="image/*"
        style="display: none"
        @change="onInvoiceFile"
      />
      <input
        ref="cameraRef"
        type="file"
        accept="image/*"
        capture="environment"
        style="display: none"
        @change="onInvoiceFile"
      />
      <div class="inp-wrap">
        <button class="plus-btn" :disabled="importing" @click="pickInvoice">
          {{ importing ? '…' : '＋' }}
        </button>
        <input v-model="input" placeholder="问我任何财务问题…" @keyup.enter="send()" />
        <div class="send" @click="send()">➤</div>
      </div>
    </div>

    <div v-if="sceneOpen" class="sheet-mask" @click.self="closeScene">
      <div class="sheet">
        <div class="sheet-head">
          <div class="sheet-title">{{ sceneOpen.title }}</div>
          <div class="sheet-close" @click="closeScene">✕</div>
        </div>
        <div v-for="f in sceneOpen.fields" :key="f.key" class="field">
          <label>{{ f.label }}</label>
          <select v-if="f.type === 'select'" v-model="sceneForm[f.key]">
            <option v-for="opt in f.options" :key="opt" :value="opt">{{ opt }}</option>
          </select>
          <input
            v-else
            v-model="sceneForm[f.key]"
            :type="f.type === 'number' ? 'number' : 'text'"
            :placeholder="f.placeholder"
          />
        </div>
        <div v-if="sceneForm._err" class="sheet-err">{{ sceneForm._err }}</div>
        <div class="sheet-actions">
          <button class="btn btn-ghost" style="flex: 1" @click="closeScene">取消</button>
          <button class="btn btn-primary" style="flex: 2" @click="submitScene">生成记账确认</button>
        </div>
      </div>
    </div>

    <div v-if="attachOpen" class="sheet-mask" @click.self="attachOpen = false">
      <div class="sheet">
        <div class="sheet-head">
          <div class="sheet-title">导入数电票</div>
          <div class="sheet-close" @click="attachOpen = false">✕</div>
        </div>
        <div class="attach-option" @click="pickFile">
          <span class="attach-ic">文</span>
          <div>
            <div class="attach-t">选择文件</div>
            <div class="attach-s">支持数电票 XML / PDF</div>
          </div>
        </div>
        <div class="attach-option" @click="pickAlbum">
          <span class="attach-ic">相</span>
          <div>
            <div class="attach-t">从相册选择</div>
            <div class="attach-s">支持 JPG / PNG 发票照片</div>
          </div>
        </div>
        <div class="attach-option" @click="pickCamera">
          <span class="attach-ic">拍</span>
          <div>
            <div class="attach-t">拍照上传</div>
            <div class="attach-s">对准发票，保持画面清晰</div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.plus-btn {
  width: 30px;
  height: 30px;
  border-radius: 50%;
  border: 1px solid var(--border-2);
  background: var(--surface-2);
  color: var(--cyan);
  font-size: 18px;
  line-height: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  padding: 0;
  font-family: var(--font);
}
.attach-option {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 4px;
  border-bottom: 1px solid var(--border);
}
.attach-option:last-child {
  border-bottom: none;
}
.attach-ic {
  width: 34px;
  height: 34px;
  border-radius: 10px;
  background: var(--info-bg);
  color: var(--cyan);
  font-size: 12px;
  font-weight: 700;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.attach-t {
  font-size: 14px;
  font-weight: 600;
}
.attach-s {
  font-size: 11.5px;
  color: var(--text-3);
  margin-top: 3px;
}
.scene-bar {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 0 2px 8px;
}
.scene-label {
  font-size: 12px;
  color: var(--text-3);
  flex-shrink: 0;
}
.scene-chips {
  display: flex;
  gap: 6px;
  overflow-x: auto;
  padding-bottom: 2px;
}
.scene-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
  padding: 6px 10px;
  border-radius: 999px;
  background: var(--surface-2);
  border: 1px solid var(--border);
  font-size: 12px;
  color: var(--text);
}
.scene-chip i {
  font-style: normal;
  font-size: 11px;
  color: var(--brand);
  font-weight: 600;
}
.impact-list {
  padding: 4px 0 6px;
}
.impact-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 5px 0;
  font-size: 13px;
}
.impact-label {
  color: var(--text-2);
}
.impact-value {
  font-family: var(--font-num);
  font-weight: 600;
}
.impact-value.good {
  color: var(--success);
}
.impact-value.bad {
  color: var(--danger);
}
.impact-value.neutral {
  color: var(--text);
}
.cc-vouchers > summary {
  cursor: pointer;
  font-size: 12px;
  color: var(--text-3);
  padding: 8px 0 2px;
  list-style: none;
}
.cc-vouchers > summary::-webkit-details-marker {
  display: none;
}
.cc-vouchers > summary::before {
  content: '▸ ';
}
.cc-vouchers[open] > summary::before {
  content: '▾ ';
}
.sheet-mask {
  position: fixed;
  inset: 0;
  background: rgba(2, 6, 16, 0.68);
  backdrop-filter: blur(3px);
  display: flex;
  align-items: flex-end;
  z-index: 50;
}
.sheet {
  width: 100%;
  background: var(--bg-elev);
  border-top: 1px solid var(--border-2);
  border-radius: 16px 16px 0 0;
  padding: 16px 16px 22px;
  box-shadow: 0 -12px 40px rgba(0, 0, 0, 0.45);
}
.sheet-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}
.sheet-title {
  font-size: 16px;
  font-weight: 600;
  color: var(--text);
}
.sheet-close {
  width: 28px;
  height: 28px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--text-3);
}
.sheet .field {
  margin-bottom: 10px;
}
.sheet-err {
  color: var(--danger);
  font-size: 12px;
  margin-bottom: 8px;
}
.sheet-actions {
  display: flex;
  gap: 10px;
  margin-top: 6px;
}
</style>
