<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'
import SubHeader from '../components/SubHeader.vue'

const tenantId = inject('tenantId')
const accounts = ref([])
const showForm = ref(false)
const form = ref({ code: '', name: '', category: 'asset', direction: 'debit' })
const msg = ref('')
const submitting = ref(false)
const showOpening = ref(false)
const openingRows = ref([])
const openingMsg = ref('')
const openingSaving = ref(false)

const openingTotals = computed(() => {
  const debit = openingRows.value.reduce((s, r) => s + Number(r.debit || 0), 0)
  const credit = openingRows.value.reduce((s, r) => s + Number(r.credit || 0), 0)
  return { debit, credit, diff: debit - credit }
})

const openingGroups = computed(() => {
  const order = ['asset', 'liability', 'equity', 'cost', 'pnl']
  const map = {}
  for (const a of openingRows.value) {
    if (!map[a.category]) map[a.category] = []
    map[a.category].push(a)
  }
  return order.filter((c) => map[c]).map((c) => ({ category: c, name: catName[c] || c, list: map[c] }))
})

function fmtMoney(n) {
  return Number(n || 0).toLocaleString('zh-CN', { minimumFractionDigits: 2, maximumFractionDigits: 2 })
}

async function openOpening() {
  openingMsg.value = ''
  const r = await api.getOpeningBalances(tenantId.value)
  openingRows.value = r.accounts.map((a) => ({
    ...a,
    debit: a.opening_balance > 0 ? a.opening_balance : '',
    credit: a.opening_balance < 0 ? -a.opening_balance : '',
  }))
  showOpening.value = true
}

async function saveOpening() {
  openingMsg.value = ''
  if (Math.abs(openingTotals.value.diff) >= 0.005) {
    openingMsg.value = '借贷不平衡，请检查后保存'
    return
  }
  openingSaving.value = true
  try {
    await api.saveOpeningBalances(
      tenantId.value,
      openingRows.value.map((r) => ({
        account_id: r.id,
        debit: Number(r.debit || 0),
        credit: Number(r.credit || 0),
      }))
    )
    openingMsg.value = '期初余额已保存'
    await load()
  } catch (e) {
    openingMsg.value = e.message
  } finally {
    openingSaving.value = false
  }
}

const catName = { asset: '资产', liability: '负债', equity: '权益', cost: '成本', pnl: '损益' }

const groups = computed(() => {
  const order = ['asset', 'liability', 'equity', 'cost', 'pnl']
  const map = {}
  for (const a of accounts.value) {
    if (!map[a.category]) map[a.category] = []
    map[a.category].push(a)
  }
  return order.filter((c) => map[c]).map((c) => ({ category: c, name: catName[c] || c, list: map[c] }))
})

async function load() {
  accounts.value = await api.listAccounts(tenantId.value)
}

async function submit() {
  msg.value = ''
  if (!form.value.code || !form.value.name) {
    msg.value = '请填写科目编码与名称'
    return
  }
  submitting.value = true
  try {
    await api.createAccount(tenantId.value, { ...form.value })
    form.value = { code: '', name: '', category: 'asset', direction: 'debit' }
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
    <SubHeader title="科目设置">
      <span class="tag info" style="cursor: pointer; margin-right: 6px" @click="openOpening">期初余额</span>
      <span class="tag info" style="cursor: pointer" @click="showForm = !showForm">＋ 新增科目</span>
    </SubHeader>

    <div v-if="showOpening" class="card" style="padding: 14px; margin-bottom: 14px">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:8px">
        <b style="font-size:14px">期初余额录入</b>
        <span class="tag info" style="cursor:pointer" @click="showOpening = false">收起</span>
      </div>
      <div class="s" style="color:var(--text-3);margin-bottom:10px">借方余额填左侧，贷方余额填右侧；借贷合计必须相等。</div>
      <div v-for="g in openingGroups" :key="g.category" style="margin-bottom:10px">
        <div class="section-title" style="margin:8px 0 4px">{{ g.name }}</div>
        <div v-for="a in g.list" :key="a.id" style="display:flex;align-items:center;gap:8px;padding:4px 0;font-size:12.5px">
          <span style="flex:1;color:var(--text-2)">{{ a.code }} {{ a.name }}</span>
          <input v-model="a.debit" type="number" step="0.01" placeholder="借方" style="width:96px;padding:5px 7px;border:1px solid var(--border);border-radius:7px;background:var(--surface-2);color:var(--text)" />
          <input v-model="a.credit" type="number" step="0.01" placeholder="贷方" style="width:96px;padding:5px 7px;border:1px solid var(--border);border-radius:7px;background:var(--surface-2);color:var(--text)" />
        </div>
      </div>
      <div style="display:flex;justify-content:space-between;font-size:12.5px;padding:8px 0;border-top:1px dashed var(--border)">
        <span>借方合计 {{ fmtMoney(openingTotals.debit) }}</span>
        <span>贷方合计 {{ fmtMoney(openingTotals.credit) }}</span>
        <span :style="{ color: Math.abs(openingTotals.diff) < 0.005 ? 'var(--success)' : 'var(--danger)' }">
          {{ Math.abs(openingTotals.diff) < 0.005 ? '借贷平衡' : '差额 ' + fmtMoney(openingTotals.diff) }}
        </span>
      </div>
      <div v-if="openingMsg" class="s" style="margin:6px 0" :style="{ color: openingMsg.includes('已保存') ? 'var(--success)' : 'var(--danger)' }">{{ openingMsg }}</div>
      <button class="btn btn-primary" style="margin-top:6px" :disabled="openingSaving" @click="saveOpening">{{ openingSaving ? '保存中…' : '保存期初余额' }}</button>
    </div>

    <div v-if="showForm" class="card" style="padding: 14px; margin-bottom: 14px">
      <div class="field"><label>科目编码</label><input v-model="form.code" placeholder="如 1003" /></div>
      <div class="field"><label>科目名称</label><input v-model="form.name" placeholder="如 其他货币资金" /></div>
      <div style="display: flex; gap: 10px">
        <div class="field" style="flex: 1"><label>类别</label>
          <select v-model="form.category">
            <option value="asset">资产</option>
            <option value="liability">负债</option>
            <option value="equity">权益</option>
            <option value="cost">成本</option>
            <option value="pnl">损益</option>
          </select>
        </div>
        <div class="field" style="flex: 1"><label>余额方向</label>
          <select v-model="form.direction">
            <option value="debit">借方</option>
            <option value="credit">贷方</option>
          </select>
        </div>
      </div>
      <div v-if="msg" class="s" style="color: var(--danger); margin: 8px 0">{{ msg }}</div>
      <button class="btn btn-primary" style="margin-top: 10px" :disabled="submitting" @click="submit">{{ submitting ? '保存中…' : '保存科目' }}</button>
    </div>

    <div v-for="g in groups" :key="g.category">
      <div class="section-title">{{ g.name }} <span class="more">{{ g.list.length }} 个</span></div>
      <div class="card" style="padding: 6px 14px">
        <div v-for="a in g.list" :key="a.id" class="row-kv">
          <span>{{ a.code }} {{ a.name }} <span v-if="a.is_system" class="tag mute" style="margin-left: 6px">系统</span></span>
          <span class="v">{{ a.direction === 'debit' ? '借' : '贷' }}</span>
        </div>
      </div>
    </div>
  </div>
</template>
