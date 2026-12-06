<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { fmt, currentPeriod, monthLabel } from '../utils'

const tenantId = inject('tenantId')
const employees = ref([])
const rows = ref([])
const period = ref(currentPeriod())
const showForm = ref(false)
const form = ref({ name: '', position: '', salary_base: '' })
const msg = ref('')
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
      social_personal: 0,
      provident_personal: 0,
      special_deduct: 0,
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
    })
    form.value = { name: '', position: '', salary_base: '' }
    showForm.value = false
    await load()
  } catch (e) {
    msg.value = e.message
  } finally {
    submitting.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <SubHeader title="工资薪金">
      <span class="tag info">{{ monthLabel(period) }}</span>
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
      <div class="field"><label>月薪</label><input v-model="form.salary_base" type="number" step="0.01" placeholder="如 50000" /></div>
      <div v-if="msg" class="s" style="color: var(--danger); margin: 8px 0">{{ msg }}</div>
      <button class="btn btn-primary" :disabled="submitting" @click="submit">{{ submitting ? '保存中…' : '保存员工' }}</button>
    </div>

    <button class="btn btn-ghost" style="margin-top: 16px" @click="showForm = !showForm">{{ showForm ? '取消新增' : '＋ 新增员工' }}</button>
    <button class="btn btn-primary" style="margin-top: 10px" @click="alert('已导出个税工资表（演示）')">导出个税工资表</button>
  </div>
</template>
