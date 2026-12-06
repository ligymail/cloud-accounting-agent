<script setup>
import { inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { fmt } from '../utils'

const tenantId = inject('tenantId')
const period = inject('period')
const assets = ref([])
const showForm = ref(false)
const submitting = ref(false)
const accruing = ref(false)
const accMsg = ref('')
const msg = ref('')
const form = ref({
  name: '',
  category: 'fixed',
  original_value: '',
  residual_rate: '5',
  useful_life_months: '60',
  depreciation_method: 'straight',
  one_time_deduction: false,
})

async function load() {
  assets.value = await api.listAssets(tenantId.value)
}

async function submit() {
  msg.value = ''
  if (!form.value.name || !form.value.original_value) {
    msg.value = '请填写资产名称和原值'
    return
  }
  submitting.value = true
  try {
    await api.createAsset(tenantId.value, {
      tenant_id: tenantId.value,
      name: form.value.name,
      category: form.value.category,
      original_value: String(Number(form.value.original_value).toFixed(2)),
      residual_rate: String(Number(form.value.residual_rate || 0) / 100),
      useful_life_months: Number(form.value.useful_life_months || 60),
      depreciation_method: form.value.depreciation_method,
      one_time_deduction: form.value.one_time_deduction,
    })
    form.value = {
      name: '',
      category: 'fixed',
      original_value: '',
      residual_rate: '5',
      useful_life_months: '60',
      depreciation_method: 'straight',
      one_time_deduction: false,
    }
    showForm.value = false
    await load()
  } catch (e) {
    msg.value = e.message
  } finally {
    submitting.value = false
  }
}

async function runDepreciation() {
  accMsg.value = ''
  accruing.value = true
  try {
    const res = await api.runAccruals(tenantId.value, period.value)
    if (!res.accruals || !res.accruals.length) {
      accMsg.value = '本月已计提或无需要计提的资产'
    } else if (res.voucher) {
      accMsg.value = `已生成凭证 ${res.voucher.voucher_no}，计提合计 ${fmt(res.voucher.total)}`
    } else {
      accMsg.value = '已计提'
    }
    await load()
  } catch (e) {
    accMsg.value = e.message
  } finally {
    accruing.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <SubHeader title="固定资产">
      <span class="tag info" style="cursor: pointer; margin-right: 8px" @click="runDepreciation">{{ accruing ? '计提中…' : '本月计提' }}</span>
      <span class="tag info" style="cursor: pointer" @click="showForm = !showForm">＋ 新增资产</span>
    </SubHeader>

    <div v-if="accMsg" class="card" style="padding: 10px 14px; margin-bottom: 12px; color: var(--cyan); font-size: 13px">{{ accMsg }}</div>

    <div class="card" style="padding: 8px 14px; margin-bottom: 12px">
      <div class="row-kv"><span>资产数量</span><span class="v">{{ assets.length }}</span></div>
      <div class="row-kv"><span>原值合计</span><span class="v">{{ fmt(assets.reduce((s, a) => s + a.original_value, 0)) }}</span></div>
      <div class="row-kv"><span>累计折旧</span><span class="v">{{ fmt(assets.reduce((s, a) => s + a.accumulated_depreciation, 0)) }}</span></div>
      <div class="row-kv"><span>月折旧合计</span><span class="v">{{ fmt(assets.reduce((s, a) => s + a.monthly_depreciation, 0)) }}</span></div>
    </div>

    <div class="section-title">资产卡片</div>
    <template v-if="assets.length">
      <div v-for="a in assets" :key="a.id" class="flow-item" style="cursor: default">
        <div class="f-ic" style="background: var(--surface-2); color: var(--text-2)">{{ a.name.slice(0, 1) }}</div>
        <div class="f-body">
          <div class="f-t">{{ a.name }}</div>
          <div class="f-s">原值 {{ fmt(a.original_value) }} · 月折旧 {{ fmt(a.monthly_depreciation) }} · 累计折旧 {{ fmt(a.accumulated_depreciation) }}</div>
        </div>
        <div class="f-amt">{{ fmt(a.original_value - a.accumulated_depreciation) }}</div>
      </div>
    </template>
    <div v-else class="empty">暂无资产，点击右上角新增</div>

    <div v-if="showForm" class="card" style="padding: 14px; margin-top: 14px">
      <div class="field"><label>资产名称</label><input v-model="form.name" placeholder="如 办公电脑" /></div>
      <div class="field">
        <label>资产类别</label>
        <select v-model="form.category">
          <option value="fixed">固定资产</option>
          <option value="intangible">无形资产</option>
        </select>
      </div>
      <div class="field"><label>原值</label><input v-model="form.original_value" type="number" step="0.01" placeholder="如 9000" /></div>
      <div class="field"><label>残值率（%）</label><input v-model="form.residual_rate" type="number" step="0.1" /></div>
      <div class="field"><label>使用月数</label><input v-model="form.useful_life_months" type="number" placeholder="如 60" /></div>
      <label style="display: flex; align-items: center; gap: 8px; font-size: 13px; margin: 10px 0; color: var(--text-2)">
        <input v-model="form.one_time_deduction" type="checkbox" style="width: 16px; height: 16px" />
        适用固定资产一次性税前扣除（税会差异）
      </label>
      <div v-if="msg" class="s" style="color: var(--danger); margin: 8px 0">{{ msg }}</div>
      <button class="btn btn-primary" :disabled="submitting" @click="submit">{{ submitting ? '保存中…' : '保存资产卡片' }}</button>
    </div>
  </div>
</template>
