<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { fmt, todayStr } from '../utils'

const tenantId = inject('tenantId')
const period = inject('period')

const txns = ref([])
const accounts = ref([])
const selected = ref({})
const msg = ref('')
const loading = ref(false)
const posting = ref('')
const showForm = ref(false)
const form = ref({ trans_date: todayStr(), direction: 'income', amount: '', counterparty: '', summary: '' })

const accountName = (code) => {
  const a = accounts.value.find((x) => x.code === code)
  return a ? `${a.code} ${a.name}` : code
}

const pendingCount = computed(() => txns.value.filter((t) => t.status !== 'posted').length)

function defaultAccount(t) {
  return t.direction === 'income' ? '1122' : '6602'
}

async function load() {
  loading.value = true
  try {
    const [list, accs] = await Promise.all([
      api.listTransactions(tenantId.value, period.value),
      api.listAccounts(tenantId.value),
    ])
    txns.value = list
    accounts.value = accs
    const next = {}
    for (const t of list) next[t.id] = selected.value[t.id] || defaultAccount(t)
    selected.value = next
  } catch (e) {
    console.error(e)
  } finally {
    loading.value = false
  }
}

async function post(t) {
  msg.value = ''
  posting.value = t.id
  try {
    const res = await api.postBankTransaction(tenantId.value, t.id, {
      account_code: selected.value[t.id],
      counterparty: t.counterparty || '',
    })
    msg.value = `已生成凭证 ${res.voucher_no}`
    await load()
  } catch (e) {
    msg.value = e.message
  } finally {
    posting.value = ''
  }
}

async function submit() {
  msg.value = ''
  if (!form.value.amount || Number(form.value.amount) <= 0) {
    msg.value = '请填写有效金额'
    return
  }
  try {
    await api.createBankTransaction(tenantId.value, {
      trans_date: form.value.trans_date,
      direction: form.value.direction,
      amount: Number(form.value.amount).toFixed(2),
      counterparty: form.value.counterparty,
      summary: form.value.summary,
    })
    form.value = { trans_date: todayStr(), direction: 'income', amount: '', counterparty: '', summary: '' }
    showForm.value = false
    await load()
  } catch (e) {
    msg.value = e.message
  }
}

onMounted(load)
</script>

<template>
  <div>
    <SubHeader title="银行对账">
      <span class="tag info" style="cursor: pointer" @click="showForm = !showForm">＋ 录入流水</span>
    </SubHeader>

    <div class="card" style="padding: 8px 14px; margin-bottom: 12px">
      <div class="row-kv"><span>待处理流水</span><span class="v">{{ pendingCount }} 笔</span></div>
      <div class="row-kv"><span>期间</span><span class="v">{{ period }}</span></div>
    </div>

    <div v-if="msg" class="card" style="padding: 10px 14px; margin-bottom: 12px; color: var(--cyan); font-size: 13px">{{ msg }}</div>

    <div v-if="showForm" class="card" style="padding: 14px; margin-bottom: 14px">
      <div class="field"><label>日期</label><input v-model="form.trans_date" type="date" /></div>
      <div class="field">
        <label>收支方向</label>
        <select v-model="form.direction">
          <option value="income">收入</option>
          <option value="expense">支出</option>
        </select>
      </div>
      <div class="field"><label>金额</label><input v-model="form.amount" type="number" step="0.01" placeholder="流水金额" /></div>
      <div class="field"><label>对方单位</label><input v-model="form.counterparty" placeholder="如 某某客户" /></div>
      <div class="field"><label>摘要</label><input v-model="form.summary" placeholder="如 货款、服务费" /></div>
      <button class="btn btn-primary" @click="submit">保存流水</button>
    </div>

    <div class="section-title">待对账流水</div>
    <div v-if="loading" class="empty">加载中…</div>
    <template v-else-if="txns.length">
      <div v-for="t in txns" :key="t.id" class="card" style="padding: 12px 14px; margin-bottom: 10px">
        <div style="display: flex; justify-content: space-between; align-items: baseline">
          <div style="font-size: 14px; font-weight: 600">
            {{ t.counterparty || t.summary || '银行流水' }}
          </div>
          <div class="f-amt" :class="t.direction === 'income' ? 'in' : ''" style="font-family: var(--font-num)">
            {{ t.direction === 'income' ? '+' : '-' }}{{ fmt(t.amount) }}
          </div>
        </div>
        <div style="font-size: 12px; color: var(--text-3); margin-top: 4px">
          {{ t.trans_date }} · {{ t.summary || '无摘要' }} ·
          <span :style="t.status === 'posted' ? 'color: var(--success)' : 'color: var(--warning)'">
            {{ t.status === 'posted' ? '已入账' : '待对账' }}
          </span>
        </div>
        <div v-if="t.status !== 'posted'" style="display: flex; gap: 8px; margin-top: 10px; align-items: center">
          <select v-model="selected[t.id]" style="flex: 1">
            <option v-for="a in accounts" :key="a.id" :value="a.code">{{ a.code }} {{ a.name }}</option>
          </select>
          <button class="btn btn-primary btn-sm" :disabled="posting === t.id" @click="post(t)">
            {{ posting === t.id ? '生成中…' : '生成凭证' }}
          </button>
        </div>
        <div v-else style="font-size: 12px; color: var(--text-3); margin-top: 6px">
          对账科目：{{ accountName(selected[t.id]) }}
        </div>
      </div>
    </template>
    <div v-else class="empty">本期暂无银行流水</div>
  </div>
</template>
