import React, { useEffect, useState } from 'react'
import { Text, View } from 'react-native'
import { LinearGradient } from 'expo-linear-gradient'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import {
  Btn,
  Card,
  ScreenScroll,
  SectionTitle,
  SubHeader,
  Tag,
  tx,
} from '../components/ui'
import { PeriodPicker } from '../components/PeriodPicker'
import { C, GRAD } from '../theme'
import { fmt, monthLabel } from '../utils'

const ITEMS = [
  { title: '计提固定资产折旧', auto: true },
  { title: '计提无形资产摊销', auto: true, sub: '直线法 · 按资产台账自动摊销' },
  { title: '计提工资及社保', auto: true, sub: '从工资模块取数' },
  { title: '银行对账（余额调节表）', auto: false, sub: '账面与银行流水核对' },
  { title: '损益结转', auto: true, sub: '收入 / 成本 / 费用 → 本年利润' },
]

export default function CloseMonthScreen() {
  const { tenantId, period } = useApp()
  const [assets, setAssets] = useState([])
  const [msg, setMsg] = useState('')
  const [loading, setLoading] = useState(false)
  const [closed, setClosed] = useState(false)

  useEffect(() => {
    if (!tenantId) return
    let alive = true
    api
      .listAssets(tenantId)
      .then((list) => alive && setAssets(list || []))
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [tenantId])

  const depreciation = assets.reduce((s, a) => s + Number(a.monthly_depreciation || 0), 0)

  async function close() {
    setLoading(true)
    setMsg('')
    try {
      await api.runAccruals(tenantId, period)
      await api.closePeriod(tenantId, period)
      setClosed(true)
      setMsg(`${monthLabel(period)} 已完成月结`)
    } catch (e) {
      setMsg(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <ScreenScroll>
      <SubHeader title="月末结账" right={<PeriodPicker />} />

      <SectionTitle>结账清单</SectionTitle>
      <Card style={{ overflow: 'hidden' }}>
        {ITEMS.map((it, i) => (
          <View
            key={it.title}
            style={{
              flexDirection: 'row',
              alignItems: 'flex-start',
              gap: 10,
              paddingVertical: 12,
              paddingHorizontal: 14,
              borderTopWidth: i === 0 ? 0 : 1,
              borderTopColor: C.border,
            }}
          >
            {closed ? (
              <LinearGradient
                colors={GRAD}
                start={{ x: 0, y: 0 }}
                end={{ x: 1, y: 1 }}
                style={styles.ckDone}
              >
                <Text style={tx(12, '#04101e', '700')}>✓</Text>
              </LinearGradient>
            ) : (
              <View style={styles.ck}>
                <Text style={tx(12, C.text3, '400')}>·</Text>
              </View>
            )}
            <View style={{ flex: 1, minWidth: 0 }}>
              <View style={{ flexDirection: 'row', alignItems: 'center', flexWrap: 'wrap' }}>
                <Text style={tx(13, C.text, '600')}>{it.title}</Text>
                {it.auto ? (
                  <Tag tone="info" style={{ marginLeft: 6 }}>
                    自动
                  </Tag>
                ) : null}
              </View>
              <Text style={tx(11, C.text3, '400', { marginTop: 1 })}>
                {i === 0
                  ? `直线法 · ${assets.length} 项资产 · ${fmt(depreciation)}`
                  : it.sub}
              </Text>
            </View>
          </View>
        ))}
      </Card>

      {msg ? (
        <Card style={{ padding: 14, alignItems: 'center', marginTop: 12 }}>
          <Text style={tx(13, C.cyan, '400', { textAlign: 'center' })}>{msg}</Text>
        </Card>
      ) : null}

      <Btn onPress={close} disabled={loading} style={{ marginTop: 14 }}>
        {loading ? '处理中…' : '完成月结'}
      </Btn>
    </ScreenScroll>
  )
}

const styles = {
  ck: {
    width: 20,
    height: 20,
    borderRadius: 6,
    borderWidth: 2,
    borderColor: C.border2,
    marginTop: 1,
    alignItems: 'center',
    justifyContent: 'center',
    flexShrink: 0,
  },
  ckDone: {
    width: 20,
    height: 20,
    borderRadius: 6,
    marginTop: 1,
    alignItems: 'center',
    justifyContent: 'center',
    flexShrink: 0,
  },
}
