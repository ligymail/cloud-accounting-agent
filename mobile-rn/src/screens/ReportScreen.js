import React, { useEffect, useMemo, useState } from 'react'
import { Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import {
  Bar,
  Card,
  Collapsible,
  Empty,
  NavBar,
  ScreenScroll,
  Seg,
  Tag,
  tx,
} from '../components/ui'
import { PeriodPicker } from '../components/PeriodPicker'
import { C } from '../theme'
import { fmt, monthLabel } from '../utils'

export default function ReportScreen() {
  const { tenantId, period, openSub, uiMode, dataVersion } = useApp()
  const [seg, setSeg] = useState('income')
  const [scope, setScope] = useState('month')
  const [loading, setLoading] = useState(false)
  const [income, setIncome] = useState(null)
  const [balance, setBalance] = useState(null)
  const [cash, setCash] = useState(null)

  const labels =
    uiMode === 'pro'
      ? { title: '报表', income: '利润表', balance: '资产负债表', cash: '现金流量' }
      : { title: '经营报表', income: '赚了多少', balance: '家底', cash: '钱的去向' }

  const range = useMemo(() => {
    const p = period || ''
    const year = Number(p.slice(0, 4))
    const month = Number(p.slice(5, 7))
    if (scope === 'year') return { start: `${year}-01`, end: `${year}-12` }
    if (scope === 'quarter') {
      const qStart = Math.floor((month - 1) / 3) * 3 + 1
      return {
        start: `${year}-${String(qStart).padStart(2, '0')}`,
        end: `${year}-${String(qStart + 2).padStart(2, '0')}`,
      }
    }
    return { start: p, end: p }
  }, [period, scope])

  const scopeLabel =
    scope === 'year'
      ? `${range.start.slice(0, 4)} 年`
      : scope === 'quarter'
      ? `${range.start.slice(0, 4)} 年 ${range.start.slice(5, 7)}–${range.end.slice(5, 7)} 月`
      : monthLabel(period)

  useEffect(() => {
    let alive = true
    setLoading(true)
    Promise.all([
      api.incomeStatement(tenantId, range),
      api.balanceSheet(tenantId, range.end),
      api.cashflow(tenantId, range),
    ])
      .then(([inc, bal, cf]) => {
        if (!alive) return
        setIncome(inc)
        setBalance(bal)
        setCash(cf)
      })
      .catch(() => {})
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [tenantId, range, dataVersion])

  const expenseBreakdown = useMemo(() => {
    if (!income) return []
    const rows = [
      { name: '税金及附加', amount: income.tax_surcharge },
      { name: '销售费用', amount: income.selling },
      { name: '管理费用', amount: income.admin },
      { name: '财务费用', amount: income.finance },
    ].filter((r) => r.amount > 0)
    const total = rows.reduce((s, r) => s + r.amount, 0) || 1
    return rows.map((r) => ({ ...r, pct: Math.round((r.amount / total) * 100) }))
  }, [income])

  return (
    <ScreenScroll>
      <NavBar
        title={labels.title}
        right={
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
            {uiMode === 'pro' ? <Tag tone="info" onPress={() => openSub('close')}>月末结账</Tag> : null}
            <PeriodPicker />
          </View>
        }
      />

      <Seg
        options={[
          { value: 'month', label: '本月' },
          { value: 'quarter', label: '本季' },
          { value: 'year', label: '本年' },
        ]}
        value={scope}
        onChange={setScope}
        style={{ marginBottom: 8 }}
      />
      <Seg
        options={[
          { value: 'income', label: labels.income },
          { value: 'balance', label: labels.balance },
          { value: 'cash', label: labels.cash },
        ]}
        value={seg}
        onChange={setSeg}
      />

      <Text style={tx(12, C.text3, '400', { marginTop: 4, marginBottom: 10 })}>统计范围：{scopeLabel}</Text>

      {loading ? (
        <Empty>加载中…</Empty>
      ) : seg === 'income' && income ? (
        <>
          <Card style={{ padding: 18, marginBottom: 10 }}>
            <Text style={tx(12, C.text3)}>这段时间净赚</Text>
            <Text style={tx(32, C.cyan, '800', { fontFamily: C.fontNum, marginTop: 7, letterSpacing: -1 })}>
              {fmt(income.net_profit)}
            </Text>
            <Text style={tx(12, C.cyan, '400', { marginTop: 6 })}>收入减去成本、费用和税费</Text>
          </Card>

          <Card style={{ padding: 15, marginBottom: 12 }}>
            <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginBottom: 12 }}>
              <Text style={tx(14, C.text, '700')}>钱花在哪了</Text>
              <Text style={tx(11, C.text3)}>费用</Text>
            </View>
            {expenseBreakdown.length ? (
              expenseBreakdown.map((e) => (
                <View key={e.name} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: 10 }}>
                  <Text style={tx(12, C.text2, '400', { width: 72 })}>{e.name}</Text>
                  <Bar pct={e.pct} height={10} />
                  <Text style={tx(11, C.text3, '400', { fontFamily: C.fontNum })}>{fmt(e.amount)}</Text>
                </View>
              ))
            ) : (
              <Text style={tx(12, C.text3)}>暂无费用</Text>
            )}
          </Card>

          <Collapsible title="查看会计明细（专业）" defaultOpen={uiMode === 'pro'}>
            <ReportTable
              head={['项目', '金额']}
              rows={[
                ['一、营业收入', fmt(income.revenue)],
                ['减：营业成本', fmt(income.cost)],
                ['减：税金及附加', fmt(income.tax_surcharge)],
                ['减：销售费用', fmt(income.selling)],
                ['减：管理费用', fmt(income.admin)],
                ['减：财务费用', fmt(income.finance)],
                ['二、营业利润', fmt(income.operating_profit)],
                ['加：营业外收入', fmt(income.non_op_income)],
                ['减：营业外支出', fmt(income.non_op_expense)],
                ['三、利润总额', fmt(income.total_profit)],
                ['减：所得税费用', fmt(income.income_tax)],
              ]}
              total={['净利润', fmt(income.net_profit)]}
            />
          </Collapsible>
        </>
      ) : seg === 'balance' && balance ? (
        <>
          <Card style={{ padding: 18, marginBottom: 10 }}>
            <Text style={tx(12, C.text3)}>公司现在有多少家底</Text>
            <Text style={tx(32, C.cyan, '800', { fontFamily: C.fontNum, marginTop: 7, letterSpacing: -1 })}>
              {fmt(balance.assets_total)}
            </Text>
            <Text style={tx(12, C.cyan, '400', { marginTop: 6 })}>资产合计，减去欠款才是真正属于你的</Text>
          </Card>

          <Collapsible title="查看家底明细（专业）" defaultOpen={uiMode === 'pro'}>
            <ReportTable
              head={['资产', '金额']}
              rows={balance.assets.map((r) => [r.name, fmt(r.closing)])}
              total={['资产合计', fmt(balance.assets_total)]}
            />
            <ReportTable
              head={['负债及所有者权益', '金额']}
              rows={[
                ...balance.liabilities.map((r) => [r.name, fmt(r.closing)]),
                ['负债合计', fmt(balance.liabilities_total)],
                ...balance.equity.map((r) => [r.name, fmt(r.closing)]),
              ]}
              total={['负债及权益合计', fmt(balance.liabilities_equity_total)]}
            />
            <Card style={{ padding: 10, flexDirection: 'row', justifyContent: 'space-between', marginBottom: 12 }}>
              <Text style={tx(12, C.text2)}>试算平衡</Text>
              <Text style={tx(12, balance.balanced ? C.success : C.danger, '600')}>
                {balance.balanced ? '平衡' : '不平衡'}
              </Text>
            </Card>
          </Collapsible>
        </>
      ) : seg === 'cash' && cash ? (
        <>
          <Card style={{ padding: 18, marginBottom: 10 }}>
            <Text style={tx(12, C.text3)}>手头现金变化</Text>
            <Text style={tx(32, C.cyan, '800', { fontFamily: C.fontNum, marginTop: 7, letterSpacing: -1 })}>
              {fmt(cash.net_increase)}
            </Text>
            <Text style={tx(12, C.cyan, '400', { marginTop: 6 })}>实际收到和付出去的钱</Text>
          </Card>

          <Collapsible title="查看现金明细（专业）" defaultOpen={uiMode === 'pro'}>
            <ReportTable
              head={['项目', '金额']}
              rows={[
                ['经营活动现金流入', fmt(cash.operating.inflow)],
                ['经营活动现金流出', fmt(cash.operating.outflow)],
                ['经营活动净现金流', fmt(cash.operating.net)],
                ['投资活动净现金流', fmt(cash.investing.net)],
                ['筹资活动净现金流', fmt(cash.financing.net)],
                ['期初现金余额', fmt(cash.opening_cash)],
                ['期末现金余额', fmt(cash.closing_cash)],
              ]}
              total={['现金净增加额', fmt(cash.net_increase)]}
            />
          </Collapsible>
          <Card style={{ padding: 14 }}>
            <Text style={tx(13, C.text2, '400', { lineHeight: 21 })}>
              只统计公司实际收到和实际付出去的钱；账户之间互转不算收支。
            </Text>
          </Card>
        </>
      ) : (
        <Empty>暂无数据</Empty>
      )}

      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginTop: 20, marginBottom: 12, marginHorizontal: 2 }}>
        <Text style={tx(15, C.text, '700')}>员工费用</Text>
        <Tag tone="info" onPress={() => openSub('emp-expense')}>查看汇总</Tag>
      </View>
      <Card style={{ padding: 14 }}>
        <Text style={tx(13, C.text3)}>按员工维度统计费用，点击查看详情。</Text>
      </Card>
    </ScreenScroll>
  )
}

function ReportTable({ head, rows, total }) {
  return (
    <Card style={{ overflow: 'hidden', marginBottom: 12 }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 11, paddingHorizontal: 14, backgroundColor: C.surface2 }}>
        <Text style={tx(13, C.text, '700')}>{head[0]}</Text>
        <Text style={tx(13, C.text, '700')}>{head[1]}</Text>
      </View>
      {rows.map((r, i) => (
        <View
          key={i}
          style={{
            flexDirection: 'row',
            justifyContent: 'space-between',
            paddingVertical: 11,
            paddingHorizontal: 14,
            borderBottomWidth: 1,
            borderBottomColor: C.border,
          }}
        >
          <Text style={tx(13, C.text2, '400', { flex: 1, paddingRight: 8 })}>{r[0]}</Text>
          <Text style={tx(13, C.text, '600', { fontFamily: C.fontNum })}>{r[1]}</Text>
        </View>
      ))}
      {total ? (
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 11, paddingHorizontal: 14 }}>
          <Text style={tx(13, C.text, '700')}>{total[0]}</Text>
          <Text style={tx(13, C.cyan, '700', { fontFamily: C.fontNum })}>{total[1]}</Text>
        </View>
      ) : null}
    </Card>
  )
}
