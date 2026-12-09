import React, { useEffect, useState } from 'react'
import { Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import { Card, Empty, Loading, ScreenScroll, SubHeader, tx } from '../components/ui'
import { PeriodPicker } from '../components/PeriodPicker'
import { C } from '../theme'
import { fmt } from '../utils'

function show(v) {
  const n = Number(v || 0)
  if (!n) return '0.00'
  return n > 0 ? `借 ${fmt(n)}` : `贷 ${fmt(-n)}`
}

export default function AccountBalanceScreen() {
  const { tenantId, period } = useApp()
  const [rows, setRows] = useState([])
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    if (!tenantId) return
    let alive = true
    setLoading(true)
    api
      .accountBalances(tenantId, period)
      .then((res) => alive && setRows(res.rows || []))
      .catch(() => {})
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [tenantId, period])

  return (
    <ScreenScroll>
      <SubHeader title="科目余额表" right={<PeriodPicker />} />

      <Card
        style={{
          paddingVertical: 10,
          paddingHorizontal: 14,
          marginBottom: 12,
        }}
      >
        <Text style={tx(12, C.text3, '400', { lineHeight: 19 })}>
          期初 = 期初余额 + 以前期间累计发生额；期末 = 期初 + 本期借方 − 本期贷方。
        </Text>
      </Card>

      {loading ? (
        <Loading />
      ) : rows.length ? (
        rows.map((r) => (
          <Card
            key={r.code}
            style={{ paddingVertical: 12, paddingHorizontal: 14, marginBottom: 8 }}
          >
            <View
              style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'baseline' }}
            >
              <Text style={tx(14, C.text, '600')}>{r.name}</Text>
              <Text style={tx(11, C.text3, '400', { fontFamily: C.fontNum })}>{r.code}</Text>
            </View>
            <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>
              <View style={{ flex: 1 }}>
                <Text style={tx(12, C.text3)}>期初</Text>
                <Text style={tx(12, C.text, '400', { fontFamily: C.fontNum })} numberOfLines={1}>
                  {show(r.opening)}
                </Text>
              </View>
              <View style={{ flex: 1 }}>
                <Text style={tx(12, C.text3)}>本期借方</Text>
                <Text style={tx(12, C.text, '400', { fontFamily: C.fontNum })} numberOfLines={1}>
                  {fmt(r.debit)}
                </Text>
              </View>
              <View style={{ flex: 1 }}>
                <Text style={tx(12, C.text3)}>本期贷方</Text>
                <Text style={tx(12, C.text, '400', { fontFamily: C.fontNum })} numberOfLines={1}>
                  {fmt(r.credit)}
                </Text>
              </View>
            </View>
            <View
              style={{
                flexDirection: 'row',
                justifyContent: 'space-between',
                alignItems: 'center',
                marginTop: 8,
                paddingTop: 8,
                borderTopWidth: 1,
                borderTopColor: C.border,
                borderStyle: 'dashed',
              }}
            >
              <Text style={tx(12, C.text3)}>期末余额</Text>
              <Text style={tx(14, C.text, '600', { fontFamily: C.fontNum })}>
                {show(r.closing)}
              </Text>
            </View>
          </Card>
        ))
      ) : (
        <Empty>本期暂无发生额</Empty>
      )}
    </ScreenScroll>
  )
}
