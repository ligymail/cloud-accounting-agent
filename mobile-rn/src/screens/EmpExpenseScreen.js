import React, { useEffect, useMemo, useState } from 'react'
import { Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import { Bar, Card, Empty, Loading, ScreenScroll, SectionTitle, SubHeader, Tag, tx } from '../components/ui'
import { C } from '../theme'
import { fmt, monthLabel } from '../utils'

export default function EmpExpenseScreen() {
  const { tenantId, period } = useApp()
  const [employees, setEmployees] = useState([])
  const [loading, setLoading] = useState(true)

  const total = useMemo(
    () => employees.reduce((s, e) => s + Number(e.salary_base || 0), 0),
    [employees]
  )

  const ranked = useMemo(
    () => [...employees].sort((a, b) => Number(b.salary_base || 0) - Number(a.salary_base || 0)),
    [employees]
  )

  useEffect(() => {
    let alive = true
    api
      .listEmployees(tenantId)
      .then((e) => alive && setEmployees(e || []))
      .catch(() => {})
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [tenantId])

  return (
    <ScreenScroll>
      <SubHeader title="员工费用汇总" right={<Tag tone="info">{monthLabel(period)}</Tag>} />

      <Card style={{ padding: 18, marginBottom: 12 }}>
        <Text style={tx(12, C.text3)}>本月员工费用合计</Text>
        <Text
          style={tx(32, C.cyan, '800', { fontFamily: C.fontNum, marginTop: 7, letterSpacing: -1 })}
          numberOfLines={1}
          adjustsFontSizeToFit
        >
          {fmt(total)}
        </Text>
        <Text style={tx(12, C.cyan, '400', { marginTop: 6 })}>
          {employees.length} 名员工 · 工资薪金
        </Text>
      </Card>

      <SectionTitle>按员工排行</SectionTitle>
      {loading ? (
        <Loading />
      ) : ranked.length ? (
        <Card style={{ overflow: 'hidden' }}>
          {ranked.map((e, i) => (
            <View
              key={e.id}
              style={{
                flexDirection: 'row',
                alignItems: 'center',
                gap: 10,
                paddingVertical: 11,
                paddingHorizontal: 13,
                borderBottomWidth: i === ranked.length - 1 ? 0 : 1,
                borderBottomColor: C.border,
              }}
            >
              <Text style={tx(13, C.text, '600', { width: 64 })} numberOfLines={1}>
                {e.name}
              </Text>
              <Bar
                pct={total ? Math.round((Number(e.salary_base || 0) / total) * 100) : 0}
                height={12}
              />
              <Text style={tx(13, C.text, '700', { width: 80, textAlign: 'right', fontFamily: C.fontNum })}>
                {fmt(e.salary_base)}
              </Text>
            </View>
          ))}
        </Card>
      ) : (
        <Empty>暂无员工数据，请先在「工资薪金」添加员工</Empty>
      )}
    </ScreenScroll>
  )
}
