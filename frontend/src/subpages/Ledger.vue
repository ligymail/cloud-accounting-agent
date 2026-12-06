<script setup>
import { computed, inject, onMounted, ref, watch } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { fmtNum } from '../utils'

const tenantId = inject('tenantId')
const period = inject('period')
const accounts = ref([])
const vouchers = ref([])
const counterparties = ref([])
const auxRows = ref([])
const code = ref('1002')
const counterparty = ref('')

const AUX_CODES = ['1122', '1123', '2202', '2203']

const account = computed(() => accounts.value.find((a) => a.code === code.value))
const isAux = computed(() => AUX_CODES.includes(code.value))

const opening = computed(() => Number(account.value?.opening_balance || 0))

const rows = computed(() => {
  const out = []
  for (const v of vouchers.value) {
    for (const e of v.entries) {
      if (e.account_code !== code.value) continue
      if (counterparty.value && (e.aux?.counterparty || '') !== counterparty.value) continue
      out.push({ date: v.voucher_date, no: v.voucher_no, summary: v.summary || e.summary || '', debit: e.direction === 'debit' ? e.amount : 0, credit: e.direction === 'credit' ? e.amount : 0 })
    }
  }
  out.sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : 0))
  // 运行余额（期初含科目期初余额）
  const dir = account.value?.direction || 'debit'
  let bal = dir === 'debit' ? opening.value : -opening.value
  return out.map((r) => {
    bal += dir === 'debit' ? r.debit - r.credit : r.credit - r.debit
    return { ...r, balance: bal }
  })
})

const debitTotal = computed(() => rows.value.reduce((s, r) => s + r.debit, 0))
const creditTotal = computed(() => rows.value.reduce((s, r) => s + r.credit, 0))
const ending = computed(() => {
  const dir = account.value?.direction || 'debit'
  const base = dir === 'debit' ? opening.value : -opening.value
  return base + (dir === 'debit' ? debitTotal.value - creditTotal.value : creditTotal.value - debitTotal.value)
})

watch(code, () => {
  if (!AUX_CODES.includes(code.value)) counterparty.value = ''
})

async function loadAux() {
  if (!AUX_CODES.includes(code.value)) {
    auxRows.value = []
    return
  }
  try {
    const res = await api.auxSummary(tenantId.value, period.value)
    auxRows.value = (res.rows || []).filter((r) => r.account_code === code.value)
  } catch (e) {
    console.error(e)
  }
}

watch([code, period], loadAux)

onMounted(async () => {
  try {
    accounts.value = await api.listAccounts(tenantId.value)
    vouchers.value = await api.listVouchers(tenantId.value)
    const res = await api.listCounterparties(tenantId.value)
    counterparties.value = res.items || []
    await loadAux()
  } catch (e) {
    console.error(e)
  }
})
</script>

<template>
  <div>
    <SubHeader title="分户账" />

    <div class="field">
      <label>选择科目</label>
      <select v-model="code">
        <option v-for="a in accounts" :key="a.id" :value="a.code">{{ a.code }} {{ a.name }}</option>
      </select>
    </div>

    <div v-if="isAux" class="field">
      <label>往来单位（辅助核算）</label>
      <select v-model="counterparty">
        <option value="">全部往来单位</option>
        <option v-for="name in counterparties" :key="name" :value="name">{{ name }}</option>
      </select>
    </div>

    <div class="card" style="padding: 8px 14px; margin-bottom: 12px">
      <div class="row-kv"><span>账户</span><span class="v">{{ account?.code }} — {{ account?.name }}</span></div>
      <div class="row-kv"><span>期初余额</span><span class="v">{{ fmtNum(opening) }}</span></div>
      <div class="row-kv"><span>本期借方</span><span class="v">{{ fmtNum(debitTotal) }}</span></div>
      <div class="row-kv"><span>本期贷方</span><span class="v g">{{ fmtNum(creditTotal) }}</span></div>
      <div style="border-top: 1px solid var(--border); margin-top: 6px; padding-top: 10px; display: flex; justify-content: space-between; font-size: 14px; font-weight: 700">
        <span>期末余额</span><span class="v cyan">¥{{ fmtNum(ending) }}</span>
      </div>
    </div>

    <template v-if="isAux && !counterparty">
      <div class="section-title">往来单位余额（{{ period }}）</div>
      <template v-if="auxRows.length">
        <div v-for="r in auxRows" :key="r.counterparty + r.account_code" class="tax-row" style="cursor: pointer" @click="counterparty = r.counterparty">
          <div class="tr-body">
            <div class="tr-t">{{ r.counterparty }}</div>
            <div class="tr-s">本期借 {{ fmtNum(r.debit) }} · 贷 {{ fmtNum(r.credit) }}</div>
          </div>
          <div class="f-amt" style="font-family: var(--font-num)">{{ fmtNum(Math.abs(r.closing)) }}</div>
        </div>
      </template>
      <div v-else class="empty">本期暂无往来单位辅助核算</div>
    </template>

    <div class="section-title">明细账</div>
    <div v-if="rows.length" class="ledger-table">
      <div class="lt-head"><span class="lt-date">日期</span><span class="lt-no">凭证号</span><span class="lt-desc">摘要</span><span class="lt-dr">借方</span><span class="lt-cr">贷方</span><span class="lt-bal">余额</span></div>
      <div class="lt-row" v-for="(r, i) in rows" :key="i">
        <span class="lt-date">{{ r.date.slice(5) }}</span>
        <span class="lt-no">{{ r.no.slice(-4) }}</span>
        <span class="lt-desc">{{ r.summary }}</span>
        <span class="lt-dr">{{ r.debit ? fmtNum(r.debit) : '—' }}</span>
        <span class="lt-cr">{{ r.credit ? fmtNum(r.credit) : '—' }}</span>
        <span class="lt-bal">{{ fmtNum(r.balance) }}</span>
      </div>
    </div>
    <div v-else class="empty">该科目本期无明细</div>
  </div>
</template>
