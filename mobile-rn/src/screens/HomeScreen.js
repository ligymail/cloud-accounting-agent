import React, { useEffect, useState } from 'react'
import { Pressable, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import { Card, NavBar, ScreenScroll, SectionTitle, Tag, Bar, tx } from '../components/ui'
import { C } from '../theme'
import { fmt, monthLabel } from '../utils'
import { Text } from 'react-native'

const EXPENSE_GROUPS = [
  { codes: ['6401'], name: '营业成本', friendly: '进货 / 成本' },
  { codes: ['6601'], name: '销售费用', friendly: '推广销售' },
  { codes: ['6602'], name: '管理费用', friendly: '日常管理' },
  { codes: ['6603'], name: '财务费用', friendly: '利息手续费' },
  { codes: ['6403'], name: '税金及附加', friendly: '税费' },
]

export default function HomeScreen() {
  const { tenantId, period, openSub, goTab, uiMode, dataVersion } = useApp()
  const [tenant, setTenant] = useState({ name: '我的企业' })
  const [dash, setDash] = useState({
    revenue: 0,
    expense: 0,
    net_profit: 0,
    cashflow: 0,
    tax_payable: 0,
    pending_confirm: 0,
    tax_risks: 0,
  })
  const [breakdown, setBreakdown] = useState([])

  useEffect(() => {
    let alive = true
    api.getTenant(tenantId).then((t) => alive && setTenant(t)).catch(() => {})
    api.getDashboard(tenantId, period).then((d) => alive && setDash(d)).catch(() => {})
    api
      .listVouchers(tenantId)
      .then((vs) => {
        if (!alive) return
        const map = {}
        for (const v of vs) {
          if (v.period !== period) continue
          for (const e of v.entries) {
            if (e.direction !== 'debit') continue
            const g = EXPENSE_GROUPS.find((x) => x.codes.includes(e.account_code))
            if (!g) continue
            map[g.name] = (map[g.name] || 0) + e.amount
          }
        }
        const total = Object.values(map).reduce((s, x) => s + x, 0) || 1
        setBreakdown(
          Object.entries(map)
            .map(([name, amount]) => ({
              name,
              friendly: EXPENSE_GROUPS.find((g) => g.name === name)?.friendly || name,
              amount,
              pct: Math.round((amount / total) * 100),
            }))
            .sort((a, b) => b.amount - a.amount)
        )
      })
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [tenantId, period, dataVersion])

  return (
    <ScreenScroll>
      <NavBar
        title={tenant.name}
        right={<Tag tone="high">经营良好</Tag>}
      />

      <Card style={{ padding: 18, marginBottom: 12 }}>
        <Text style={tx(12, C.text3)}>本月净赚</Text>
        <Text style={tx(32, C.cyan, '800', { fontFamily: C.fontNum, marginTop: 7, letterSpacing: -1 })}>
          {fmt(dash.net_profit)}
        </Text>
        <Text style={tx(12, C.cyan, '400', { marginTop: 6 })}>收入减支出，按实际业务实时计算</Text>
      </Card>

      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginBottom: 12 }}>
        <Kpi label="本月收入" value={fmt(dash.revenue)} hint="客户给的钱" hintColor={C.success} />
        <Kpi label="本月支出" value={fmt(dash.expense)} hint="花出去的钱" hintColor={C.danger} />
        <Kpi label="手头现金" value={fmt(dash.cashflow)} hint="银行存款净增减" valueColor={C.cyan} hintColor={C.success} />
        <Kpi label="待缴税" value={fmt(dash.tax_payable)} hint="估算还要交的税" valueColor={C.warning} />
      </View>

      <ChartCard title="收入与支出" legend="收入 / 支出">
        <LegendBar label="收入" amount={fmt(dash.revenue)} pct={dash.revenue > 0 ? 100 : 0} />
        <LegendBar
          label="支出"
          amount={fmt(dash.expense)}
          pct={dash.revenue > 0 ? Math.min(100, (dash.expense / dash.revenue) * 100) : 0}
          color="rgba(148,163,184,0.4)"
        />
      </ChartCard>

      <ChartCard title="钱花在哪了" legend="本月支出">
        {breakdown.length ? (
          breakdown.map((e) => (
            <View key={e.name} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 10 }}>
              <Text style={tx(12, C.text2, '400', { width: 72 })} numberOfLines={1}>
                {uiMode === 'pro' ? e.name : e.friendly}
              </Text>
              <Bar pct={e.pct} height={10} />
              <Text style={tx(11, C.text3, '400', { fontFamily: C.fontNum })}>{fmt(e.amount)}</Text>
            </View>
          ))
        ) : (
          <Text style={tx(12, C.text3)}>本月暂无费用发生</Text>
        )}
      </ChartCard>

      <SectionTitle>今日提醒</SectionTitle>

      <Remind
        icon={dash.pending_confirm ? '!' : '✓'}
        bg={dash.pending_confirm ? C.warningBg : C.successBg}
        fg={dash.pending_confirm ? C.warning : C.success}
        title={dash.pending_confirm ? `${dash.pending_confirm} 笔账待确认` : '没有待确认的账'}
        sub={dash.pending_confirm ? '点击核对，确认后自动入账' : '所有账都记好了'}
        onPress={() => goTab('book')}
      />
      <Remind
        icon="税"
        bg={C.dangerBg}
        fg={C.danger}
        title="增值税申报"
        sub={`${monthLabel(period)} · 算税后导出申报表`}
        onPress={() => goTab('tax')}
      />
      <Remind
        icon={dash.tax_risks ? '!' : '✓'}
        bg={dash.tax_risks ? C.dangerBg : C.infoBg}
        fg={dash.tax_risks ? C.danger : C.cyan}
        title={dash.tax_risks ? `${dash.tax_risks} 项税务风险提示` : '暂无税务风险'}
        sub="查看风险中心"
        onPress={() => openSub('risk')}
      />
      <Remind
        icon="检"
        bg={C.infoBg}
        fg={C.cyan}
        title="会计帮我检查"
        sub="看看账目有没有要处理的问题"
        onPress={() => openSub('review')}
      />
    </ScreenScroll>
  )
}

