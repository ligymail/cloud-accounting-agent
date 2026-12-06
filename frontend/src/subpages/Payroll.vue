<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { fmt, monthLabel } from '../utils'
import PeriodPicker from '../components/PeriodPicker.vue'

const tenantId = inject('tenantId')
const employees = ref([])
const rows = ref([])
const period = inject('period')
const showForm = ref(false)
const form = ref({
  name: '',
  position: '',
  salary_base: '',
  social_personal: '',
  social_company: '',
  special_monthly: '',
  cume_taxable: '',
  cume_tax_paid: '',
})
const msg = ref('')
const runMsg = ref('')
const running = ref(false)
const submitting = ref(false)

const totalGross = computed(() => rows.value.reduce((s, r) => s + r.gross, 0))
const totalTax = computed(() => rows.value.reduce((s, r) => s + r.tax, 0))
const totalNet = computed(() => rows.value.reduce((s, r) => s + r.net, 0))

async function compute() {
  rows.value = []
  for (const e of employees.value) {
    if (!e.salary_base) continue
    const r = await api.calcPayroll(tenantId.value, {
      gross_salary: e.salary_base,
      social_personal: e.social_personal || 0,
      provident_personal: 0,
      special_deduct: e.special_monthly || 0,
      prior_cumulative_taxable: e.cume_taxable || 0,
      prior_tax_paid: e.cume_tax_paid || 0,
    })
    rows.value.push({ ...e, gross: r.gross_salary, tax: r.tax, net: r.net_salary })
  }
}

async function load() {
  employees.value = await api.listEmployees(tenantId.value)
  await compute()
}

async function submit() {
  msg.value = ''
  if (!form.value.name) {
    msg.value = '请填写员工姓名'
    return
  }
  submitting.value = true
  try {
    await api.createEmployee(tenantId.value, {
      tenant_id: tenantId.value,
      name: form.value.name,
      position: form.value.position,
      salary_base: String(Number(form.value.salary_base || 0).toFixed(2)),
      social_personal: String(Number(form.value.social_personal || 0).toFixed(2)),
      social_company: String(Number(form.value.social_company || 0).toFixed(2)),
      special_monthly: String(Number(form.value.special_monthly || 0).toFixed(2)),
      cume_taxable: String(Number(form.value.cume_taxable || 0).toFixed(2)),
      cume_tax_paid: String(Number(form.value.cume_tax_paid || 0).toFixed(2)),
    })
    form.value = {
      name: '',
      position: '',
      salary_base: '',
      social_personal: '',
      social_company: '',
      special_monthly: '',
      cume_taxable: '',
      cume_tax_paid: '',
    }
    showForm.value = false
    await load()
  } catch (e) {
    msg.value = e.message
  } finally {
    submitting.value = false
  }
}

async function run() {
  runMsg.value = ''
  running.value = true
  try {
    const res = await api.runPayroll(tenantId.value, period.value)
    runMsg.value = `已生成工资凭证：${res.vouchers.join('、')}，实发 ${fmt(res.totals.net)}`
    await load()
  } catch (e) {
    runMsg.value = e.message
  } finally {
    running.value = false
  }
}

function exportPayroll() {
  if (!rows.value.length) return
  const lines = [
    ['姓名', '职位', '应发工资', '个税', '实发工资'],
    ...rows.value.map((r) => [
      r.name,
      r.position || '',
      Number(r.gross).toFixed(2),
      Number(r.tax).toFixed(2),
      Number(r.net).toFixed(2),
    ]),
  ]
  const csv =
    '\ufeff' +
    lines
      .map((cols) => cols.map((v) => `"${String(v).replace(/"/g, '""')}"`).join(','))
      .join('\n')
  const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url
  a.download = `工资表-${period.value}.csv`
  a.click()
  URL.revokeObjectURL(url)
}

onMounted(load)
</script>

<template>
  <div>
    <SubHeader title="工资薪金">
      <PeriodPicker />
    </SubHeader>

    <div class="big-num">
      <div class="l">本月实发合计</div>
      <div class="n"><b>{{ fmt(totalNet) }}</b></div>
      <div class="d cyan">{{ employees.length }} 名员工 · 累计预扣法算个税</div>
    </div>

    <div class="card" style="padding: 8px 14px; margin-bottom: 12px">
      <div class="row-kv"><span>应发工资</span><span class="v">{{ fmt(totalGross) }}</span></div>
      <div class="row-kv"><span>个人所得税</span><span class="v">− {{ fmt(totalTax) }}</span></div>
      <div style="border-top: 1px solid var(--border); margin-top: 6px; padding-top: 10px; display: flex; justify-content: space-between; font-size: 14px; font-weight: 700">
        <span>实发合计</span><span class="v cyan">{{ fmt(totalNet) }}</span>
      </div>
    </div>

    <div class="section-title">员工明细</div>
    <template v-if="rows.length">
      <div v-for="e in rows" :key="e.id" class="flow-item" style="cursor: default">
        <div class="f-ic" style="background: var(--surface-2); color: var(--text-2)">{{ e.name.slice(0, 1) }}</div>
        <div class="f-body">
          <div class="f-t">{{ e.name }}<span v-if="e.position" style="font-size: 11px; color: var(--text-3); margin-left: 6px">· {{ e.position }}</span></div>
          <div class="f-s">个税 {{ fmt(e.tax) }}</div>
        </div>
        <div class="f-amt out">{{ fmt(e.net) }}</div>
      </div>
    </template>
    <div v-else class="empty">暂无员工，点击右上角新增</div>

    <div v-if="showForm" class="card" style="padding: 14px; margin-top: 14px">
      <div class="field"><label>姓名</label><input v-model="form.name" placeholder="员工姓名" /></div>
      <div class="field"><label>职位</label><input v-model="form.position" placeholder="如 设计师" /></div>
      <div class="field"><label>月薪</label><input v-model="form.salary_base" type="number" step="0.01" placeholder="如 20000" /></div>
      <div class="field"><label>个人社保（月）</label><input v-model="form.social_personal" type="number" step="0.01" placeholder="如 2000" /></div>
      <div class="field"><label>单位社保（月）</label><input v-model="form.social_company" type="number" step="0.01" placeholder="如 4000" /></div>
      <div class="field"><label>专项附加扣除（月）</label><input v-model="form.special_monthly" type="number" step="0.01" placeholder="如 1500" /></div>
      <div class="field"><label>年初至本月前累计应纳税所得额</label><input v-model="form.cume_taxable" type="number" step="0.01" placeholder="如 120000" /></div>
      <div class="field"><label>年初至本月前累计已缴个税</label><input v-model="form.cume_tax_paid" type="number" step="0.01" placeholder="如 9480" /></div>
      <div v-if="msg" class="s" style="color: var(--danger); margin: 8px 0">{{ msg }}</div>
      <button class="btn btn-primary" :disabled="submitting" @click="submit">{{ submitting ? '保存中…' : '保存员工' }}</button>
    </div>

    <div v-if="runMsg" class="card" style="padding: 10px 14px; margin-top: 10px; font-size: 13px; color: var(--cyan)">{{ runMsg }}</div>
    <button class="btn btn-primary" style="margin-top: 16px" :disabled="running || !rows.length" @click="run">{{ running ? '生成中…' : '生成本月工资凭证' }}</button>
    <button class="btn btn-ghost" style="margin-top: 16px" @click="showForm = !showForm">{{ showForm ? '取消新增' : '＋ 新增员工' }}</button>
    <button class="btn btn-primary" style="margin-top: 10px" :disabled="!rows.length" @click="exportPayroll">导出个税工资表</button>
  </div>
</template>
