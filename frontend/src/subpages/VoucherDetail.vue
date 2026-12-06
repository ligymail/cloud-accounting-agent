<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { fmt } from '../utils'

const tenantId = inject('tenantId')
const subPayload = inject('subPayload')
const closeSub = inject('closeSub')

const v = ref(null)
const msg = ref('')
const evidence = ref(null)
const uploading = ref(false)
const fileInput = ref(null)
const docType = ref('invoice')
const docTypes = [
  ['invoice', '发票'],
  ['bank_slip', '银行回单'],
  ['contract', '合同'],
  ['receipt', '收据/回单'],
  ['payroll', '工资表'],
  ['tax_payment', '完税凭证'],
  ['depreciation', '折旧/摊销表'],
  ['other', '其他依据'],
]
const evidenceText = computed(() => {
  const map = {
    complete: ['依据齐全', 'ok'],
    partial: ['部分缺失', 'warn'],
    missing: ['缺依据', 'bad'],
    exempt: ['免依据', 'muted'],
  }
  return map[evidence.value?.status] || ['', 'muted']
})

const statusText = computed(() => {
  const map = { pending: '待确认', confirmed: '已入账', reviewed: '已审核', reversed: '已红冲' }
  return map[v.value?.status] || v.value?.status || ''
})

const debit = computed(() => v.value?.entries.filter((e) => e.direction === 'debit').reduce((s, e) => s + e.amount, 0) || 0)
const credit = computed(() => v.value?.entries.filter((e) => e.direction === 'credit').reduce((s, e) => s + e.amount, 0) || 0)

async function load() {
  const id = subPayload.value?.id || subPayload.value
  if (!id) return
  v.value = await api.getVoucher(id)
  evidence.value = await api.getVoucherEvidence(id)
}

async function onFile(ev) {
  const file = ev.target.files?.[0]
  if (!file) return
  msg.value = ''
  uploading.value = true
  try {
    await api.uploadAttachment(v.value.id, file, docType.value)
    evidence.value = await api.getVoucherEvidence(v.value.id)
    msg.value = '依据已上传'
  } catch (e) {
    msg.value = e.message
  } finally {
    uploading.value = false
    ev.target.value = ''
  }
}

async function markException() {
  const reason = window.prompt('请输入暂缺依据的原因（例如：供应商月底补票）', '暂缺，月底前补')
  if (!reason) return
  try {
    evidence.value = await api.setEvidenceException(v.value.id, reason)
    msg.value = '已登记暂缺原因'
  } catch (e) {
    msg.value = e.message
  }
}

async function clearException() {
  try {
    evidence.value = await api.clearEvidenceException(v.value.id)
    msg.value = '已撤销暂缺登记'
  } catch (e) {
    msg.value = e.message
  }
}

async function confirm() {
  msg.value = ''
  try {
    v.value = await api.confirmVoucher(v.value.id)
    msg.value = '已确认入账'
  } catch (e) {
    msg.value = e.message
  }
}

async function review() {
  msg.value = ''
  try {
    v.value = await api.reviewVoucher(v.value.id)
    msg.value = '审核通过'
  } catch (e) {
    msg.value = e.message
  }
}

async function unreview() {
  msg.value = ''
  try {
    v.value = await api.unreviewVoucher(v.value.id)
    msg.value = '已反审核'
  } catch (e) {
    msg.value = e.message
  }
}

async function reverse() {
  if (!window.confirm('确认红字冲销该凭证？将生成一张方向相反的新凭证。')) return
  msg.value = ''
  try {
    v.value = await api.reverseVoucher(v.value.id)
    msg.value = '已生成红字冲销凭证'
  } catch (e) {
    msg.value = e.message
  }
}

async function remove() {
  if (!window.confirm('确认删除该凭证？删除后本期间凭证号将重排。')) return
  try {
    await api.deleteVoucher(v.value.id)
    closeSub()
  } catch (e) {
    msg.value = e.message
  }
}

onMounted(load)
</script>

