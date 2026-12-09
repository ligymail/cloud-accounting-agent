import React, { useEffect, useMemo, useState } from 'react'
import { Image, Linking, Pressable, StyleSheet, Text, View } from 'react-native'
import * as DocumentPicker from 'expo-document-picker'
import { api, filePart } from '../api'
import { SERVER_BASE } from '../config'
import { useApp } from '../store/AppContext'
import {
  Btn,
  Card,
  Empty,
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
import { currentPeriod, fmt } from '../utils'

const DOC_TYPES = [
  { value: 'invoice', label: '发票' },
  { value: 'bank_slip', label: '银行回单' },
  { value: 'contract', label: '合同' },
  { value: 'receipt', label: '收据/回单' },
  { value: 'payroll', label: '工资表' },
  { value: 'tax_payment', label: '完税凭证' },
  { value: 'depreciation', label: '折旧/摊销表' },
  { value: 'other', label: '其他依据' },
]

const EVIDENCE_TEXT = {
  complete: ['依据齐全', 'ok'],
  partial: ['部分缺失', 'warn'],
  missing: ['缺依据', 'bad'],
  exempt: ['免依据', 'muted'],
}

const EVIDENCE_STYLE = {
  ok: [C.successBg, C.success],
  warn: [C.warningBg, C.warning],
  bad: [C.dangerBg, C.danger],
  muted: [C.surface2, C.text3],
}

const STATUS_TEXT = {
  pending: '待确认',
  confirmed: '已入账',
  reviewed: '已审核',
  reversed: '已红冲',
}

export default function VoucherDetailScreen({ payload }) {
  const { dialog, closeSub, bumpData } = useApp()
  const [v, setV] = useState(null)
  const [evidence, setEvidence] = useState(null)
  const [msg, setMsg] = useState('')
  const [previewUrl, setPreviewUrl] = useState('')

  function openDocument(d) {
    if (!d?.file_url) return
    const url = /^https?:\/\//i.test(d.file_url)
      ? d.file_url
      : `${SERVER_BASE}${d.file_url.startsWith('/') ? '' : '/'}${d.file_url}`
    if (/\.(jpe?g|png|gif|webp|bmp)(\?|$)/i.test(url) || d.type === 'invoice') {
      setPreviewUrl(url)
    } else {
      Linking.openURL(url).catch(() => setPreviewUrl(url))
    }
  }
  const [uploading, setUploading] = useState(false)
  const [docType, setDocType] = useState('invoice')
  const [loading, setLoading] = useState(true)

  const id = payload?.id || payload

  async function load() {
    if (!id) {
      setLoading(false)
      return
    }
    try {
      const voucher = await api.getVoucher(id)
      setV(voucher)
      try {
        setEvidence(await api.getVoucherEvidence(id))
      } catch (e) {
        setEvidence(null)
      }
    } catch (e) {
      setMsg(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
  }, [id])

  const debit = useMemo(
    () =>
      (v?.entries || [])
        .filter((e) => e.direction === 'debit')
        .reduce((s, e) => s + Number(e.amount || 0), 0),
    [v]
  )

  const credit = useMemo(
    () =>
      (v?.entries || [])
        .filter((e) => e.direction === 'credit')
        .reduce((s, e) => s + Number(e.amount || 0), 0),
    [v]
  )

  const statusText = STATUS_TEXT[v?.status] || v?.status || ''
  const evidenceText = EVIDENCE_TEXT[evidence?.status] || ['', 'muted']

  async function pickAndUpload() {
    if (uploading) return
    try {
      const res = await DocumentPicker.getDocumentAsync({
        type: ['image/*', 'application/pdf', 'application/xml'],
        copyToCacheDirectory: true,
      })
      if (res.canceled || !res.assets || !res.assets.length) return
      setMsg('')
      setUploading(true)
      await api.uploadAttachment(v.id, filePart(res.assets[0], 'attachment'), docType)
      setEvidence(await api.getVoucherEvidence(v.id))
      setMsg('依据已上传')
      bumpData()
    } catch (e) {
      setMsg(e.message)
    } finally {
      setUploading(false)
    }
  }

  async function markException() {
    const reason = await dialog.prompt(
      '请输入暂缺依据的原因（例如：供应商月底补票）',
      '暂缺，月底前补',
      { placeholder: '暂缺原因' }
    )
    if (!reason) return
    try {
      setEvidence(await api.setEvidenceException(v.id, reason))
      setMsg('已登记暂缺原因')
      bumpData()
    } catch (e) {
      setMsg(e.message)
    }
  }

  async function clearException() {
    try {
      setEvidence(await api.clearEvidenceException(v.id))
      setMsg('已撤销暂缺登记')
      bumpData()
    } catch (e) {
      setMsg(e.message)
    }
  }

  async function confirmVoucher() {
    setMsg('')
    try {
      setV(await api.confirmVoucher(v.id))
      setMsg('已确认入账')
      bumpData()
    } catch (e) {
      setMsg(e.message)
    }
  }

  async function reviewVoucher() {
    setMsg('')
    try {
      setV(await api.reviewVoucher(v.id))
      setMsg('审核通过')
      bumpData()
    } catch (e) {
      setMsg(e.message)
    }
  }

  async function unreviewVoucher() {
    setMsg('')
    try {
      setV(await api.unreviewVoucher(v.id))
      setMsg('已反审核')
      bumpData()
    } catch (e) {
      setMsg(e.message)
    }
  }

  async function reverseVoucher() {
    const ok = await dialog.confirm('确认红字冲销该凭证？将生成一张方向相反的新凭证。')
    if (!ok) return
    setMsg('')
    try {
      setV(await api.reverseVoucher(v.id))
      setMsg('已生成红字冲销凭证')
      bumpData()
    } catch (e) {
      setMsg(e.message)
    }
  }

  async function remove() {
    const ok = await dialog.confirm('确认删除该凭证？删除后本期间凭证号将重排。')
    if (!ok) return
    try {
      await api.deleteVoucher(v.id)
      bumpData()
      closeSub()
    } catch (e) {
      setMsg(e.message)
    }
  }

  const badgeStyle = EVIDENCE_STYLE[evidenceText[1]] || EVIDENCE_STYLE.muted

  return (
    <View style={{ flex: 1 }}>
      <ScreenScroll>
      <SubHeader
        title="凭证详情"
        right={
          v ? (
            <Tag tone={v.status === 'confirmed' || v.status === 'reviewed' ? 'high' : 'low'}>
              {statusText}
            </Tag>
          ) : null
        }
      />

      {loading ? (
        <Loading />
      ) : v ? (
        <>
          <Card style={{ paddingVertical: 8, paddingHorizontal: 14 }}>
            <RowKV k="凭证字号" v={v.voucher_no} />
            <RowKV k="制单日期" v={v.voucher_date} />
            <RowKV k="摘要" v={v.summary} />
          </Card>

          <SectionTitle>借贷分录</SectionTitle>
          <Card style={{ paddingVertical: 8, paddingHorizontal: 14 }}>
            {(v.entries || []).map((e) => (
              <RowKV
                key={e.id}
                k={`${e.direction === 'debit' ? '借' : '　　贷'} · ${e.account_code} ${e.account_name}`}
                v={fmt(e.amount)}
              />
            ))}
            <View
              style={{
                flexDirection: 'row',
                alignItems: 'center',
                gap: 6,
                borderTopWidth: 1,
                borderTopColor: C.border,
                marginTop: 8,
                paddingTop: 10,
              }}
            >
              <Text style={tx(12.5, C.success, '600')}>✓ 借贷平衡 · 合计 {fmt(debit)}</Text>
            </View>
          </Card>

          <SectionTitle
            right={
              <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
                {evidence ? (
                  <View
                    style={{
                      backgroundColor: badgeStyle[0],
                      borderRadius: 999,
                      paddingVertical: 2,
                      paddingHorizontal: 7,
                    }}
                  >
                    <Text style={tx(11, badgeStyle[1], '600')}>{evidenceText[0]}</Text>
                  </View>
                ) : null}
                <Pressable onPress={pickAndUpload} hitSlop={8}>
                  <Text style={tx(12, C.cyan, '600')}>{uploading ? '上传中…' : '＋ 上传'}</Text>
                </Pressable>
              </View>
            }
          >
            记账依据
          </SectionTitle>

          <Card style={{ paddingVertical: 12, paddingHorizontal: 14 }}>
            {evidence?.status === 'exempt' ? (
              <Text style={tx(12, C.text2)}>免依据：{evidence.reason}</Text>
            ) : (
              <>
                {evidence?.required?.length ? (
                  <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>
                    需要：{evidence.required.join('、')}
                  </Text>
                ) : null}
                {evidence?.missing?.length ? (
                  <Text style={tx(12, C.warning, '400', { marginBottom: 8 })}>
                    还缺：{evidence.missing.join('、')}
                  </Text>
                ) : null}
              </>
            )}

            <View style={{ flexDirection: 'row', gap: 6, alignItems: 'center', marginBottom: 8 }}>
              <Select
                value={docType}
                options={DOC_TYPES}
                onChange={setDocType}
                placeholder="选择依据类型"
                style={{ flex: 1, minWidth: 0 }}
              />
              <Btn variant="soft" size="sm" onPress={pickAndUpload} disabled={uploading}>
                上传文件
              </Btn>
            </View>

            {evidence?.documents?.length ? (
              evidence.documents.map((d) => (
                <Pressable
                  key={d.id}
                  onPress={() => openDocument(d)}
                  style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', paddingVertical: 6 }}
                >
                  <Text style={tx(13, C.cyan, '400', { flex: 1, paddingRight: 10 })} numberOfLines={1}>
                    {d.type_label} · {d.filename || (d.file_url ? '已上传' : 'XML 导入，无图片')}
                  </Text>
                  {d.file_url ? (
                    <Text style={tx(11, C.text3, '400')}>查看</Text>
                  ) : (
                    <Text style={tx(11, C.text3, '400')}>无图片</Text>
                  )}
                </Pressable>
              ))
            ) : (
              <Text style={tx(12, C.text3)}>暂无依据，可上传发票、银行回单或合同</Text>
            )}

            {evidence?.exception ? (
              <View style={{ flexDirection: 'row', alignItems: 'center', marginTop: 8 }}>
                <Text style={tx(12, C.warning, '400', { flexShrink: 1 })}>
                  已登记暂缺：{evidence.exception.reason}
                </Text>
                <Pressable onPress={clearException} hitSlop={8} style={{ marginLeft: 6 }}>
                  <Text style={tx(12, C.cyan, '600')}>撤销</Text>
                </Pressable>
              </View>
            ) : (
              <Pressable onPress={markException} hitSlop={8} style={{ marginTop: 8 }}>
                <Text style={tx(12, C.cyan, '600')}>暂缺依据？登记原因</Text>
              </Pressable>
            )}
          </Card>

          {msg ? (
            <Card style={{ padding: 14, alignItems: 'center', marginTop: 12 }}>
              <Text style={tx(13, C.cyan, '400', { textAlign: 'center' })}>{msg}</Text>
            </Card>
          ) : null}

          {v.status !== 'confirmed' ? (
            <Btn style={{ marginTop: 16 }} onPress={confirmVoucher}>
              确认入账
            </Btn>
          ) : null}

          {v.status === 'confirmed' || v.status === 'reviewed' ? (
            <View style={{ flexDirection: 'row', gap: 8, marginTop: 16 }}>
              {v.status === 'confirmed' ? (
                <Btn style={{ flex: 1 }} onPress={reviewVoucher}>
                  审核通过
                </Btn>
              ) : (
                <Btn variant="ghost" style={{ flex: 1 }} onPress={unreviewVoucher}>
                  反审核
                </Btn>
              )}
              <Btn variant="ghost" style={{ flex: 1 }} onPress={reverseVoucher}>
                红字冲销
              </Btn>
            </View>
          ) : null}

          {v.status === 'draft' || v.status === 'pending' || v.period === currentPeriod() ? (
            <Btn variant="ghost" style={{ marginTop: 10 }} onPress={remove}>
              <Text style={tx(14, C.danger, '600')}>删除凭证</Text>
            </Btn>
          ) : (
            <Text style={tx(12, C.text3, '400', { marginTop: 10, textAlign: 'center' })}>
              历史期间凭证不可删除，如需更正请使用「红字冲销」
            </Text>
          )}
        </>
      ) : (
        <Empty>凭证不存在</Empty>
      )}
      </ScreenScroll>

      {previewUrl ? (
        <View style={[StyleSheet.absoluteFill, { backgroundColor: '#000', zIndex: 999, elevation: 999 }]}>
          <Pressable
            onPress={() => setPreviewUrl('')}
            style={{ position: 'absolute', top: 54, right: 18, zIndex: 2, padding: 8 }}
          >
            <Text style={tx(15, '#fff', '600')}>关闭</Text>
          </Pressable>
          <Image source={{ uri: previewUrl }} style={{ flex: 1 }} resizeMode="contain" />
        </View>
      ) : null}
    </View>
  )
}
