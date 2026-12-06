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
const autoMatching = ref(false)
const matchTxn = ref('')
const candidates = ref([])
const matchLoading = ref(false)
const linking = ref('')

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

async function autoMatch() {
  msg.value = ''
  autoMatching.value = true
  try {
    const res = await api.autoMatchBank(tenantId.value, period.value)
    msg.value = `自动匹配 ${res.matched_count} 笔${res.skipped.length ? `，${res.skipped.length} 笔需手工处理` : ''}`
    await load()
  } catch (e) {
    msg.value = e.message
  } finally {
    autoMatching.value = false
  }
}

async function toggleMatch(t) {
  msg.value = ''
  if (matchTxn.value === t.id) {
    matchTxn.value = ''
    candidates.value = []
    return
  }
  matchTxn.value = t.id
  candidates.value = []
  matchLoading.value = true
  try {
    const res = await api.bankMatchCandidates(tenantId.value, t.id)
    candidates.value = res.candidates || []
  } catch (e) {
    msg.value = e.message
  } finally {
    matchLoading.value = false
  }
}

async function match(t, c) {
  msg.value = ''
  linking.value = c.voucher_id
  try {
    await api.matchBankTransaction(tenantId.value, t.id, c.voucher_id)
    msg.value = `已匹配凭证 ${c.voucher_no}`
    matchTxn.value = ''
    candidates.value = []
    await load()
  } catch (e) {
    msg.value = e.message
  } finally {
    linking.value = ''
  }
}

async function unmatch(t) {
  msg.value = ''
  try {
    await api.unmatchBankTransaction(tenantId.value, t.id)
    msg.value = '已取消匹配'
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
      <span class="tag info" style="cursor: pointer; margin-right: 8px" @click="autoMatch">
        {{ autoMatching ? '匹配中…' : '自动匹配' }}
      </span>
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
          <span :style="t.status === 'posted' ? 'color: var(--success)' : t.status === 'matched' ? 'color: var(--cyan)' : 'color: var(--warning)'">
            {{ t.status === 'posted' ? '已入账' : t.status === 'matched' ? '已匹配凭证' : '待对账' }}
          </span>
        </div>
        <div v-if="t.status === 'matched'" style="display: flex; justify-content: space-between; align-items: center; margin-top: 8px">
          <span style="font-size: 12px; color: var(--text-3)">匹配凭证：{{ t.voucher_no || '—' }}</span>
          <span class="tag" style="cursor: pointer" @click="unmatch(t)">取消匹配</span>
        </div>
        <div v-else-if="t.status !== 'posted'" style="display: flex; gap: 8px; margin-top: 10px; align-items: center; flex-wrap: wrap">
          <select v-model="selected[t.id]" style="flex: 1; min-width: 140px">
            <option v-for="a in accounts" :key="a.id" :value="a.code">{{ a.code }} {{ a.name }}</option>
          </select>
          <button class="btn btn-primary btn-sm" :disabled="posting === t.id" @click="post(t)">
            {{ posting === t.id ? '生成中…' : '生成凭证' }}
          </button>
          <button class="btn btn-ghost btn-sm" @click="toggleMatch(t)">
            {{ matchTxn === t.id ? '收起' : '匹配已有凭证' }}
          </button>
        </div>
        <div v-else style="font-size: 12px; color: var(--text-3); margin-top: 6px">
          对账科目：{{ accountName(selected[t.id]) }}
        </div>

        <div v-if="matchTxn === t.id" class="card" style="padding: 10px; margin-top: 8px; background: var(--surface-2)">
          <div v-if="matchLoading" style="font-size: 12px; color: var(--text-3)">正在匹配…</div>
          <template v-else-if="candidates.length">
            <div
              v-for="c in candidates"
              :key="c.voucher_id"
              style="display: flex; justify-content: space-between; align-items: center; padding: 6px 0; border-bottom: 1px solid var(--border)"
            >
              <div>
                <div style="font-size: 12px">{{ c.voucher_no }} · {{ c.summary }}</div>
                <div style="font-size: 11px; color: var(--text-3)">
                  {{ c.voucher_date }} · {{ fmt(c.amount) }} · {{ c.reasons.join('、') }}
                </div>
              </div>
              <button
                class="btn btn-primary btn-sm"
                :disabled="linking === c.voucher_id"
                @click="match(t, c)"
              >
                {{ linking === c.voucher_id ? '匹配中…' : '匹配' }}
              </button>
            </div>
          </template>
          <div v-else style="font-size: 12px; color: var(--text-3)">没有找到金额一致的凭证，可直接生成新凭证</div>
        </div>
      </div>
    </template>
    <div v-else class="empty">本期暂无银行流水</div>
  </div>
</template>
