import React, { useEffect, useState } from 'react'
import { Pressable, Text, View } from 'react-native'
import { api } from '../api'
import { useApp } from '../store/AppContext'
import {
  Btn,
  Card,
  Empty,
  Field,
  Input,
  Loading,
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

const EMPTY_FORM = {
  name: '',
  category: 'fixed',
  original_value: '',
  residual_rate: '5',
  useful_life_months: '60',
  depreciation_method: 'straight',
  one_time_deduction: false,
}

export default function FixedAssetsScreen() {
  const { tenantId, period } = useApp()
  const [assets, setAssets] = useState([])
  const [loading, setLoading] = useState(false)
  const [showForm, setShowForm] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [accruing, setAccruing] = useState(false)
  const [accMsg, setAccMsg] = useState('')
  const [msg, setMsg] = useState('')
  const [form, setForm] = useState(EMPTY_FORM)

  async function load() {
    setLoading(true)
    try {
      setAssets(await api.listAssets(tenantId))
    } catch (e) {
      setMsg(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tenantId])

  async function submit() {
    setMsg('')
    if (!form.name || !form.original_value) {
      setMsg('请填写资产名称和原值')
      return
    }
    setSubmitting(true)
    try {
      await api.createAsset(tenantId, {
        tenant_id: tenantId,
        name: form.name,
        category: form.category,
        original_value: String(Number(form.original_value).toFixed(2)),
        residual_rate: String(Number(form.residual_rate || 0) / 100),
        useful_life_months: Number(form.useful_life_months || 60),
        depreciation_method: form.depreciation_method,
        one_time_deduction: form.one_time_deduction,
      })
      setForm(EMPTY_FORM)
      setShowForm(false)
      await load()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setSubmitting(false)
    }
  }

  async function runDepreciation() {
    setAccMsg('')
    setAccruing(true)
    try {
      const res = await api.runAccruals(tenantId, period)
      if (!res.accruals || !res.accruals.length) {
        setAccMsg('本月已计提或无需要计提的资产')
      } else if (res.voucher) {
        setAccMsg(`已生成凭证 ${res.voucher.voucher_no}，计提合计 ${fmt(res.voucher.total)}`)
      } else {
        setAccMsg('已计提')
      }
      await load()
    } catch (e) {
      setAccMsg(e.message)
    } finally {
      setAccruing(false)
    }
  }

  const totalOriginal = assets.reduce((s, a) => s + a.original_value, 0)
  const totalAccumulated = assets.reduce((s, a) => s + a.accumulated_depreciation, 0)
  const totalMonthly = assets.reduce((s, a) => s + a.monthly_depreciation, 0)

  return (
    <ScreenScroll>
      <SubHeader
        title="固定资产"
        right={
          <View style={{ flexDirection: 'row', gap: 8, alignItems: 'center' }}>
            <Tag tone="info" onPress={runDepreciation}>
              {accruing ? '计提中…' : '本月计提'}
            </Tag>
            <Tag tone="info" onPress={() => setShowForm(!showForm)}>＋ 新增资产</Tag>
          </View>
        }
      />

      {accMsg ? (
        <Card style={{ paddingVertical: 10, paddingHorizontal: 14, marginBottom: 12 }}>
          <Text style={tx(13, C.cyan)}>{accMsg}</Text>
        </Card>
      ) : null}

      <Card style={{ paddingVertical: 8, paddingHorizontal: 14, marginBottom: 12 }}>
        <RowKV k="资产数量" v={String(assets.length)} />
        <RowKV k="原值合计" v={fmt(totalOriginal)} />
        <RowKV k="累计折旧" v={fmt(totalAccumulated)} />
        <RowKV k="月折旧合计" v={fmt(totalMonthly)} />
      </Card>

      <SectionTitle>资产卡片</SectionTitle>
      {loading ? (
        <Loading />
      ) : assets.length ? (
        assets.map((a) => (
          <Card
            key={a.id}
            style={{
              flexDirection: 'row',
              alignItems: 'center',
              gap: 11,
              paddingVertical: 11,
              paddingHorizontal: 13,
              marginBottom: 8,
              borderRadius: 14,
            }}
          >
            <View
              style={{
                width: 34,
                height: 34,
                borderRadius: 10,
                backgroundColor: C.surface2,
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              <Text style={tx(13, C.text2, '700')}>{(a.name || '').slice(0, 1)}</Text>
            </View>
            <View style={{ flex: 1, minWidth: 0 }}>
              <Text style={tx(13.5, C.text, '600')} numberOfLines={1}>{a.name}</Text>
              <Text style={tx(11, C.text3, '400', { marginTop: 2 })}>
                原值 {fmt(a.original_value)} · 月折旧 {fmt(a.monthly_depreciation)} · 累计折旧{' '}
                {fmt(a.accumulated_depreciation)}
              </Text>
            </View>
            <Text style={tx(14, C.text, '700', { fontFamily: C.fontNum })}>
              {fmt(a.original_value - a.accumulated_depreciation)}
            </Text>
          </Card>
        ))
      ) : (
        <Empty>暂无资产，点击右上角新增</Empty>
      )}

      {showForm ? (
        <Card style={{ padding: 14, marginTop: 14 }}>
          <Field label="资产名称">
            <Input
              value={form.name}
              onChangeText={(v) => setForm((f) => ({ ...f, name: v }))}
              placeholder="如 办公电脑"
            />
          </Field>
          <Field label="资产类别">
            <Select
              value={form.category}
              options={[
                { value: 'fixed', label: '固定资产' },
                { value: 'intangible', label: '无形资产' },
              ]}
              onChange={(v) => setForm((f) => ({ ...f, category: v }))}
            />
          </Field>
          <Field label="原值">
            <Input
              value={form.original_value}
              onChangeText={(v) => setForm((f) => ({ ...f, original_value: v }))}
              keyboardType="decimal-pad"
              placeholder="如 9000"
            />
          </Field>
          <Field label="残值率（%）">
            <Input
              value={form.residual_rate}
              onChangeText={(v) => setForm((f) => ({ ...f, residual_rate: v }))}
              keyboardType="decimal-pad"
            />
          </Field>
          <Field label="使用月数">
            <Input
              value={form.useful_life_months}
              onChangeText={(v) => setForm((f) => ({ ...f, useful_life_months: v }))}
              keyboardType="number-pad"
              placeholder="如 60"
            />
          </Field>

          <Pressable
            onPress={() => setForm((f) => ({ ...f, one_time_deduction: !f.one_time_deduction }))}
            style={{ flexDirection: 'row', alignItems: 'center', gap: 8, marginVertical: 10 }}
          >
            <View
              style={{
                width: 16,
                height: 16,
                borderRadius: 4,
                borderWidth: 1,
                borderColor: form.one_time_deduction ? C.cyan : C.border2,
                backgroundColor: form.one_time_deduction ? C.infoBg : 'transparent',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              {form.one_time_deduction ? (
                <Text style={tx(11, C.cyan, '700', { lineHeight: 13 })}>✓</Text>
              ) : null}
            </View>
            <Text style={tx(13, C.text2)}>适用固定资产一次性税前扣除（税会差异）</Text>
          </Pressable>

          {msg ? (
            <Text style={tx(13, C.danger, '400', { marginTop: 8, marginBottom: 8 })}>{msg}</Text>
          ) : null}
          <Btn onPress={submit} disabled={submitting}>
            {submitting ? '保存中…' : '保存资产卡片'}
          </Btn>
        </Card>
      ) : null}
    </ScreenScroll>
  )
}
