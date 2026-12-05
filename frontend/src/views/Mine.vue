<script setup>
import { inject, ref } from 'vue'

const logout = inject('logout')

const menus = [
  { label: '分户账', sub: '科目 · 往来单位明细账', ico: '📒' },
  { label: '往来款催收', sub: '账龄分析 · 逾期提醒', ico: '⏰' },
  { label: '工资管理', sub: '员工 · 工资表 · 个税', ico: '💼' },
  { label: '财务知识库', sub: '准则 · 政策 · 科目说明', ico: '📚' },
  { label: '账簿设置', sub: '会计期间 · 结账', ico: '⚙️' },
  { label: '科目设置', sub: '会计科目管理', ico: '🗂️' },
]

const tip = ref('')

function click(m) {
  tip.value = `${m.label} 功能开发中（数据模型与 API 已就绪）`
  setTimeout(() => (tip.value = ''), 2000)
}
</script>

<template>
  <div>
    <div class="topbar">
      <div>
        <div class="title">我的</div>
        <div class="sub">云账示例企业</div>
      </div>
    </div>

    <div class="card" style="padding: 6px 16px">
      <div v-for="(m, i) in menus" :key="i" class="row" style="cursor: pointer" @click="click(m)">
        <div class="ico" style="font-size: 20px">{{ m.ico }}</div>
        <div class="grow">
          <div class="t">{{ m.label }}</div>
          <div class="s">{{ m.sub }}</div>
        </div>
        <span style="color: var(--text-2)">›</span>
      </div>
    </div>

    <div v-if="tip" class="card" style="text-align: center; color: var(--cyan)">{{ tip }}</div>

    <button class="btn btn-ghost" style="margin-top: 16px" @click="logout">退出登录</button>
  </div>
</template>
