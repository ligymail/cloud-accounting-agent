<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { fmt, todayStr } from '../utils'

const tenantId = inject('tenantId')
const docs = ref([])
const seg = ref('input')
const showForm = ref(false)
const form = ref({ invoice_no: '', amount: '', tax_amount: '', seller: '', issue_date: todayStr() })
const msg = ref('')
const submitting = ref(false)

const list = computed(() => docs.value.filter((d) => d.type === 'invoice'))

const pending = computed(() => list.value.filter((d) => d.verify_status === 'unverified').length)
const verified = computed(() => list.value.filter((d) => d.verify_status === 'verified').length)

async function load() {
  docs.value = await api.listDocuments(tenantId.value)
}

async function submit() {
  msg.value = ''
  if (!form.value.invoice_no) {
    msg.value = '请填写发票号码'
    return
  }
  submitting.value = true
  try {
    await api.createDocument({
      tenant_id: tenantId.value,
      type: 'invoice',
      invoice_no: form.value.invoice_no,
      amount: String(Number(form.value.amount || 0).toFixed(2)),
      tax_amount: String(Number(form.value.tax_amount || 0).toFixed(2)),
      seller: form.value.seller,
      issue_date: form.value.issue_date,
    })
    form.value = { invoice_no: '', amount: '', tax_amount: '', seller: '', issue_date: todayStr() }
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
    <SubHeader title="发票管理">
      <span class="tag info" style="cursor: pointer" @click="showForm = !showForm">＋ 登记发票</span>
    </SubHeader>

    <div class="seg">
      <div class="s" :class="{ active: seg === 'input' }" @click="seg = 'input'">进项</div>
      <div class="s" :class="{ active: seg === 'output' }" @click="seg = 'output'">销项</div>
    </div>

    <div class="stat-strip" style="margin-bottom: 14px">
      <div class="st"><div class="n" style="color: var(--warning)">{{ pending }}</div><div class="l">待勾选</div></div>
      <div class="st"><div class="n">{{ verified }}</div><div class="l">已勾选</div></div>
      <div class="st"><div class="n" style="color: var(--danger)">0</div><div class="l">待转出</div></div>
    </div>

    <div v-if="showForm" class="card" style="padding: 14px; margin-bottom: 14px">
      <div class="field"><label>发票号码</label><input v-model="form.invoice_no" placeholder="数电票号码" /></div>
      <div style="display: flex; gap: 10px">
        <div class="field" style="flex: 1"><label>价税合计</label><input v-model="form.amount" type="number" step="0.01" /></div>
        <div class="field" style="flex: 1"><label>税额</label><input v-model="form.tax_amount" type="number" step="0.01" /></div>
      </div>
      <div class="field"><label>销方</label><input v-model="form.seller" placeholder="开票方名称" /></div>
      <div class="field"><label>开票日期</label><input v-model="form.issue_date" type="date" /></div>
      <div v-if="msg" class="s" style="color: var(--danger); margin: 8px 0">{{ msg }}</div>
      <button class="btn btn-primary" :disabled="submitting" @click="submit">{{ submitting ? '保存中…' : '保存发票' }}</button>
    </div>

    <template v-if="list.length">
      <div v-for="d in list" :key="d.id" class="inv">
        <div class="i-top">
          <span class="tag info">数电专票</span>
          <span class="i-name" style="flex: 1">{{ d.seller || '采购' }}</span>
          <span class="tag" :class="d.verify_status === 'verified' ? 'high' : 'low'">{{ d.verify_status === 'verified' ? '已勾选' : '待勾选' }}</span>
        </div>
        <div class="i-no">{{ d.invoice_no }} · 税额 {{ fmt(d.tax_amount) }}</div>
        <div class="i-mid"><span>{{ d.issue_date }}</span><span class="i-amt">{{ fmt(d.amount) }}</span></div>
      </div>
    </template>
    <div v-else class="empty">暂无发票记录</div>
  </div>
</template>
