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
const attachments = ref([])
const uploading = ref(false)
const fileInput = ref(null)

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
  attachments.value = await api.listAttachments(id)
}

async function onFile(ev) {
  const file = ev.target.files?.[0]
  if (!file) return
  msg.value = ''
  uploading.value = true
  try {
    await api.uploadAttachment(v.value.id, file)
    attachments.value = await api.listAttachments(v.value.id)
    msg.value = '附件已上传'
  } catch (e) {
    msg.value = e.message
  } finally {
    uploading.value = false
    ev.target.value = ''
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

      <div class="section-title">附件 <span class="more" @click="fileInput?.click()">{{ uploading ? '上传中…' : '＋ 上传' }}</span></div>
      <input ref="fileInput" type="file" accept="image/*,.pdf" style="display: none" @change="onFile" />
      <div v-if="attachments.length" class="card" style="padding: 8px 14px">
        <div v-for="a in attachments" :key="a.id" class="row-kv">
          <a :href="a.file_url" target="_blank" style="color: var(--cyan)">{{ a.filename || '附件' }}</a>
          <span class="v" style="font-size: 11px; color: var(--text-3)">查看</span>
        </div>
      </div>
      <div v-else class="card" style="padding: 12px 14px; color: var(--text-3); font-size: 12px">暂无附件，可上传发票或银行回单</div>

      <div v-if="msg" class="card" style="padding: 14px; text-align: center; color: var(--cyan); margin-top: 12px">{{ msg }}</div>

      <button v-if="v.status !== 'confirmed'" class="btn btn-primary" style="margin-top: 16px" @click="confirm">确认入账</button>
      <div v-if="v.status === 'confirmed' || v.status === 'reviewed'" style="display: flex; gap: 8px; margin-top: 16px">
        <button v-if="v.status === 'confirmed'" class="btn btn-primary" style="flex: 1" @click="review">审核通过</button>
        <button v-else class="btn btn-ghost" style="flex: 1" @click="unreview">反审核</button>
        <button class="btn btn-ghost" style="flex: 1" @click="reverse">红字冲销</button>
      </div>
      <button v-if="v.status !== 'reversed'" class="btn btn-ghost" style="margin-top: 10px; color: var(--danger)" @click="remove">删除凭证</button>
    </template>
    <div v-else class="empty">凭证不存在</div>
  </div>
</template>
