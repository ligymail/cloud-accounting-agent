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
      <span class="tag info" style="cursor: pointer" @click="showForm = !showForm">＋ 新增科目</span>
    </SubHeader>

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
