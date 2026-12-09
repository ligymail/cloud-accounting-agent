import React, { useEffect, useState } from 'react'
import { Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import {
  Card,
  Empty,
  RowKV,
  ScreenScroll,
  SectionTitle,
  Select,
  SubHeader,
  Tag,
  tx,
} from '../components/ui'
import { C } from '../theme'
import { fmt } from '../utils'

const ITEMS = [
  { ic: '汇', bg: C.warningBg, fg: C.warning, t: '企业所得税汇算清缴', s: '次年 1 月 1 日 – 5 月 31 日', tag: '待办', tone: 'low' },
  { ic: '年', bg: C.warningBg, fg: C.warning, t: '工商年报公示', s: '次年 1 月 1 日 – 6 月 30 日', tag: '待办', tone: 'low' },
  { ic: '盘', bg: C.infoBg, fg: C.info, t: '年终盘点', s: '现金 · 存货 · 固定资产账实核对', tag: '12 月底', tone: 'mute' },
  { ic: '档', bg: C.infoBg, fg: C.info, t: '会计档案归档', s: '凭证 · 账簿 · 报表按年限封存', tag: '结账后', tone: 'mute' },
  { ic: '预', bg: C.surface2, fg: C.text2, t: '下年建账与预算', s: '年初建账 · 年度预算', tag: '1 月', tone: 'mute' },
]

export default function AnnualScreen() {
  const { tenantId } = useApp()
  const [year, setYear] = useState(new Date().getFullYear())
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    let alive = true
    ;(async () => {
      setLoading(true)
      setError('')
      try {
        const r = await api.citSettlement(tenantId, year)
        if (alive) setData(r)
      } catch (e) {
        if (alive) setError(e.message)
      } finally {
        if (alive) setLoading(false)
      }
    })()
    return () => {
      alive = false
    }
  }, [tenantId, year])

  const cur = new Date().getFullYear()
  const years = [cur, cur - 1, cur - 2].map((y) => ({ value: y, label: `${y} 年` }))

  return (
    <ScreenScroll>
      <SubHeader title="年度事项 · 汇算清缴" />

      <Card style={{ paddingVertical: 10, paddingHorizontal: 14, marginBottom: 12 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' }}>
          <Text style={tx(13, C.text, '600', { flex: 1, paddingRight: 10 })}>
            企业所得税年度申报（A 类简化）
          </Text>
          <Select value={year} options={years} onChange={setYear} style={{ width: 96 }} />
        </View>
        <Text style={tx(11, C.text3, '400', { marginTop: 4 })}>
          按年度损益类科目自动汇总，含业务招待费纳税调整，结果仅供申报参考。
        </Text>
      </Card>

      {loading ? (
        <Empty>计算中…</Empty>
      ) : error ? (
        <Card style={{ paddingVertical: 10, paddingHorizontal: 14 }}>
          <Text style={tx(13, C.danger)}>{error}</Text>
        </Card>
      ) : data ? (
        <>
          {(data.rows || []).map((r) => {
            const highlight = r.key === 'profit' || r.key === 'taxable' || r.key === 'payable'
            return (
              <Card
                key={r.key}
                style={{
                  flexDirection: 'row',
                  alignItems: 'center',
                  gap: 10,
                  paddingVertical: 12,
                  paddingHorizontal: 14,
                  marginBottom: 9,
                  borderLeftWidth: highlight ? 3 : 1,
                  borderLeftColor: highlight ? C.cyan : C.border,
                }}
              >
                <Text style={tx(13.5, C.text, '600', { flex: 1 })}>{r.label}</Text>
                <Text style={tx(13, C.text, '400', { fontFamily: C.fontNum })}>{fmt(r.value)}</Text>
              </Card>
            )
          })}

          <Card style={{ paddingVertical: 12, paddingHorizontal: 14, marginTop: 12 }}>
            <RowKV k="适用税率" v={`${(data.rate * 100).toFixed(0)}%`} />
            <RowKV k="业务招待费发生额" v={fmt(data.adjustments.entertainment)} />
            <RowKV k="招待费扣除限额" v={fmt(data.adjustments.entertainment_limit)} />
            <RowKV k="纳税调增额" v={fmt(data.adjustments.entertainment_addback)} />
            <View
              style={{
                borderTopWidth: 1,
                borderTopColor: C.border,
                marginTop: 6,
                paddingTop: 10,
                flexDirection: 'row',
                justifyContent: 'space-between',
              }}
            >
              <Text style={tx(14, C.text, '700')}>应补（退）所得税额</Text>
              <Text style={tx(14, C.cyan, '700', { fontFamily: C.fontNum })}>
                {fmt(data.summary.payable)}
              </Text>
            </View>
          </Card>
        </>
      ) : null}

      <SectionTitle>其他年度事项</SectionTitle>
      {ITEMS.map((it) => (
        <Card
          key={it.t}
          style={{
            flexDirection: 'row',
            alignItems: 'center',
            gap: 10,
            paddingVertical: 12,
            paddingHorizontal: 14,
            marginBottom: 9,
          }}
        >
          <View
            style={{
              width: 36,
              height: 36,
              borderRadius: 11,
              backgroundColor: it.bg,
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            <Text style={tx(13, it.fg, '700')}>{it.ic}</Text>
          </View>
          <View style={{ flex: 1 }}>
            <Text style={tx(13.5, C.text, '600')}>{it.t}</Text>
            <Text style={tx(11.5, C.text3, '400', { marginTop: 2 })}>{it.s}</Text>
          </View>
          <Tag tone={it.tone}>{it.tag}</Tag>
        </Card>
      ))}
    </ScreenScroll>
  )
}