<template>
  <div>
    <SubHeader title="凭证详情">
      <span class="tag" :class="v?.status === 'confirmed' || v?.status === 'reviewed' ? 'high' : 'low'">{{ statusText }}</span>
    </SubHeader>

    <template v-if="v">
      <div class="card" style="padding: 8px 14px">
        <div class="row-kv"><span>凭证字号</span><span class="v">{{ v.voucher_no }}</span></div>
        <div class="row-kv"><span>制单日期</span><span class="v">{{ v.voucher_date }}</span></div>
        <div class="row-kv"><span>摘要</span><span class="v">{{ v.summary }}</span></div>
      </div>

      <div class="section-title">借贷分录</div>
      <div class="card" style="padding: 8px 14px">
        <div v-for="e in v.entries" :key="e.id" class="row-kv">
          <span>{{ e.direction === 'debit' ? '借' : '　　贷' }} · {{ e.account_code }} {{ e.account_name }}</span>
          <span class="v">{{ fmt(e.amount) }}</span>
        </div>
        <div class="balance-ok">✓ 借贷平衡 · 合计 {{ fmt(debit) }}</div>
      </div>

      <div class="section-title">
        记账依据
        <span v-if="evidence" class="evidence-badge" :class="evidenceText[1]">{{ evidenceText[0] }}</span>
        <span class="more" @click="fileInput?.click()">{{ uploading ? '上传中…' : '＋ 上传' }}</span>
      </div>
      <input ref="fileInput" type="file" accept="image/*,.pdf,.xml" style="display: none" @change="onFile" />
      <div class="card" style="padding: 12px 14px">
        <div v-if="evidence?.status === 'exempt'" style="font-size: 12px; color: var(--text-2)">
          免依据：{{ evidence.reason }}
        </div>
        <template v-else>
          <div v-if="evidence?.required?.length" style="font-size: 12px; color: var(--text-2); margin-bottom: 6px">
            需要：{{ evidence.required.join('、') }}
          </div>
          <div v-if="evidence?.missing?.length" style="font-size: 12px; color: var(--warning); margin-bottom: 8px">
            还缺：{{ evidence.missing.join('、') }}
          </div>
        </template>
        <div style="display: flex; gap: 6px; align-items: center; margin-bottom: 8px">
          <select v-model="docType" style="flex: 1; min-width: 0">
            <option v-for="[val, label] in docTypes" :key="val" :value="val">{{ label }}</option>
          </select>
          <button class="btn btn-soft btn-sm" @click="fileInput?.click()">上传文件</button>
        </div>
        <div v-if="evidence?.documents?.length">
          <div v-for="d in evidence.documents" :key="d.id" class="row-kv">
            <a :href="d.file_url" target="_blank" style="color: var(--cyan)">
              {{ d.type_label }} · {{ d.filename || '已上传' }}
            </a>
            <span class="v" style="font-size: 11px; color: var(--text-3)">查看</span>
          </div>
        </div>
        <div v-else style="font-size: 12px; color: var(--text-3)">暂无依据，可上传发票、银行回单或合同</div>
        <div v-if="evidence?.exception" style="margin-top: 8px; font-size: 12px; color: var(--warning)">
          已登记暂缺：{{ evidence.exception.reason }}
          <span class="more" style="margin-left: 6px" @click="clearException">撤销</span>
        </div>
        <div v-else style="margin-top: 8px">
          <span class="more" @click="markException">暂缺依据？登记原因</span>
        </div>
      </div>

      <div v-if="msg" class="card" style="padding: 14px; text-align: center; color: var(--cyan); margin-top: 12px">{{ msg }}</div>

      <button v-if="v.status !== 'confirmed'" class="btn btn-primary" style="margin-top: 16px" @click="confirm">确认入账</button>
      <div v-if="v.status === 'confirmed' || v.status === 'reviewed'" style="display: flex; gap: 8px; margin-top: 16px">
        <button v-if="v.status === 'confirmed'" class="btn btn-primary" style="flex: 1" @click="review">审核通过</button>
        <button v-else class="btn btn-ghost" style="flex: 1" @click="unreview">反审核</button>
        <button class="btn btn-ghost" style="flex: 1" @click="reverse">红字冲销</button>
      </div>
      <button
        v-if="v.status === 'draft' || v.status === 'pending'"
        class="btn btn-ghost"
        style="margin-top: 10px; color: var(--danger)"
        @click="remove"
      >
        删除凭证
      </button>
      <div v-else style="margin-top: 10px; font-size: 12px; color: var(--text-3); text-align: center">
        已入账凭证不可删除，如需更正请使用「红字冲销」
      </div>
    </template>
    <div v-else class="empty">凭证不存在</div>
  </div>
</template>
