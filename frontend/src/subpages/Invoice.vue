<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'
import { fmt, todayStr } from '../utils'

const tenantId = inject('tenantId')
const docs = ref([])
const duplicates = ref({ duplicate_count: 0, groups: [] })
const seg = ref('input')
const showForm = ref(false)
const form = ref({ invoice_no: '', amount: '', tax_amount: '', seller: '', issue_date: todayStr() })
const msg = ref('')
const submitting = ref(false)
const matchDoc = ref('')
const candidates = ref([])
const matchLoading = ref(false)
const linking = ref('')

const list = computed(() => docs.value.filter((d) => d.type === 'invoice'))

const pending = computed(() => list.value.filter((d) => d.verify_status === 'unverified').length)
const verified = computed(() => list.value.filter((d) => d.verify_status === 'verified').length)

async function load() {
  const [items, dup] = await Promise.all([
    api.listDocuments(tenantId.value),
    api.duplicateDocuments(tenantId.value),
  ])
  docs.value = items
  duplicates.value = dup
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

async function toggleMatch(d) {
  msg.value = ''
  if (matchDoc.value === d.id) {
    matchDoc.value = ''
    candidates.value = []
    return
  }
  matchDoc.value = d.id
  candidates.value = []
  matchLoading.value = true
  try {
    const res = await api.documentMatchCandidates(tenantId.value, d.id)
    candidates.value = res.candidates || []
  } catch (e) {
    msg.value = e.message
  } finally {
    matchLoading.value = false
  }
}

async function link(d, c) {
  msg.value = ''
  linking.value = c.voucher_id
  try {
    await api.linkDocument(tenantId.value, d.id, c.voucher_id)
    msg.value = `已关联到凭证 ${c.voucher_no}`
    matchDoc.value = ''
    candidates.value = []
    await load()
  } catch (e) {
    msg.value = e.message
  } finally {
    linking.value = ''
  }
}

async function unlink(d) {
  msg.value = ''
  try {
    await api.unlinkDocument(tenantId.value, d.id)
    msg.value = '已解除依据关联'
    await load()
  } catch (e) {
    msg.value = e.message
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
      <div class="st"><div class="n" style="color: var(--danger)">{{ duplicates.duplicate_count }}</div><div class="l">重复发票</div></div>
    </div>

    <div v-if="duplicates.duplicate_count" class="card" style="padding: 12px 14px; margin-bottom: 12px">
      <div style="font-weight: 600; color: var(--warning); font-size: 13px">
        发现 {{ duplicates.duplicate_count }} 组重复发票
      </div>
      <div v-for="g in duplicates.groups" :key="g.invoice_no" class="row-kv" style="margin-top: 6px">
        <span style="font-size: 12px">{{ g.invoice_no }}</span>
        <span class="v" style="font-size: 12px; color: var(--danger)">{{ g.count }} 张</span>
      </div>
      <div style="font-size: 11px; color: var(--text-3); margin-top: 6px">同一发票号被多次登记，请核对后作废重复单据。</div>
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

    <div v-if="msg" class="card" style="padding: 10px 14px; margin-bottom: 12px; color: var(--cyan); font-size: 13px">{{ msg }}</div>

    <template v-if="list.length">
      <div v-for="d in list" :key="d.id" class="inv">
        <div class="i-top">
          <span class="tag info">数电专票</span>
          <span class="i-name" style="flex: 1">{{ d.seller || '采购' }}</span>
          <span class="tag" :class="d.verify_status === 'verified' ? 'high' : 'low'">{{ d.verify_status === 'verified' ? '已勾选' : '待勾选' }}</span>
        </div>
        <div class="i-no">{{ d.invoice_no }} · 税额 {{ fmt(d.tax_amount) }}</div>
        <div class="i-mid"><span>{{ d.issue_date }}</span><span class="i-amt">{{ fmt(d.amount) }}</span></div>
        <div style="display: flex; justify-content: space-between; align-items: center; margin-top: 8px">
          <span style="font-size: 11px; color: var(--text-3)">
            {{ d.voucher_no ? `已关联凭证 ${d.voucher_no}` : '未关联记账凭证' }}
          </span>
          <div style="display: flex; gap: 8px">
            <span v-if="d.voucher_id" class="tag" style="cursor: pointer" @click="unlink(d)">解除关联</span>
            <span class="tag info" style="cursor: pointer" @click="toggleMatch(d)">
              {{ matchDoc === d.id ? '收起' : '匹配凭证' }}
            </span>
          </div>
        </div>

        <div v-if="matchDoc === d.id" class="card" style="padding: 10px; margin-top: 8px; background: var(--surface-2)">
          <div v-if="matchLoading" style="font-size: 12px; color: var(--text-3)">正在匹配…</div>
          <template v-else-if="candidates.length">
            <div
              v-for="c in candidates"
              :key="c.voucher_id"
              style="display: flex; justify-content: space-between; align-items: center; padding: 6px 0; border-bottom: 1px solid var(--border)"
            >
              <div>
                <div style="font-size: 12px">{{ c.voucher_no }} · {{ c.summary }}</div>
                <div style="font-size: 11px; color: var(--text-3)">
                  {{ c.voucher_date }} · {{ fmt(c.amount) }} · {{ c.reasons.join('、') }}
                </div>
              </div>
              <button
                class="btn btn-primary btn-sm"
                :disabled="linking === c.voucher_id || c.already_linked"
                @click="link(d, c)"
              >
                {{ c.already_linked ? '已关联' : linking === c.voucher_id ? '关联中…' : '关联' }}
              </button>
            </div>
          </template>
          <div v-else style="font-size: 12px; color: var(--text-3)">没有找到金额或对方单位匹配的凭证</div>
        </div>
      </div>
    </template>
    <div v-else class="empty">暂无发票记录</div>
  </div>
</template>
