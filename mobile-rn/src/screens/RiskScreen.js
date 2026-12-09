import React, { useEffect, useMemo, useState } from 'react'
import { Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import { Card, Empty, Loading, ScreenScroll, SectionTitle, SubHeader, Tag, tx } from '../components/ui'
import { C } from '../theme'

export default function RiskScreen() {
  const { tenantId } = useApp()
  const [risks, setRisks] = useState([])
  const [loading, setLoading] = useState(true)

  const danger = useMemo(() => risks.filter((r) => r.level === 'danger').length, [risks])
  const warn = useMemo(() => risks.filter((r) => r.level === 'warn').length, [risks])
  const info = useMemo(() => risks.filter((r) => r.level === 'info').length, [risks])

  useEffect(() => {
    let alive = true
    api
      .listTaxRisks(tenantId)
      .then((r) => alive && setRisks(r || []))
      .catch(() => {})
      .finally(() => alive && setLoading(false))
    return () => {
      alive = false
    }
  }, [tenantId])

  return (
    <ScreenScroll>
      <SubHeader title="风险中心" />

      <View style={{ flexDirection: 'row', gap: 10, marginBottom: 14 }}>
        <Stat n={danger} label="严重" color={C.danger} />
        <Stat n={warn} label="警告" color={C.warning} />
        <Stat n={info} label="提示" color={C.info} />
      </View>

      <Card style={{ paddingVertical: 13, paddingHorizontal: 14, flexDirection: 'row', alignItems: 'center', gap: 11 }}>
        <View
          style={{
            width: 40,
            height: 40,
            borderRadius: 11,
            backgroundColor: C.successBg,
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          <Text style={tx(15, C.success, '700')}>✓</Text>
        </View>
        <View style={{ flex: 1 }}>
          <Text style={tx(14, C.text, '700')}>整体状态{risks.length ? '需关注' : '良好'}</Text>
          <Text style={tx(12, C.text3, '400', { marginTop: 2 })}>共 {risks.length} 项风险提示</Text>
        </View>
      </Card>

      <SectionTitle>风险提示</SectionTitle>
      {loading ? (
        <Loading />
      ) : risks.length ? (
        risks.map((r) => {
          const dangerLv = r.level === 'danger'
          const warnLv = r.level === 'warn'
          const line = dangerLv ? C.danger : warnLv ? C.warning : C.info
          return (
            <Card
              key={r.id}
              style={{
                padding: 14,
                marginBottom: 10,
                borderLeftWidth: 3,
                borderLeftColor: line,
              }}
            >
              <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
                <Tag tone={dangerLv ? 'danger' : warnLv ? 'low' : 'info'} style={{ alignSelf: 'center' }}>
                  {dangerLv ? '严重' : warnLv ? '警告' : '提示'}
                </Tag>
                <Text style={tx(13.5, C.text, '600', { flex: 1 })}>{r.message}</Text>
              </View>
              <Text style={tx(12, C.text2, '400', { marginTop: 7, lineHeight: 18.6 })}>{r.type}</Text>
            </Card>
          )
        })
      ) : (
        <Empty>暂无风险提示</Empty>
      )}
    </ScreenScroll>
  )
}

function Stat({ n, label, color }) {
  return (
    <Card
      style={{
        flex: 1,
        padding: 14,
        alignItems: 'center',
        borderTopWidth: 3,
        borderTopColor: color,
      }}
    >
      <Text style={tx(24, color, '800', { fontFamily: C.fontNum })}>{n}</Text>
      <Text style={tx(11, C.text3, '400', { marginTop: 2 })}>{label}</Text>
    </Card>
  )
}
