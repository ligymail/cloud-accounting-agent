<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { fmt, todayStr } from '../utils'

const tenantId = inject('tenantId')
const items = ref([])
const seg = ref('receivable')
const showForm = ref(false)
const form = ref({ name: '', amount: '', due_date: todayStr() })
const msg = ref('')
const submitting = ref(false)

const list = computed(() => items.value.filter((x) => x.direction === seg.value))

const total = computed(() => list.value.reduce((s, x) => s + x.balance, 0))

const overdue = computed(() => {
  const today = todayStr()
  return list.value.filter((x) => x.due_date < today && x.balance > 0).reduce((s, x) => s + x.balance, 0)
})

function aging(days) {
  return list.value.filter((x) => {
    const d = (todayStr() > x.due_date ? Math.ceil((new Date(todayStr()) - new Date(x.due_date)) / 86400000) : 0)
    return d >= days
  }).reduce((s, x) => s + x.balance, 0)
}

async function load() {
  items.value = await api.listReceivables(tenantId.value)
}

async function submit() {
  msg.value = ''
  if (!form.value.name || !form.value.amount) {
    msg.value = '请填写单位名称与金额'
    return
  }
  submitting.value = true
  try {
    const cp = await api.createCounterparty(tenantId.value, {
      tenant_id: tenantId.value,
      name: form.value.name,
      type: seg.value === 'payable' ? 'supplier' : 'customer',
    })
    await api.createReceivable(tenantId.value, {
      tenant_id: tenantId.value,
      counterparty_id: cp.id,
      direction: seg.value,
      amount: String(form.value.amount),
      balance: String(form.value.amount),
      due_date: form.value.due_date,
    })
    form.value = { name: '', amount: '', due_date: todayStr() }
    showForm.value = false
    await load()
  } catch (e) {
    msg.value = e.message
  } finally {
    submitting.value = false
  }
}

async function settle(x) {
  const input = window.prompt(`核销金额（未结 ${fmt(x.balance)}）`, String(x.balance))
  if (input === null) return
  const amount = Number(input)
  if (!amount || amount <= 0) {
    window.alert('请输入有效的核销金额')
    return
  }
  try {
    await api.settleReceivable(tenantId.value, x.id, String(amount))
    await load()
  } catch (e) {
    window.alert(e.message)
  }
}

async function postSettle(x) {
  const label = x.direction === 'payable' ? '付款' : '收款'
  const input = window.prompt(`${label}入账金额（未结 ${fmt(x.balance)}），将生成凭证`, String(x.balance))
  if (input === null) return
  const amount = Number(input)
  if (!amount || amount <= 0) {
    window.alert('请输入有效的金额')
    return
  }
  try {
    const res =
      x.direction === 'payable'
        ? await api.payPayable(tenantId.value, x.id, String(amount))
        : await api.collectReceivable(tenantId.value, x.id, String(amount))
    window.alert(`${label}已入账，凭证 ${res.voucher_no}`)
    await load()
  } catch (e) {
    window.alert(e.message)
  }
}

onMounted(load)
</script>

<template>
  <div>
    <SubHeader title="往来款">
      <span class="tag info" style="cursor: pointer" @click="showForm = !showForm">＋ 新增往来</span>
    </SubHeader>

    <div class="seg">
      <div class="s" :class="{ active: seg === 'receivable' }" @click="seg = 'receivable'">应收账款</div>
      <div class="s" :class="{ active: seg === 'payable' }" @click="seg = 'payable'">应付账款</div>
    </div>

    <div class="big-num">
      <div class="l">{{ seg === 'receivable' ? '应收合计' : '应付合计' }}</div>
      <div class="n"><b>{{ fmt(total) }}</b></div>
      <div class="d" :class="overdue > 0 ? 'danger' : ''">{{ overdue > 0 ? '逾期 ' + fmt(overdue) : '无逾期款项' }}</div>
    </div>

    <div v-if="showForm" class="card" style="padding: 14px; margin-bottom: 14px">
      <div class="field"><label>往来单位</label><input v-model="form.name" placeholder="如 中科院" /></div>
      <div class="field"><label>金额</label><input v-model="form.amount" type="number" step="0.01" :placeholder="seg === 'payable' ? '应付金额' : '应收金额'" /></div>
      <div class="field"><label>到期日</label><input v-model="form.due_date" type="date" /></div>
      <div v-if="msg" class="s" style="color: var(--danger); margin: 8px 0">{{ msg }}</div>
      <button class="btn btn-primary" :disabled="submitting" @click="submit">{{ submitting ? '保存中…' : '保存往来款' }}</button>
    </div>

    <div class="section-title">账龄分布</div>
    <div class="card" style="overflow: hidden">
      <div class="emp-bar"><span class="e-name">30天内</span><div class="e-track"><div class="e-fill" style="background: var(--success)" :style="{ width: total ? Math.min(100, aging(0) / total * 100) + '%' : '0%' }"></div></div><span class="e-amt">{{ fmt(aging(0)) }}</span></div>
      <div class="emp-bar"><span class="e-name">31-60天</span><div class="e-track"><div class="e-fill" style="background: var(--warning)" :style="{ width: total ? Math.min(100, aging(31) / total * 100) + '%' : '0%' }"></div></div><span class="e-amt">{{ fmt(aging(31)) }}</span></div>
      <div class="emp-bar"><span class="e-name">61-90天</span><div class="e-track"><div class="e-fill" style="background: var(--warning)" :style="{ width: total ? Math.min(100, aging(61) / total * 100) + '%' : '0%' }"></div></div><span class="e-amt">{{ fmt(aging(61)) }}</span></div>
      <div class="emp-bar"><span class="e-name">90天以上</span><div class="e-track"><div class="e-fill" style="background: var(--danger)" :style="{ width: total ? Math.min(100, aging(90) / total * 100) + '%' : '0%' }"></div></div><span class="e-amt">{{ fmt(aging(90)) }}</span></div>
    </div>

    <div class="section-title">催收提醒</div>
    <template v-if="list.length">
      <div v-for="x in list" :key="x.id" class="tax-row" :style="x.due_date < todayStr() ? 'border-left: 3px solid var(--danger)' : 'border-left: 3px solid var(--warning)'">
        <div class="tr-ic" :style="x.due_date < todayStr() ? 'background: var(--danger-bg); color: var(--danger)' : 'background: var(--warning-bg); color: var(--warning)'">{{ x.due_date < todayStr() ? '催' : '提' }}</div>
        <div class="tr-body">
          <div class="tr-t">{{ x.counterparty }} · {{ x.due_date }}</div>
          <div class="tr-s">{{ fmt(x.balance) }} · {{ x.due_date < todayStr() ? '已逾期，建议立即催收' : '临期，提前提醒' }}</div>
        </div>
        <span class="tag" :class="x.due_date < todayStr() ? 'danger' : 'low'">{{ x.due_date < todayStr() ? '逾期' : '临期' }}</span>
        <span v-if="x.balance > 0" class="tag info" style="cursor: pointer; margin-left: 6px" @click="postSettle(x)">{{ seg === 'payable' ? '付款入账' : '收款入账' }}</span>
        <span v-if="x.balance > 0" class="tag" style="cursor: pointer; margin-left: 6px" @click="settle(x)">核销</span>
      </div>
    </template>
    <div v-else class="empty">暂无往来款项</div>
  </div>
</template>
