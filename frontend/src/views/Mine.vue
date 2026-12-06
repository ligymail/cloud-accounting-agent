<script setup>
import { inject, onMounted, ref } from 'vue'
import { api } from '../api'

const logout = inject('logout')
const openSub = inject('openSub')
const tenantId = inject('tenantId')

const tenant = ref({ name: '' })
const userName = ref(localStorage.getItem('user_name') || '管理员')

const menus = [
  { key: 'periods', label: '账簿设置', sub: '会计期间 · 月末结账', ico: '⚙️', color: 'var(--info-bg)', fg: 'var(--info)' },
  { key: 'accounts', label: '科目设置', sub: '会计科目 · 科目映射', ico: '🗂️', color: 'var(--surface-2)', fg: 'var(--text-2)' },
  { key: 'ledger', label: '分户账', sub: '科目 · 往来单位明细账', ico: '📒', color: 'var(--surface-2)', fg: 'var(--text-2)' },
  { key: 'receivable', label: '往来款催收', sub: '账龄分析 · 逾期提醒', ico: '⏰', color: 'var(--danger-bg)', fg: 'var(--danger)' },
  { key: 'payroll', label: '工资薪金', sub: '工资表 · 个税计算', ico: '💼', color: 'var(--success-bg)', fg: 'var(--success)' },
  { key: 'kb', label: '财务知识库', sub: '财税政策 · 常见问答', ico: '📚', color: 'var(--info-bg)', fg: 'var(--cyan)' },
]

onMounted(async () => {
  try {
    tenant.value = await api.getTenant(tenantId.value)
  } catch (e) {
    console.error(e)
  }
})
</script>

<template>
  <div>
    <div class="profile">
      <div class="avatar">{{ userName.slice(0, 1) }}</div>
      <div>
        <div class="p-name">{{ userName }}</div>
        <div class="p-sub">{{ tenant.name || '我的企业' }} · 管理员</div>
      </div>
    </div>

    <div class="menu">
      <div v-for="m in menus" :key="m.key" class="menu-item" @click="openSub(m.key)">
        <div class="mi-ic" :style="{ background: m.color, color: m.fg }">{{ m.ico }}</div>
        <div>
          <div class="mi-t">{{ m.label }}</div>
          <div class="mi-s">{{ m.sub }}</div>
        </div>
        <div class="mi-arrow">›</div>
      </div>
    </div>

    <button class="btn btn-ghost" style="margin-top: 16px" @click="logout">退出登录</button>
  </div>
</template>
