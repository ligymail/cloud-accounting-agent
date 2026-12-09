import React, { useEffect, useMemo, useState } from 'react'
import { Pressable, RefreshControl, Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import { Card, Empty, NavBar, ScreenScroll, Tag, tx } from '../components/ui'
import { PeriodPicker } from '../components/PeriodPicker'
import { C } from '../theme'
import { currentPeriod, fmt, fmtNum } from '../utils'

export default function FlowScreen() {
  const { tenantId, period, setPeriod, openSub, dataVersion, dialog, bumpData } = useApp()
  const thisMonth = currentPeriod()
  const [vouchers, setVouchers] = useState([])
  const [refreshing, setRefreshing] = useState(false)

  useEffect(() => {
    let alive = true
    api.listVouchers(tenantId).then((v) => alive && setVouchers(v)).catch(() => {})
    return () => {
      alive = false
    }
  }, [tenantId, dataVersion])

  const onRefresh = async () => {
    setRefreshing(true)
    try {
      setVouchers(await api.listVouchers(tenantId))
    } catch (e) {
      // 忽略刷新失败
    } finally {
      setRefreshing(false)
    }
  }

  async function removeVoucher(it) {
    const ok = await dialog.confirm(
      `删除 ${it.voucher_no}？`,
      '删除后该凭证及其分录、附件将被移除，且不可恢复。'
    )
    if (!ok) return
    try {
      await api.deleteVoucher(it.id)
      setVouchers((vs) => vs.filter((v) => v.id !== it.id))
      bumpData()
    } catch (e) {
      dialog.alert('删除失败', e.message)
    }
  }

  const items = useMemo(
    () => vouchers.filter((v) => v.period === period),
    [vouchers, period]
  )

  const cash = (v) =>
    v.entries.reduce(
      (s, e) => (e.account_code === '1002' ? s + (e.direction === 'debit' ? e.amount : -e.amount) : s),
      0
    )

  const summary = useMemo(() => {
    let inflow = 0
    let outflow = 0
    for (const v of items) {
      const c = cash(v)
      if (c > 0) inflow += c
      else if (c < 0) outflow += -c
    }
    return { inflow, outflow, net: inflow - outflow }
  }, [items])

  const groups = useMemo(() => {
    const map = {}
    for (const v of items) {
      const c = cash(v)
      if (!map[v.voucher_date]) map[v.voucher_date] = []
      map[v.voucher_date].push({ ...v, cash: c, cls: c > 0 ? 'in' : c < 0 ? 'out' : 'none' })
    }
    return Object.entries(map).sort((a, b) => (a[0] < b[0] ? 1 : -1))
  }, [items])

  function shift(dir) {
    const [year, month] = period.split('-').map(Number)
    const target = new Date(year, month - 1 + dir, 1)
    const next = `${target.getFullYear()}-${String(target.getMonth() + 1).padStart(2, '0')}`
    const now = new Date()
    const current = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`
    if (next > current) return
    setPeriod(next)
  }

  return (
    <ScreenScroll
      refreshControl={
        <RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor={C.cyan} />
      }
    >
      <NavBar title="流水" right={<Tag tone="info" onPress={() => openSub('emp-expense')}>员工汇总</Tag>} />

      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 16, marginBottom: 12 }}>
        <Arrow label="‹" onPress={() => shift(-1)} />
        <PeriodPicker />
        <Arrow label="›" onPress={() => shift(1)} />
      </View>

      <View style={{ flexDirection: 'row', gap: 10, marginBottom: 14 }}>
        <Sum label="本月收入" value={fmt(summary.inflow)} color={C.success} />
        <Sum label="本月支出" value={fmt(summary.outflow)} />
        <Sum label="净流入" value={fmt(summary.net)} color={C.cyan} />
      </View>

      {groups.length ? (
        groups.map(([date, list]) => (
          <View key={date}>
            <Text style={tx(12, C.text3, '400', { fontFamily: C.fontNum, marginTop: 14, marginBottom: 8, marginHorizontal: 2 })}>
              {date.slice(5)}
            </Text>
            {list.map((it) => {
              const isIn = it.cls === 'in'
              const isOut = it.cls === 'out'
              const amount = it.cash || it.entries.filter((e) => e.direction === 'debit').reduce((s, e) => s + e.amount, 0)
              return (
                <Pressable
                  key={it.id}
                  onPress={() => openSub('voucher', { id: it.id })}
                  onLongPress={() => {
                    if (it.period === thisMonth) removeVoucher(it)
                  }}
                >
                  <Card style={{ flexDirection: 'row', alignItems: 'center', gap: 11, paddingVertical: 11, paddingHorizontal: 13, marginBottom: 8 }}>
                    <View
                      style={{
                        width: 34,
                        height: 34,
                        borderRadius: 10,
                        backgroundColor: isIn ? C.successBg : isOut ? C.surface2 : C.infoBg,
                        alignItems: 'center',
                        justifyContent: 'center',
                      }}
                    >
                      <Text style={tx(13, isIn ? C.success : isOut ? C.text2 : C.info, '700')}>
                        {isIn ? '收' : isOut ? '支' : '记'}
                      </Text>
                    </View>
                    <View style={{ flex: 1, minWidth: 0 }}>
                      <Text style={tx(13.5, C.text, '600')} numberOfLines={1}>{it.summary || it.voucher_no}</Text>
                      <Text style={tx(11, C.text3, '400', { marginTop: 2 })}>
                        {it.voucher_no} · {it.entries.length} 条分录
                      </Text>
                    </View>
                    <Text style={tx(14, isIn ? C.success : C.text, '700', { fontFamily: C.fontNum })}>
                      {it.cash > 0 ? '+' : it.cash < 0 ? '-' : ''}
                      {fmtNum(Math.abs(amount))}
                    </Text>
                    {it.period === thisMonth ? (
                      <Pressable onPress={() => removeVoucher(it)} hitSlop={10} style={{ paddingLeft: 8 }}>
                        <Text style={tx(11, C.danger, '600')}>删除</Text>
                      </Pressable>
                    ) : null}
                  </Card>
                </Pressable>
              )
            })}
          </View>
        ))
      ) : (
        <Empty>暂无流水记录</Empty>
      )}
    </ScreenScroll>
  )
}

function Arrow({ label, onPress }) {
  return (
    <Pressable
      onPress={onPress}
      style={{
        width: 30,
        height: 30,
        borderRadius: 9,
        backgroundColor: C.surface2,
        borderWidth: 1,
        borderColor: C.border,
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <Text style={tx(18, C.text2)}>{label}</Text>
    </Pressable>
  )
}

function Sum({ label, value, color = C.text }) {
  return (
    <Card style={{ flex: 1, padding: 12 }}>
      <Text style={tx(16, color, '800', { fontFamily: C.fontNum })} numberOfLines={1} adjustsFontSizeToFit>
        {value}
      </Text>
      <Text style={tx(11, C.text3, '400', { marginTop: 3 })}>{label}</Text>
    </Card>
  )
}
