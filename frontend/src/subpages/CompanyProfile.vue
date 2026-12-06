<script setup>
import { inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'

const tenantId = inject('tenantId')
const form = ref({
  name: '',
  unified_credit_code: '',
  industry: '',
  tax_type: 'small',
  accounting_standard: 'small_business',
})
const msg = ref('')
const saving = ref(false)

async function load() {
  const t = await api.getTenant(tenantId.value)
  form.value = {
    name: t.name || '',
    unified_credit_code: t.unified_credit_code || '',
    industry: t.industry || '',
    tax_type: t.tax_type || 'small',
    accounting_standard: t.accounting_standard || 'small_business',
  }
}

async function save() {
  msg.value = ''
  if (!form.value.name) {
    msg.value = '企业名称不能为空'
    return
  }
  saving.value = true
  try {
    await api.updateTenant(tenantId.value, {
      name: form.value.name,
      unified_credit_code: form.value.unified_credit_code || null,
      industry: form.value.industry || null,
      tax_type: form.value.tax_type,
      accounting_standard: form.value.accounting_standard,
    })
    msg.value = '企业档案已保存'
    await load()
  } catch (e) {
    msg.value = e.message
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <SubHeader title="企业档案" />
    <div class="card" style="padding: 14px">
      <div class="field"><label>企业名称</label><input v-model="form.name" placeholder="企业全称" /></div>
      <div class="field"><label>统一社会信用代码</label><input v-model="form.unified_credit_code" placeholder="18 位税号" maxlength="18" /></div>
      <div class="field"><label>所属行业</label><input v-model="form.industry" placeholder="如 信息技术" /></div>
      <div class="field">
        <label>纳税人类型</label>
        <select v-model="form.tax_type">
          <option value="small">小规模纳税人</option>
          <option value="general">一般纳税人</option>
        </select>
      </div>
      <div class="field">
        <label>会计准则</label>
        <select v-model="form.accounting_standard">
          <option value="small_business">小企业会计准则</option>
          <option value="enterprise">企业会计准则</option>
        </select>
      </div>
      <div v-if="msg" class="s" style="margin: 8px 0; color: var(--cyan)">{{ msg }}</div>
      <button class="btn btn-primary" :disabled="saving" @click="save">{{ saving ? '保存中…' : '保存企业档案' }}</button>
    </div>
  </div>
</template>
