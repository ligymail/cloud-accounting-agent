import React, { useEffect, useState } from 'react'
import { Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import {
  Btn,
  Card,
  Empty,
  ScreenScroll,
  SectionTitle,
  SubHeader,
  Tag,
  tx,
} from '../components/ui'
import { C } from '../theme'

const LEVEL = {
  high: { label: '优先处理', tone: 'danger' },
  medium: { label: '建议处理', tone: 'warning' },
  info: { label: '小提示', tone: 'info' },
  good: { label: '一切正常', tone: 'high' },
}

function levelMeta(level) {
  return LEVEL[level] || LEVEL.info
}

export default function ReviewScreen() {
  const { tenantId, period } = useApp()
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  async function load() {
    setLoading(true)
    setError('')
    try {
      setData(await api.reviewBooks(tenantId, period))
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [tenantId, period])

  return (
    <ScreenScroll>
      <SubHeader title="会计帮我检查" />

      {loading ? (
        <Empty>正在检查账目…</Empty>
      ) : error ? (
        <Empty>{error}</Empty>
      ) : data ? (
        <>
          <Card style={{ flexDirection: 'row', alignItems: 'center', gap: 14, padding: 18 }}>
            <View
              style={{
                width: 72,
                height: 72,
                borderRadius: 36,
                backgroundColor: 'rgba(59,130,246,0.14)',
                borderWidth: 1,
                borderColor: C.border2,
                alignItems: 'center',
                justifyContent: 'center',
                flexShrink: 0,
              }}
            >
              <Text style={tx(26, C.cyan, '700', { fontFamily: C.fontNum, lineHeight: 28 })}>{data.score}</Text>
              <Text style={tx(10, C.text3, '400', { marginTop: 3 })}>分</Text>
            </View>
            <View style={{ flex: 1, minWidth: 0 }}>
              <Text style={tx(15, C.text, '600')}>
                {data.level === 'good' ? '账目很健康' : '账目体检结果'}
              </Text>
              <Text style={tx(12.5, C.text2, '400', { lineHeight: 20, marginTop: 4 })}>{data.summary}</Text>
              <Text style={tx(11, C.text3, '400', { marginTop: 6 })}>
                已检查 {data.checked_vouchers} 张凭证 · {data.period}
              </Text>
            </View>
          </Card>

          {data.findings?.length ? (
            <SectionTitle style={{ marginTop: 16 }}>需要留意</SectionTitle>
          ) : null}
          {(data.findings || []).map((f, i) => {
            const meta = levelMeta(f.level)
            return (
              <Card key={i} style={{ padding: 14, marginBottom: 10 }}>
                <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
                  <Tag tone={meta.tone} style={{ alignSelf: 'center' }}>{meta.label}</Tag>
                  <Text style={tx(14, C.text, '600', { flex: 1 })}>{f.title}</Text>
                </View>
                <Text style={tx(13, C.text2, '400', { lineHeight: 21, marginTop: 8 })}>{f.detail}</Text>
                <Text style={tx(12.5, C.cyan, '400', { lineHeight: 20, marginTop: 6 })}>
                  建议：{f.suggestion}
                </Text>
              </Card>
            )
          })}

          {!data.findings?.length ? (
            <Card style={{ flexDirection: 'row', alignItems: 'center', gap: 12, padding: 18 }}>
              <View
                style={{
                  width: 36,
                  height: 36,
                  borderRadius: 18,
                  backgroundColor: C.successBg,
                  alignItems: 'center',
                  justifyContent: 'center',
                  flexShrink: 0,
                }}
              >
                <Text style={tx(14, C.success, '700')}>✓</Text>
              </View>
              <View style={{ flex: 1 }}>
                <Text style={tx(14, C.text, '600')}>没有发现要处理的问题</Text>
                <Text style={tx(12, C.text3, '400', { marginTop: 3 })}>
                  继续保持，记账后我会自动帮你检查。
                </Text>
              </View>
            </Card>
          ) : null}

          <Btn variant="ghost" style={{ marginTop: 16 }} onPress={load}>
            重新检查
          </Btn>
        </>
      ) : null}
    </ScreenScroll>
  )
}