function Kpi({ label, value, hint, valueColor = C.text, hintColor = C.text3 }) {
  return (
    <Card style={{ width: '48%', flexGrow: 1, paddingVertical: 13, paddingHorizontal: 14 }}>
      <Text style={tx(12, C.text3)}>{label}</Text>
      <Text style={tx(19, valueColor, '700', { fontFamily: C.fontNum, marginTop: 5 })} numberOfLines={1} adjustsFontSizeToFit>
        {value}
      </Text>
      <Text style={tx(11, hintColor, '400', { marginTop: 3 })}>{hint}</Text>
    </Card>
  )
}

function ChartCard({ title, legend, children }) {
  return (
    <Card style={{ padding: 15, marginBottom: 12 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
        <Text style={tx(14, C.text, '700')}>{title}</Text>
        <Text style={tx(11, C.text3)}>{legend}</Text>
      </View>
      {children}
    </Card>
  )
}

function LegendBar({ label, amount, pct, color = ['#22d3ee', '#3b82f6'] }) {
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 10 }}>
      <Text style={tx(12, C.text2, '400', { width: 40 })}>{label}</Text>
      <Bar pct={pct} height={12} color={color} />
      <Text style={tx(11, C.text3, '400', { fontFamily: C.fontNum })}>{amount}</Text>
    </View>
  )
}

function Remind({ icon, bg, fg, title, sub, onPress }) {
  return (
    <Pressable onPress={onPress}>
      <Card style={{ paddingVertical: 13, paddingHorizontal: 14, marginBottom: 10, flexDirection: 'row', alignItems: 'center', gap: 11 }}>
        <View style={{ width: 34, height: 34, borderRadius: 11, backgroundColor: bg, alignItems: 'center', justifyContent: 'center' }}>
          <Text style={tx(13, fg, '700')}>{icon}</Text>
        </View>
        <View style={{ flex: 1 }}>
          <Text style={tx(13.5, C.text, '600')}>{title}</Text>
          <Text style={tx(11.5, C.text3, '400', { marginTop: 2 })}>{sub}</Text>
        </View>
        <Text style={tx(18, C.text3)}>›</Text>
      </Card>
    </Pressable>
  )
}
