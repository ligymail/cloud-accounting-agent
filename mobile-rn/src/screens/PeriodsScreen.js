import React, { useEffect, useState } from 'react'
import { Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import {
  Btn,
  Card,
  RowKV,
  ScreenScroll,
  SectionTitle,
  SubHeader,
  Tag,
  tx,
} from '../components/ui'
import { PeriodPicker } from '../components/PeriodPicker'
import { C } from '../theme'
import { fmt, monthLabel } from '../utils'

const TAXPAYER_MAP = { small: '小规模纳税人', general: '一般纳税人' }

export default function PeriodsScreen() {
  const { tenantId, period, openSub } = useApp()
  const [periods, setPeriods] = useState([])
  const [tenant, setTenant] = useState(null)
  const [comp, setComp] = useState(null)
  const [missing, setMissing] = useState(null)
  const [msg, setMsg] = useState('')
  const [loading, setLoading] = useState(false)

  async function load() {
    try {
      const [list, info, completeness, missingReport] = await Promise.all([
        api.listPeriods(tenantId),
        api.getTenant(tenantId),
        api.evidenceCompleteness(tenantId, period),
        api.missingInvoices(tenantId, period),
      ])
      setPeriods(list || [])
      setTenant(info)
      setComp(completeness)
      setMissing(missingReport)
    } catch (e) {
      setMsg(e.message)
    }
  }

  useEffect(() => {
    if (!tenantId) return
    let alive = true
    Promise.all([
      api.listPeriods(tenantId),
      api.getTenant(tenantId),
      api.evidenceCompleteness(tenantId, period),
      api.missingInvoices(tenantId, period),
    ])
      .then(([list, info, completeness, missingReport]) => {
        if (!alive) return
        setPeriods(list || [])
        setTenant(info)
        setComp(completeness)
        setMissing(missingReport)
      })
      .catch(() => {})
    return () => {
      alive = false
    }
  }, [tenantId, period])

  const taxpayerText = TAXPAYER_MAP[(tenant && tenant.tax_type) || ''] || '未设置'
  const statusOf = (p) => {
    const found = periods.find((x) => x.period === p)
    return found ? found.status : 'open'
  }
  const currentClosed = statusOf(period) === 'closed'

  async function close() {
    setLoading(true)
    setMsg('')
    try {
      await api.closePeriod(tenantId, period)
      setMsg(`${monthLabel(period)} 已完成月结`)
      await load()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setLoading(false)
    }
  }

  async function reopen() {
    setLoading(true)
    setMsg('')
    try {
      const res = await api.reopenPeriod(tenantId, period)
      setMsg(
        `${monthLabel(period)} 已反结账${
          res.removed_vouchers && res.removed_vouchers.length
            ? `，删除结转凭证 ${res.removed_vouchers.join('、')}`
            : ''
        }`
      )
      await load()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <ScreenScroll>
      <SubHeader title="账簿设置" right={<PeriodPicker />} />

      <Card style={{ padding: 14, marginBottom: 12 }}>
        <RowKV k="当前会计期间" v={monthLabel(period)} />
        <RowKV
          k="期间状态"
          v={currentClosed ? '已结账' : '未结账'}
          vColor={currentClosed ? C.success : C.warning}
        />
        <RowKV k="会计制度" v="小企业会计准则" />
        <RowKV k="纳税人类型" v={taxpayerText} />
      </Card>

      <SectionTitle
        right={
          comp ? (
            <Tag tone={comp.unresolved_count ? 'low' : 'high'}>
              {comp.unresolved_count ? `${comp.unresolved_count} 张待补` : '已齐全'}
            </Tag>
          ) : null
        }
      >
        记账依据
      </SectionTitle>
      {comp ? (
        <Card style={{ paddingVertical: 8, paddingHorizontal: 14 }}>
          <RowKV k="本期凭证" v={`${comp.total} 张`} />
          <RowKV k="依据齐全" v={`${comp.counts.complete} 张`} />
          <RowKV
            k="缺依据 / 部分缺失"
            v={`${comp.unresolved_count} 张`}
            vColor={comp.unresolved_count ? C.warning : C.success}
          />
          {(comp.unresolved || []).map((it) => (
            <RowKV
              key={it.voucher_id}
              k={`${it.voucher_no} · ${it.summary}`}
              v={`缺 ${(it.missing || []).join('、') || '依据'}`}
              vColor={C.warning}
              onPress={() => openSub('voucher', { id: it.voucher_id })}
            />
          ))}
          {comp.unresolved_count ? (
            <Text style={tx(11, C.text3, '400', { marginTop: 6 })}>
              点击缺依据凭证可补传发票/回单，或登记暂缺原因。
            </Text>
          ) : null}
        </Card>
      ) : null}

      <SectionTitle>缺票 / 无票支出</SectionTitle>
      {missing ? (
        <Card style={{ paddingVertical: 8, paddingHorizontal: 14 }}>
          <RowKV
            k="缺票笔数"
            v={`${missing.count} 笔`}
            vColor={missing.count ? C.warning : C.success}
          />
          <RowKV k="涉及金额" v={fmt(missing.amount_total)} />
          {missing.no_evidence_count ? (
            <RowKV
              k="其中无任何依据"
              v={`${missing.no_evidence_count} 笔 · ${fmt(missing.no_evidence_amount)}`}
              vColor={C.danger}
            />
          ) : null}
          {(missing.items || []).map((it) => (
            <RowKV
              key={it.voucher_id}
              k={`${it.voucher_no} · ${it.summary}`}
              v={`${it.kind_label} · ${fmt(it.amount)}`}
              vColor={C.warning}
              onPress={() => openSub('voucher', { id: it.voucher_id })}
            />
          ))}
          {!missing.count ? (
            <Text style={tx(11, C.text3, '400', { marginTop: 6 })}>
              本期费用凭证均已取得发票依据。
            </Text>
          ) : null}
        </Card>
      ) : null}

      <SectionTitle>会计期间</SectionTitle>
      <Card style={{ paddingVertical: 6, paddingHorizontal: 14 }}>
        <RowKV
          k={monthLabel(period)}
          v={currentClosed ? '已结账' : '进行中'}
          vColor={currentClosed ? C.success : C.warning}
        />
        {periods
          .filter((x) => x.period !== period)
          .map((p) => (
            <RowKV
              key={p.period}
              k={monthLabel(p.period)}
              v={p.status === 'closed' ? '已结账' : '进行中'}
            />
          ))}
      </Card>

      {msg ? (
        <Card
          style={{
            padding: 14,
            alignItems: 'center',
            marginTop: 12,
          }}
        >
          <Text style={tx(13, C.cyan, '400', { textAlign: 'center' })}>{msg}</Text>
        </Card>
      ) : null}

      <Btn onPress={close} disabled={loading || currentClosed} style={{ marginTop: 16 }}>
        {loading ? '处理中…' : currentClosed ? '本期已结账' : '完成月结'}
      </Btn>
      {currentClosed ? (
        <Btn variant="ghost" onPress={reopen} disabled={loading} style={{ marginTop: 10 }}>
          {loading ? '处理中…' : '反结账（删除结转凭证）'}
        </Btn>
      ) : null}
      <Text style={tx(12, C.text3, '400', { textAlign: 'center', marginTop: 10 })}>
        结账后本期凭证将锁定，不可新增
      </Text>
    </ScreenScroll>
  )
}
