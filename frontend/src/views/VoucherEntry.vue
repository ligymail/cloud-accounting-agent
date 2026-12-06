<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import { todayStr } from '../utils'

const tenantId = inject('tenantId')
const emit = defineEmits(['done', 'back'])

const accounts = ref([])
const date = ref(todayStr())
const summary = ref('')
const lines = ref([
  { account_code: '1002', direction: 'debit', amount: '', counterparty: '' },
  { account_code: '4001', direction: 'credit', amount: '', counterparty: '' },
])
const submitting = ref(false)
const msg = ref('')

const AUX_CODES = ['1122', '1123', '2202', '2203']

const templates = [
  { name: '注册资金入账', summary: '收到注册资本', lines: [['1002', 'debit'], ['4001', 'credit']] },
  { name: '预付房租', summary: '预付房租', lines: [['1123', 'debit'], ['1002', 'credit']] },
  { name: '购入固定资产', summary: '购入固定资产', lines: [['1601', 'debit'], ['1002', 'credit']] },
  { name: '确认收入(开发票)', summary: '确认主营业务收入', lines: [['1122', 'debit'], ['6001', 'credit'], ['2221', 'credit']] },
  { name: '收到回款', summary: '收到应收账款回款', lines: [['1002', 'debit'], ['1122', 'credit']] },
  { name: '计提工资', summary: '计提本月工资', lines: [['6602', 'debit'], ['2211', 'credit']] },
  { name: '发放工资', summary: '发放工资', lines: [['2211', 'debit'], ['1002', 'credit'], ['2221', 'credit'], ['2241', 'credit']] },
  { name: '缴纳社保', summary: '缴纳社保公积金', lines: [['6602', 'debit'], ['2241', 'debit'], ['1002', 'credit']] },
  { name: '费用报销', summary: '报销费用', lines: [['6602', 'debit'], ['1002', 'credit']] },
  { name: '摊销房租', summary: '摊销本月房租', lines: [['6602', 'debit'], ['1123', 'credit']] },
]

const debitTotal = computed(() =>
  lines.value.filter((l) => l.direction === 'debit').reduce((s, l) => s + Number(l.amount || 0), 0)
)
const creditTotal = computed(() =>
  lines.value.filter((l) => l.direction === 'credit').reduce((s, l) => s + Number(l.amount || 0), 0)
)
const balanced = computed(
  () => debitTotal.value > 0 && Math.abs(debitTotal.value - creditTotal.value) < 0.005
)

function applyTemplate(t) {
  summary.value = t.summary
  lines.value = t.lines.map(([account_code, direction]) => ({ account_code, direction, amount: '', counterparty: '' }))
}

function addLine() {
  lines.value.push({ account_code: '1002', direction: 'debit', amount: '', counterparty: '' })
}

function removeLine(i) {
  if (lines.value.length <= 2) return
  lines.value.splice(i, 1)
}

async function submit() {
  msg.value = ''
  if (!balanced.value) {
    msg.value = '借贷不平衡：借方 ' + debitTotal.value.toFixed(2) + ' ≠ 贷方 ' + creditTotal.value.toFixed(2)
    return
  }
  submitting.value = true
  try {
    const entries = lines.value.map((l) => ({
      account_id: accounts.value.find((a) => a.code === l.account_code)?.id,
      direction: l.direction,
      amount: String(Number(l.amount).toFixed(2)),
      aux: AUX_CODES.includes(l.account_code) && l.counterparty ? { counterparty: l.counterparty } : null,
    }))
    const period = date.value.slice(0, 7)
    const voucher_no = '记-' + date.value.replace(/-/g, '') + '-' + Date.now().toString().slice(-4)
    await api.createVoucher({
      tenant_id: tenantId.value,
      voucher_no,
      period,
      voucher_date: date.value,
      summary: summary.value,
      entries,
    })
    emit('done')
  } catch (e) {
    msg.value = e.message
  } finally {
    submitting.value = false
  }
}

onMounted(async () => {
  try {
    accounts.value = await api.listAccounts(tenantId.value)
  } catch (e) {
    console.error(e)
  }
})
</script>

<template>
  <div style="padding-top: 8px">
    <div class="navbar">
      <div class="back" @click="emit('back')">‹</div>
      <div class="t">记一笔</div>
      <div class="spacer"></div>
      <span class="tag info">凭证录入</span>
    </div>

    <div class="card" style="padding: 14px; margin-bottom: 12px">
      <div class="section-title" style="margin: 0 0 10px">快捷模板</div>
      <div style="display: flex; flex-wrap: wrap; gap: 6px">
        <button v-for="t in templates" :key="t.name" class="qchip" style="border: none" @click="applyTemplate(t)">{{ t.name }}</button>
      </div>
    </div>

    <div class="card" style="padding: 14px">
      <div style="display: flex; gap: 10px; margin-bottom: 12px">
        <div class="field" style="flex: 1; margin: 0">
          <label>日期</label>
          <input v-model="date" type="date" />
        </div>
      </div>
      <div class="field">
        <label>摘要</label>
        <input v-model="summary" placeholder="业务摘要" />
      </div>

      <div class="label" style="font-size: 12px; color: var(--text-2); margin-bottom: 8px">借贷分录</div>
      <div v-for="(l, i) in lines" :key="i" style="margin-bottom: 8px">
        <div style="display: flex; gap: 6px; align-items: center">
          <select v-model="l.account_code" style="flex: 1; min-width: 0">
            <option v-for="a in accounts" :key="a.id" :value="a.code">{{ a.code }} {{ a.name }}</option>
          </select>
          <select v-model="l.direction" style="width: 60px">
            <option value="debit">借</option>
            <option value="credit">贷</option>
          </select>
          <input v-model="l.amount" type="number" step="0.01" placeholder="金额" style="width: 100px" />
          <div class="back" style="width: 30px; height: 30px" @click="removeLine(i)">✕</div>
        </div>
        <input
          v-if="AUX_CODES.includes(l.account_code)"
          v-model="l.counterparty"
          placeholder="往来单位（辅助核算）"
          style="margin-top: 6px"
        />
      </div>
      <button class="btn btn-ghost btn-sm" style="margin-top: 4px" @click="addLine">＋ 加一行</button>

      <div style="display: flex; align-items: center; justify-content: space-between; margin-top: 12px; padding-top: 12px; border-top: 1px solid var(--border)">
        <div class="s">
          借方 <b style="font-family: var(--font-num)">{{ debitTotal.toFixed(2) }}</b>
          <span style="margin: 0 8px">贷方 <b style="font-family: var(--font-num)">{{ creditTotal.toFixed(2) }}</b></span>
        </div>
        <span class="tag" :class="balanced ? 'high' : 'low'">{{ balanced ? '借贷平衡' : '不平衡' }}</span>
      </div>

      <div v-if="msg" class="s" style="color: var(--danger); margin-top: 8px">{{ msg }}</div>

      <button class="btn btn-primary" style="margin-top: 14px" :disabled="submitting || !balanced" @click="submit">
        {{ submitting ? '保存中…' : '保存凭证' }}
      </button>
    </div>
  </div>
</template>
