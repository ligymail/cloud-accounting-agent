<script setup>
import { computed, inject, onMounted, ref } from 'vue'
import { api } from '../api'

const logout = inject('logout')
const openSub = inject('openSub')
const tenantId = inject('tenantId')
const uiMode = inject('uiMode')
const setUiMode = inject('setUiMode')

const tenant = ref({ name: '' })
const userName = ref(localStorage.getItem('user_name') || '管理员')

const menus = [
  { key: 'company', label: '企业档案', sub: '税号 · 行业 · 会计准则 · 纳税人类型', ico: '🏢', color: 'var(--info-bg)', fg: 'var(--info)' },
  { key: 'periods', label: '账簿设置', sub: '会计期间 · 月末结账', ico: '⚙️', color: 'var(--info-bg)', fg: 'var(--info)' },
  { key: 'accounts', label: '科目设置', sub: '会计科目 · 科目映射', ico: '🗂️', color: 'var(--surface-2)', fg: 'var(--text-2)' },
  { key: 'balances', label: '科目余额表', sub: '期初 · 本期发生 · 期末', ico: '📊', color: 'var(--surface-2)', fg: 'var(--text-2)' },
  { key: 'bankrecon', label: '银行对账', sub: '流水入账 · 自动生成凭证', ico: '🏦', color: 'var(--info-bg)', fg: 'var(--info)' },
  { key: 'ledger', label: '分户账', sub: '科目 · 往来单位明细账', ico: '📒', color: 'var(--surface-2)', fg: 'var(--text-2)' },
  { key: 'receivable', label: '往来款催收', sub: '账龄分析 · 逾期提醒', ico: '⏰', color: 'var(--danger-bg)', fg: 'var(--danger)' },
  { key: 'payroll', label: '工资薪金', sub: '工资表 · 个税计算', ico: '💼', color: 'var(--success-bg)', fg: 'var(--success)' },
  { key: 'assets', label: '固定资产', sub: '资产卡片 · 折旧', ico: '🏭', color: 'var(--surface-2)', fg: 'var(--text-2)' },
  { key: 'members', label: '操作员与权限', sub: '管理员 · 会计 · 员工', ico: '👥', color: 'var(--info-bg)', fg: 'var(--info)' },
  { key: 'logs', label: '操作日志', sub: '凭证操作 · 档案变更记录', ico: '📝', color: 'var(--surface-2)', fg: 'var(--text-2)' },
  { key: 'review', label: '会计复核', sub: '检查账目 · 白话提示', ico: '🔍', color: 'var(--info-bg)', fg: 'var(--info)' },
  { key: 'kb', label: '财务知识库', sub: '财税政策 · 常见问答', ico: '📚', color: 'var(--info-bg)', fg: 'var(--cyan)' },
]

const PRO_KEYS = ['accounts', 'balances', 'ledger', 'periods']
const isOwner = (localStorage.getItem('user_role') || 'owner') === 'owner'
const visibleMenus = computed(() =>
  menus.filter(
    (m) =>
      (uiMode.value !== 'boss' || !PRO_KEYS.includes(m.key)) &&
      (m.key !== 'logs' || isOwner)
  )
)

function toggleMode() {
  setUiMode(uiMode.value === 'boss' ? 'pro' : 'boss')
}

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

    <div class="card" style="padding: 14px; margin-bottom: 12px">
      <div style="display: flex; align-items: center; justify-content: space-between; gap: 10px">
        <div>
          <div style="font-size: 14px; font-weight: 600">{{ uiMode === 'boss' ? '老板模式' : '会计模式' }}</div>
          <div style="font-size: 12px; color: var(--text-3); margin-top: 3px; line-height: 1.5">
            {{ uiMode === 'boss' ? '用业务语言记账，借贷、科目、结账等专业操作已隐藏' : '显示科目、借贷、结账等专业功能' }}
          </div>
        </div>
        <button class="btn btn-soft btn-sm" style="white-space: nowrap" @click="toggleMode">
          {{ uiMode === 'boss' ? '切换会计模式' : '切换老板模式' }}
        </button>
      </div>
    </div>

    <div class="menu">
      <div v-for="m in visibleMenus" :key="m.key" class="menu-item" @click="openSub(m.key)">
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
