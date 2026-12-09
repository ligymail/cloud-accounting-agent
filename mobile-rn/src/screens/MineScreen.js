import React, { useEffect, useMemo, useState } from 'react'
import { Pressable, Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import { Btn, Card, NavBar, ScreenScroll, tx } from '../components/ui'
import { C } from '../theme'

const MENUS = [
  { key: 'company', label: '企业档案', sub: '税号 · 行业 · 会计准则 · 纳税人类型', ico: '🏢', bg: C.infoBg, fg: C.info },
  { key: 'periods', label: '账簿设置', sub: '会计期间 · 月末结账', ico: '⚙️', bg: C.infoBg, fg: C.info },
  { key: 'accounts', label: '科目设置', sub: '会计科目 · 科目映射', ico: '🗂️', bg: C.surface2, fg: C.text2 },
  { key: 'balances', label: '科目余额表', sub: '期初 · 本期发生 · 期末', ico: '📊', bg: C.surface2, fg: C.text2 },
  { key: 'bankrecon', label: '银行对账', sub: '流水入账 · 自动生成凭证', ico: '🏦', bg: C.infoBg, fg: C.info },
  { key: 'ledger', label: '分户账', sub: '科目 · 往来单位明细账', ico: '📒', bg: C.surface2, fg: C.text2 },
  { key: 'receivable', label: '往来款催收', sub: '账龄分析 · 逾期提醒', ico: '⏰', bg: C.dangerBg, fg: C.danger },
  { key: 'payroll', label: '工资薪金', sub: '工资表 · 个税计算', ico: '💼', bg: C.successBg, fg: C.success },
  { key: 'assets', label: '固定资产', sub: '资产卡片 · 折旧', ico: '🏭', bg: C.surface2, fg: C.text2 },
  { key: 'members', label: '操作员与权限', sub: '管理员 · 会计 · 员工', ico: '👥', bg: C.infoBg, fg: C.info },
  { key: 'logs', label: '操作日志', sub: '凭证操作 · 档案变更记录', ico: '📝', bg: C.surface2, fg: C.text2 },
  { key: 'review', label: '会计复核', sub: '检查账目 · 白话提示', ico: '🔍', bg: C.infoBg, fg: C.info },
  { key: 'kb', label: '财务知识库', sub: '财税政策 · 常见问答', ico: '📚', bg: C.infoBg, fg: C.cyan },
]

const PRO_KEYS = ['accounts', 'balances', 'ledger', 'periods']

export default function MineScreen() {
  const { tenantId, userName, userRole, uiMode, setUiMode, openSub, logout } = useApp()
  const [tenant, setTenant] = useState({ name: '' })

  useEffect(() => {
    let alive = true
    api.getTenant(tenantId).then((t) => alive && setTenant(t)).catch(() => {})
    return () => {
      alive = false
    }
  }, [tenantId])

  const isOwner = (userRole || 'owner') === 'owner'
  const menus = useMemo(
    () =>
      MENUS.filter(
        (m) => (uiMode !== 'boss' || !PRO_KEYS.includes(m.key)) && (m.key !== 'logs' || isOwner)
      ),
    [uiMode, isOwner]
  )

  return (
    <ScreenScroll>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 13, paddingVertical: 16, paddingHorizontal: 4 }}>
        <View style={{ width: 52, height: 52, borderRadius: 16, backgroundColor: C.brand, alignItems: 'center', justifyContent: 'center' }}>
          <Text style={tx(20, '#04101e', '800')}>{String(userName || '管').slice(0, 1)}</Text>
        </View>
        <View>
          <Text style={tx(16, C.text, '700')}>{userName}</Text>
          <Text style={tx(12, C.text3, '400', { marginTop: 3 })}>{tenant.name || '我的企业'} · 管理员</Text>
        </View>
      </View>

      <Card style={{ padding: 14, marginBottom: 12, flexDirection: 'row', alignItems: 'center', gap: 10 }}>
        <View style={{ flex: 1 }}>
          <Text style={tx(14, C.text, '600')}>{uiMode === 'boss' ? '老板模式' : '会计模式'}</Text>
          <Text style={tx(12, C.text3, '400', { marginTop: 3, lineHeight: 18 })}>
            {uiMode === 'boss'
              ? '用业务语言记账，借贷、科目、结账等专业操作已隐藏'
              : '显示科目、借贷、结账等专业功能'}
          </Text>
        </View>
        <Btn variant="soft" size="sm" onPress={() => setUiMode(uiMode === 'boss' ? 'pro' : 'boss')}>
          {uiMode === 'boss' ? '切换会计模式' : '切换老板模式'}
        </Btn>
      </Card>

      <Card style={{ overflow: 'hidden', marginBottom: 12 }}>
        {menus.map((m, i) => (
          <Pressable
            key={m.key}
            onPress={() => openSub(m.key)}
            style={{
              flexDirection: 'row',
              alignItems: 'center',
              gap: 12,
              padding: 14,
              borderBottomWidth: i === menus.length - 1 ? 0 : 1,
              borderBottomColor: C.border,
            }}
          >
            <View style={{ width: 38, height: 38, borderRadius: 12, backgroundColor: m.bg, alignItems: 'center', justifyContent: 'center' }}>
              <Text style={{ fontSize: 16 }}>{m.ico}</Text>
            </View>
            <View style={{ flex: 1 }}>
              <Text style={tx(14, C.text, '600')}>{m.label}</Text>
              <Text style={tx(11.5, C.text3, '400', { marginTop: 2 })}>{m.sub}</Text>
            </View>
            <Text style={tx(18, C.text3)}>›</Text>
          </Pressable>
        ))}
      </Card>

      <Btn variant="ghost" onPress={logout} style={{ marginTop: 16 }}>
        退出登录
      </Btn>
    </ScreenScroll>
  )
}
