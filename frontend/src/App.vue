<script setup>
import { computed, provide, ref, watch } from 'vue'
import { currentPeriod } from './utils'
import Home from './views/Home.vue'
import Bookkeeping from './views/Bookkeeping.vue'
import Flow from './views/Flow.vue'
import Report from './views/Report.vue'
import Tax from './views/Tax.vue'
import Mine from './views/Mine.vue'
import Login from './views/Login.vue'

import Risk from './subpages/Risk.vue'
import Payroll from './subpages/Payroll.vue'
import KnowledgeBase from './subpages/KnowledgeBase.vue'
import Ledger from './subpages/Ledger.vue'
import Receivable from './subpages/Receivable.vue'
import Invoice from './subpages/Invoice.vue'
import CloseMonth from './subpages/CloseMonth.vue'
import Annual from './subpages/Annual.vue'
import EmpExpense from './subpages/EmpExpense.vue'
import Accounts from './subpages/Accounts.vue'
import Periods from './subpages/Periods.vue'
import VoucherDetail from './subpages/VoucherDetail.vue'
import FixedAssets from './subpages/FixedAssets.vue'
import CompanyProfile from './subpages/CompanyProfile.vue'
import AccountBalance from './subpages/AccountBalance.vue'
import AuditLog from './subpages/AuditLog.vue'
import Members from './subpages/Members.vue'
import BankRecon from './subpages/BankRecon.vue'
import Review from './subpages/Review.vue'

const tabs = [
  {
    key: 'home', label: '首页', comp: Home,
    ico: 'M3 11l9-8 9 8M5 10v10h14V10M9 20v-6h6v6',
  },
  {
    key: 'book', label: '记账', comp: Bookkeeping,
    ico: 'M21 12a8 8 0 01-8 8H5l-2 2V12a8 8 0 018-8z',
  },
  {
    key: 'flow', label: '流水', comp: Flow,
    ico: 'M4 6h16M4 12h16M4 18h10',
  },
  {
    key: 'report', label: '报表', comp: Report,
    ico: 'M3 3v18h18M7 12h3v6H7zM12 8h3v10h-3zM17 5h3v13h-3z',
  },
  {
    key: 'tax', label: '税务', comp: Tax,
    ico: 'M12 3l7 3v5c0 5-3.5 8.5-7 10-3.5-1.5-7-5-7-10V6zM9 12l2 2 4-4',
  },
  {
    key: 'mine', label: '我的', comp: Mine,
    ico: 'M12 8a4 4 0 100-8 4 4 0 000 8zM4 21c0-4 4-6 8-6s8 2 8 6',
  },
]

const subpages = {
  risk: Risk,
  payroll: Payroll,
  kb: KnowledgeBase,
  ledger: Ledger,
  receivable: Receivable,
  invoice: Invoice,
  close: CloseMonth,
  annual: Annual,
  'emp-expense': EmpExpense,
  accounts: Accounts,
  periods: Periods,
  voucher: VoucherDetail,
  assets: FixedAssets,
  company: CompanyProfile,
  balances: AccountBalance,
  logs: AuditLog,
  members: Members,
  bankrecon: BankRecon,
  review: Review,
}

const current = ref('home')
const sub = ref(null)
const subPayload = ref(null)
const tenantId = ref(localStorage.getItem('tenant_id') || '')
const authed = ref(!!(localStorage.getItem('token') || localStorage.getItem('tenant_id')))
const period = ref(localStorage.getItem('period_' + tenantId.value) || currentPeriod())
const uiMode = ref(localStorage.getItem('ui_mode') || 'boss')

const PRO_SUBPAGES = ['accounts', 'balances', 'ledger', 'periods', 'close', 'annual']

function setUiMode(mode) {
  uiMode.value = mode === 'pro' ? 'pro' : 'boss'
  localStorage.setItem('ui_mode', uiMode.value)
}

function closeSub() {
  sub.value = null
  subPayload.value = null
}

function setPeriod(p) {
  if (!p) return
  period.value = p
  localStorage.setItem('period_' + tenantId.value, p)
}

provide('tenantId', tenantId)
provide('period', period)
provide('setPeriod', setPeriod)
provide('logout', logout)
provide('openSub', (key, payload = null) => { sub.value = key; subPayload.value = payload })
provide('closeSub', closeSub)
provide('goTab', (key) => { current.value = key; sub.value = null })
provide('subPayload', subPayload)
provide('uiMode', uiMode)
provide('setUiMode', setUiMode)

watch(tenantId, (tid) => {
  period.value = localStorage.getItem('period_' + tid) || currentPeriod()
})

function onAuthed() {
  tenantId.value = localStorage.getItem('tenant_id') || ''
  authed.value = true
  current.value = 'home'
}

function logout() {
  localStorage.removeItem('token')
  localStorage.removeItem('tenant_id')
  localStorage.removeItem('user_name')
  localStorage.removeItem('user_role')
  localStorage.removeItem('ui_mode')
  tenantId.value = ''
  authed.value = false
  current.value = 'home'
  sub.value = null
  uiMode.value = 'boss'
}

const currentComp = computed(() => tabs.find((t) => t.key === current.value)?.comp)
const subComp = computed(() => (sub.value ? subpages[sub.value] : null))
const subBlocked = computed(
  () => uiMode.value === 'boss' && !!sub.value && PRO_SUBPAGES.includes(sub.value)
)
const tabList = computed(() =>
  tabs.map((t) => (t.key === 'book' && uiMode.value === 'boss' ? { ...t, label: '记一笔' } : t))
)
</script>

<template>
  <div class="app">
    <Login v-if="!authed" @authed="onAuthed" />

    <template v-else>
      <div class="content">
        <KeepAlive include="Bookkeeping">
          <component :is="currentComp" />
        </KeepAlive>
      </div>

      <div class="tabbar">
        <button
          v-for="t in tabList"
          :key="t.key"
          class="tab"
          :class="{ active: current === t.key }"
          @click="current = t.key"
        >
          <svg class="icon" viewBox="0 0 24 24"><path :d="t.ico" /></svg>
          <span>{{ t.label }}</span>
        </button>
      </div>

      <div v-if="subBlocked" class="subpage">
        <div class="navbar">
          <div class="t">专业功能</div>
          <div class="spacer"></div>
          <button class="btn btn-soft btn-sm" @click="closeSub">关闭</button>
        </div>
        <div class="card" style="padding: 26px 18px; text-align: center">
          <div style="font-size: 15px; font-weight: 600; margin-bottom: 8px">该功能属于专业模式</div>
          <div style="font-size: 13px; color: var(--text-3); line-height: 1.7">
            老板模式下，借贷、科目、结账等专业操作默认隐藏，避免干扰日常记账。需要查看时切换到专业模式即可。
          </div>
          <button class="btn btn-primary" style="margin-top: 16px" @click="setUiMode('pro')">切换到专业模式</button>
        </div>
      </div>
      <div v-else-if="subComp" class="subpage">
        <component :is="subComp" />
      </div>
    </template>
  </div>
</template>
