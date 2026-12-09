import React, { useEffect, useState } from 'react'
import { Pressable, Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import { Card, NavBar, RowKV, ScreenScroll, SectionTitle, Tag, tx } from '../components/ui'
import { C } from '../theme'
import { fmt } from '../utils'

const TAX_NAMES = [
  ['vat', '增值税'],
  ['surcharge', '附加税'],
  ['stamp', '印花税'],
  ['cit', '企业所得税'],
]

export default function TaxScreen() {
  const { tenantId, period, openSub, dataVersion } = useApp()
  const [tax, setTax] = useState(null)
  const [risks, setRisks] = useState([])

  useEffect(() => {
    let alive = true
    Promise.all([api.calcTax({ tenant_id: tenantId, period }), api.listTaxRisks(tenantId)])
      .then(([t, r]) => {
        if (!alive) return
        setTax(t)
        setRisks(r)
      })
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [tenantId, period, dataVersion])

  return (
    <ScreenScroll>
      <NavBar
        title="税务"
        right={
          <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}>
            <Tag tone="info" onPress={() => openSub('invoice')}>发票管理</Tag>
            {tax ? <Tag tone="info">{tax.tax_type === 'small' ? '小规模纳税人' : '一般纳税人'}</Tag> : null}
          </View>
        }
      />

      {tax ? (
        <Card style={{ padding: 14, marginBottom: 12, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
          <View style={{ width: 42, height: 42, borderRadius: 13, backgroundColor: C.warningBg, alignItems: 'center', justifyContent: 'center' }}>
            <Text style={tx(15, C.warning, '700')}>增</Text>
          </View>
          <View style={{ flex: 1 }}>
            <Text style={tx(14, C.text, '700')}>增值税 · 次月 15 日前截止</Text>
            <Text style={tx(12, C.text2, '400', { marginTop: 3 })}>已算税 · 待导出申报</Text>
          </View>
          <View style={{ alignItems: 'flex-end' }}>
            <Text style={tx(17, C.warning, '800', { fontFamily: C.fontNum })}>
              {fmt(tax.taxes.vat + tax.taxes.surcharge)}
            </Text>
            <Text style={tx(11, C.text3)}>应缴</Text>
          </View>
        </Card>
      ) : null}

      <SectionTitle>税务状态</SectionTitle>
      <TaxRow ic="增" bg={C.warningBg} fg={C.warning} t="增值税" s="销项 − 进项 · 待申报" tag="待申报" tone="low" />
      <TaxRow ic="附" bg={C.infoBg} fg={C.info} t="附加税" s="城建 + 教育 + 地方教育" tag="待申报" tone="low" />
      <TaxRow ic="企" bg={C.infoBg} fg={C.info} t="企业所得税" s="季报 · 预缴" tag="未到期" tone="mute" />
      <TaxRow
        ic="印"
        bg={C.surface2}
        fg={C.text2}
        t="印花税"
        s="购销合同 · 收入万分之三测算"
        tag={tax && tax.taxes.stamp > 0 ? '待申报' : '无'}
        tone={tax && tax.taxes.stamp > 0 ? 'low' : 'mute'}
      />

      <SectionTitle>本月应缴税额</SectionTitle>
      <Card style={{ padding: 14 }}>
        {tax
          ? TAX_NAMES.map(([key, name]) => (
              <RowKV key={key} k={name} v={fmt(tax.taxes[key])} />
            ))
          : null}
        <View style={{ borderTopWidth: 1, borderTopColor: C.border, marginTop: 8, paddingTop: 10, flexDirection: 'row', justifyContent: 'space-between' }}>
          <Text style={tx(14, C.text, '700')}>合计</Text>
          <Text style={tx(14, C.cyan, '700', { fontFamily: C.fontNum })}>{fmt(tax?.taxes.total)}</Text>
        </View>
        <Pressable style={{ marginTop: 14, borderRadius: 13, paddingVertical: 12, alignItems: 'center', backgroundColor: C.brand }}>
          <Text style={tx(14, '#04101e', '700')}>导出增值税申报表</Text>
        </Pressable>
      </Card>

      {tax?.adjustments ? (
        <>
          <SectionTitle>企业所得税纳税调整</SectionTitle>
          <Card style={{ padding: 14 }}>
            <RowKV k="利润总额" v={fmt(tax.adjustments.profit_before_tax)} />
            <RowKV k="业务招待费发生额" v={fmt(tax.adjustments.entertainment)} />
            <RowKV k="可扣除限额" v={fmt(tax.adjustments.entertainment_limit)} />
            <RowKV k="纳税调增额" v={fmt(tax.adjustments.entertainment_addback)} />
            <RowKV k="固定资产一次性扣除" v={fmt(tax.adjustments.one_time_deduction)} />
            <RowKV k="印花税计税依据" v={fmt(tax.adjustments.stamp_base)} />
            <RowKV k="调整后应纳税所得额" v={fmt(tax.adjustments.taxable_profit)} vColor={C.cyan} />
          </Card>
        </>
      ) : null}

      <SectionTitle>申报日历</SectionTitle>
      <CalRow t="增值税 + 附加税" s="次月 15 日前" tag="待申报" bg={C.warningBg} fg={C.warning} dot={C.warning} />
      <CalRow t="企业所得税（季报）" s="季度终了 15 日内" tag="未到期" bg={C.surface2} fg={C.text3} dot={C.border2} />
      <CalRow t="个人所得税（工资薪金）" s="次月 15 日前" tag="未到期" bg={C.surface2} fg={C.text3} dot={C.border2} />

      <SectionTitle right={<Tag tone="info" onPress={() => openSub('risk')}>查看全部</Tag>}>税务预警</SectionTitle>
      {risks.length ? (
        risks.map((r) => (
          <Pressable key={r.id} onPress={() => openSub('risk')}>
            <Card style={{ padding: 12, marginBottom: 9, flexDirection: 'row', alignItems: 'center', gap: 10 }}>
              <View style={{ width: 36, height: 36, borderRadius: 11, backgroundColor: r.level === 'danger' ? C.dangerBg : C.warningBg, alignItems: 'center', justifyContent: 'center' }}>
                <Text style={tx(13, r.level === 'danger' ? C.danger : C.warning, '700')}>!</Text>
              </View>
              <View style={{ flex: 1 }}>
                <Text style={tx(13.5, C.text, '600')}>{r.message}</Text>
                <Text style={tx(11.5, C.text3, '400', { marginTop: 2 })}>{r.type}</Text>
              </View>
              <Tag tone={r.level === 'danger' ? 'danger' : 'low'}>{r.level}</Tag>
            </Card>
          </Pressable>
        ))
      ) : (
        <Card style={{ padding: 16, alignItems: 'center' }}>
          <Text style={tx(13, C.success, '600')}>✓ 暂无税务风险</Text>
        </Card>
      )}

      <SectionTitle right={<Tag tone="info" onPress={() => openSub('annual')}>查看全部</Tag>}>年度事项</SectionTitle>
      <Pressable onPress={() => openSub('annual')}>
        <Card style={{ padding: 12, flexDirection: 'row', alignItems: 'center', gap: 10 }}>
          <View style={{ width: 36, height: 36, borderRadius: 11, backgroundColor: C.warningBg, alignItems: 'center', justifyContent: 'center' }}>
            <Text style={tx(13, C.warning, '700')}>年</Text>
          </View>
          <View style={{ flex: 1 }}>
            <Text style={tx(13.5, C.text, '600')}>年度事项</Text>
            <Text style={tx(11.5, C.text3, '400', { marginTop: 2 })}>汇算清缴 · 工商年报 · 年终盘点</Text>
          </View>
          <Text style={tx(18, C.text3)}>›</Text>
        </Card>
      </Pressable>
    </ScreenScroll>
  )
}

function TaxRow({ ic, bg, fg, t, s, tag, tone }) {
  return (
    <Card style={{ padding: 12, marginBottom: 9, flexDirection: 'row', alignItems: 'center', gap: 10 }}>
      <View style={{ width: 36, height: 36, borderRadius: 11, backgroundColor: bg, alignItems: 'center', justifyContent: 'center' }}>
        <Text style={tx(13, fg, '700')}>{ic}</Text>
      </View>
      <View style={{ flex: 1 }}>
        <Text style={tx(13.5, C.text, '600')}>{t}</Text>
        <Text style={tx(11.5, C.text3, '400', { marginTop: 2 })}>{s}</Text>
      </View>
      <Tag tone={tone}>{tag}</Tag>
    </Card>
  )
}

function CalRow({ t, s, tag, bg, fg, dot }) {
  return (
    <Card style={{ padding: 12, marginBottom: 8, flexDirection: 'row', alignItems: 'center', gap: 10 }}>
      <View style={{ width: 10, height: 10, borderRadius: 5, backgroundColor: dot }} />
      <View style={{ flex: 1 }}>
        <Text style={tx(13, C.text, '600')}>{t}</Text>
        <Text style={tx(11.5, C.text3, '400', { marginTop: 1 })}>{s}</Text>
      </View>
      <View style={{ backgroundColor: bg, borderRadius: 14, paddingVertical: 4, paddingHorizontal: 9 }}>
        <Text style={tx(11, fg, '600')}>{tag}</Text>
      </View>
    </Card>
  )
}
