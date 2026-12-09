import React, { useEffect, useRef, useState } from 'react'
import {
  KeyboardAvoidingView,
  Platform,
  Pressable,
  ScrollView,
  Text,
  TextInput,
  View,
} from 'react-native'
import * as DocumentPicker from 'expo-document-picker'
import * as ImagePicker from 'expo-image-picker'
import { manipulateAsync, SaveFormat } from 'expo-image-manipulator'
import { LinearGradient } from 'expo-linear-gradient'
import { api, filePart } from '../api'
import { useApp } from '../store/AppContext'
import { Btn, Card, Input, Select, Sheet, Tag, tx } from '../components/ui'
import { C, GRAD } from '../theme'
import { getItem, setItem } from '../storage'
import VoucherEntry from './VoucherEntry'

const SCENES = [
  {
    key: 'receipt',
    icon: '↓',
    label: '收了钱',
    title: '收到客户回款',
    fields: [
      { key: 'party', label: '客户名称', placeholder: '例如：星辰贸易' },
      { key: 'amount', label: '回款金额（元）', type: 'number', placeholder: '例如：10000' },
    ],
    build: (f) => `收到客户${f.party}回款${f.amount}元`,
  },
  {
    key: 'pay',
    icon: '↑',
    label: '付了钱',
    title: '支付一笔支出',
    fields: [
      { key: 'use', label: '这笔钱花在哪', type: 'select', options: ['房租', '办公费', '广告费', '差旅报销', '供应商货款'] },
      { key: 'amount', label: '金额（元）', type: 'number', placeholder: '例如：5000' },
    ],
    build: (f) => {
      if (f.use === '房租') return `支付房租${f.amount}元，是1个月的房租`
      if (f.use === '差旅报销') return `报销差旅费${f.amount}元`
      if (f.use === '供应商货款') return `支付供应商货款${f.amount}元`
      return `支付${f.use}${f.amount}元`
    },
  },
  {
    key: 'sale',
    icon: '票',
    label: '开票',
    title: '给客户开票',
    fields: [
      { key: 'party', label: '客户名称', placeholder: '例如：中科院' },
      { key: 'amount', label: '开票金额（元）', type: 'number', placeholder: '例如：50000' },
      { key: 'paid', label: '客户付钱了吗', type: 'select', options: ['还没付（记欠款）', '已经付了'] },
    ],
    build: (f) => `给${f.party}开票${f.amount}元，${f.paid === '已经付了' ? '款已收' : '未收款'}`,
  },
  {
    key: 'invoice',
    icon: '进',
    label: '收票',
    title: '收到供应商发票',
    fields: [
      { key: 'party', label: '供应商名称', placeholder: '例如：云顶科技' },
      { key: 'amount', label: '发票金额（元）', type: 'number', placeholder: '例如：8000' },
      { key: 'paid', label: '这笔钱付了吗', type: 'select', options: ['还没付（记欠款）', '已经付了'] },
    ],
    build: (f) => `收到${f.party}发票${f.amount}元，${f.paid === '已经付了' ? '已付款' : '未付款'}`,
  },
  {
    key: 'salary',
    icon: '薪',
    label: '发工资',
    title: '发放工资',
    fields: [{ key: 'amount', label: '应发工资（元）', type: 'number', placeholder: '例如：50000' }],
    build: (f) => `发放工资${f.amount}元`,
  },
  {
    key: 'social',
    icon: '保',
    label: '交社保',
    title: '缴纳社保',
    fields: [{ key: 'amount', label: '金额（元，可留空按已计提）', type: 'number', placeholder: '可留空', optional: true }],
    build: (f) => (f.amount ? `缴纳社保${f.amount}元` : '缴纳社保'),
  },
  {
    key: 'tax',
    icon: '税',
    label: '交税',
    title: '缴纳税费',
    fields: [{ key: 'amount', label: '缴税金额（元）', type: 'number', placeholder: '例如：3000' }],
    build: (f) => `缴纳增值税${f.amount}元`,
  },
]

const WELCOME = {
  role: 'agent',
  content_type: 'text',
  content:
    '我是你的云账会计助手。点下方「记一笔」就能记账，也可以直接问我：这个月赚多少 / 要交多少税 / 有什么风险。',
  payload: null,
}

const isProfessionalRow = (label) => ['分录', '借', '贷', '借方合计', '贷方合计'].includes(label)

export default function BookkeepingScreen() {
  const { tenantId, uiMode, bumpData } = useApp()
  const [mode, setMode] = useState('chat')
  const [autoCount, setAutoCount] = useState(0)
  const [messages, setMessages] = useState([WELCOME])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [importing, setImporting] = useState(false)
  const [acting, setActing] = useState(false)
  const [sceneOpen, setSceneOpen] = useState(null)
  const [sceneForm, setSceneForm] = useState({})
  const [attachOpen, setAttachOpen] = useState(false)
  const [evidenceMap, setEvidenceMap] = useState({})
  const [conversationId, setConversationId] = useState(getItem(`agent_conv_${tenantId}`) || '')
  const scrollRef = useRef(null)
  const invoiceFilesRef = useRef({})

  useEffect(() => {
    setConversationId(getItem(`agent_conv_${tenantId}`) || '')
    api
      .listVouchers(tenantId)
      .then((vs) => setAutoCount(vs.filter((v) => v.status === 'confirmed').length))
      .catch(() => {})
  }, [tenantId])

  const scroll = () => {
    setTimeout(() => scrollRef.current?.scrollToEnd?.({ animated: true }), 60)
  }

  useEffect(() => {
    scroll()
  }, [messages.length, loading])

  const saveConversation = (id) => {
    if (!id) return
    setConversationId(id)
    setItem(`agent_conv_${tenantId}`, id)
  }

  const refreshCount = async () => {
    try {
      const vs = await api.listVouchers(tenantId)
      setAutoCount(vs.filter((v) => v.status === 'confirmed').length)
    } catch (e) {
      // 忽略刷新失败
    }
  }

  async function send(text) {
    const msg = (text || input).trim()
    if (!msg || loading) return
    setInput('')
    setMessages((m) => [...m, { role: 'user', content_type: 'text', content: msg, payload: null }])
    setLoading(true)
    try {
      const r = await api.chat({
        tenant_id: tenantId,
        message: msg,
        conversation_id: conversationId || undefined,
      })
      saveConversation(r.conversation_id)
      setMessages((m) => [...m, ...(r.messages || []).filter((x) => x.role === 'agent')])
      await refreshCount()
    } catch (e) {
      setMessages((m) => [
        ...m,
        { role: 'agent', content_type: 'text', content: '抱歉，出错了：' + e.message, payload: null },
      ])
    } finally {
      setLoading(false)
    }
  }

  function openScene(scene) {
    const form = {}
    for (const f of scene.fields || []) {
      form[f.key] = f.type === 'select' ? f.options[0] : ''
    }
    setSceneForm(form)
    setSceneOpen(scene)
  }

  function submitScene() {
    const scene = sceneOpen
    if (!scene) return
    for (const f of scene.fields || []) {
      const value = String(sceneForm[f.key] ?? '').trim()
      if (!value) {
        if (f.optional) continue
        setSceneForm((s) => ({ ...s, _err: `请填写${f.label}` }))
        return
      }
      if (f.type === 'number' && !(Number(value) > 0)) {
        setSceneForm((s) => ({ ...s, _err: `${f.label}需要大于 0` }))
        return
      }
    }
    const message = scene.build(sceneForm)
    setSceneOpen(null)
    send(message)
  }

  async function normalizeImage(asset) {
    // 手机相机可能输出 HEIC/HEIF 或超大图，统一转成 JPEG 后再上传
    try {
      const out = await manipulateAsync(asset.uri, [], {
        compress: 0.85,
        format: SaveFormat.JPEG,
      })
      return {
        ...asset,
        uri: out.uri,
        fileName: `invoice_${Date.now()}.jpg`,
        mimeType: 'image/jpeg',
      }
    } catch (e) {
      return asset
    }
  }

  async function importPicked(asset) {
    if (!asset || importing) return
    const normalized = await normalizeImage(asset)
    const file = filePart(normalized, 'invoice.jpg')
    setMessages((m) => [
      ...m,
      { role: 'user', content_type: 'text', content: `导入数电票：${file.name}`, payload: null },
    ])
    setImporting(true)
    setTimeout(scroll, 50)
    try {
      const r = await api.importInvoice(file, conversationId)
      saveConversation(r.conversation_id)
      const card = (r.messages || []).find((x) => x.content_type === 'confirm_card')
      const invoiceObj = card?.payload?.action?.invoice?.invoice
      const invoiceNo = invoiceObj?.invoice_no
      if (card?.id && invoiceNo && !invoiceObj?._file_url) {
        invoiceFilesRef.current[card.id] = { file, invoiceNo }
      }
      setMessages((m) => [...m, ...(r.messages || [])])
    } catch (e) {
      setMessages((m) => [
        ...m,
        { role: 'agent', content_type: 'text', content: `导入失败：${e.message}`, payload: null },
      ])
    } finally {
      setImporting(false)
    }
  }

  async function pickDocument(kind) {
    setAttachOpen(false)
    try {
      const res = await DocumentPicker.getDocumentAsync({
        type: kind === 'invoice' ? ['application/xml', 'text/xml', 'application/pdf'] : ['image/*', 'application/pdf', 'application/xml'],
        copyToCacheDirectory: true,
        multiple: false,
      })
      if (res.canceled) return
      const asset = res.assets?.[0]
      if (kind === 'invoice') await importPicked(asset)
      return asset
    } catch (e) {
      // 用户取消或选择器不可用
    }
  }

  async function pickImage(kind, fromCamera) {
    setAttachOpen(false)
    try {
      if (fromCamera) {
        const perm = await ImagePicker.requestCameraPermissionsAsync()
        if (!perm.granted) {
          setMessages((m) => [
            ...m,
            { role: 'agent', content_type: 'text', content: '未获得相机权限，请在系统设置中允许后重试', payload: null },
          ])
          return
        }
      } else {
        const perm = await ImagePicker.requestMediaLibraryPermissionsAsync()
        if (!perm.granted) {
          setMessages((m) => [
            ...m,
            { role: 'agent', content_type: 'text', content: '未获得相册权限，请在系统设置中允许后重试', payload: null },
          ])
          return
        }
      }
      const res = fromCamera
        ? await ImagePicker.launchCameraAsync({ quality: 0.9 })
        : await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.9 })
      if (res.canceled) return
      const asset = res.assets?.[0]
      if (kind === 'invoice') await importPicked(asset)
      return asset
    } catch (e) {
      setMessages((m) => [
        ...m,
        { role: 'agent', content_type: 'text', content: `图片选择失败：${e.message}`, payload: null },
      ])
    }
  }

  function ev(id) {
    return evidenceMap[id] || { docs: [], reason: '', uploading: false, error: '' }
  }
  function setEv(id, patch) {
    setEvidenceMap((m) => ({ ...m, [id]: { ...ev(id), ...patch } }))
  }

  async function pickEvidence(m) {
    try {
      const res = await DocumentPicker.getDocumentAsync({
        type: ['image/*', 'application/pdf', 'application/xml'],
        copyToCacheDirectory: true,
        multiple: false,
      })
      if (res.canceled) return
      const asset = res.assets?.[0]
      if (!asset) return
      setEv(m.id, { uploading: true, error: '' })
      try {
        const doc = await api.uploadEvidence(filePart(asset, 'evidence'))
        setEv(m.id, { docs: [...ev(m.id).docs, doc], uploading: false })
      } catch (e) {
        setEv(m.id, { uploading: false, error: e.message })
      }
    } catch (e) {
      // 忽略
    }
  }

  async function confirmAction(m, ok) {
    if (acting || !m.id) return
    setActing(true)
    const state = evidenceMap[m.id] || { docs: [], reason: '' }
    try {
      const r = await api.confirmAgentAction({
        conversation_id: conversationId,
        message_id: m.id,
        confirm: ok,
        document_ids: ok ? state.docs.map((d) => d.id) : [],
        exception_reason: ok ? state.reason || undefined : undefined,
      })
      const updated = (r.messages || []).find((x) => x.id === m.id)
      setMessages((list) => {
        const next = updated ? list.map((x) => (x.id === m.id ? updated : x)) : [...list]
        return [...next, ...(r.messages || []).filter((x) => x.id !== m.id)]
      })
      setEvidenceMap((map) => {
        const next = { ...map }
        delete next[m.id]
        return next
      })
      await refreshCount()
      if (ok) {
        const saved = invoiceFilesRef.current[m.id]
        if (saved) {
          try {
            const vs = await api.listVouchers(tenantId)
            const target = vs.find((v) => v.summary && v.summary.includes(saved.invoiceNo))
            if (target) await api.uploadAttachment(target.id, saved.file, 'invoice')
          } catch (e) {
            // 附件上传失败不影响已入账结果
          }
          delete invoiceFilesRef.current[m.id]
        }
        bumpData()
      }
    } catch (e) {
      setMessages((list) => [
        ...list,
        { role: 'agent', content_type: 'text', content: '操作失败：' + e.message, payload: null },
      ])
    } finally {
      setActing(false)
      scroll()
    }
  }

  if (mode === 'entry') {
    return <VoucherEntry onBack={() => setMode('chat')} onDone={() => setMode('chat')} />
  }

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior={Platform.OS === 'ios' ? 'padding' : undefined}>
      <View style={{ flex: 1 }}>
        <View
          style={{
            flexDirection: 'row',
            alignItems: 'center',
            gap: 10,
            paddingHorizontal: 16,
            paddingTop: 10,
            paddingBottom: 12,
            borderBottomWidth: 1,
            borderBottomColor: C.border,
            backgroundColor: C.bgElev,
          }}
        >
          <LinearGradient colors={GRAD} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ width: 36, height: 36, borderRadius: 11, alignItems: 'center', justifyContent: 'center' }}>
            <Text style={tx(16, '#04101e', '800')}>云</Text>
          </LinearGradient>
          <View style={{ flex: 1 }}>
            <Text style={tx(15, C.text, '700')}>AI 好会计</Text>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 5, marginTop: 1 }}>
              <View style={{ width: 6, height: 6, borderRadius: 3, backgroundColor: C.success }} />
              <Text style={tx(11, C.text3)}>在线 · 已入账 {autoCount} 笔</Text>
            </View>
          </View>
          {uiMode === 'pro' ? (
            <Btn variant="soft" size="sm" onPress={() => setMode('entry')}>
              ＋ 记一笔
            </Btn>
          ) : null}
        </View>

        <ScrollView
          ref={scrollRef}
          style={{ flex: 1 }}
          contentContainerStyle={{ paddingHorizontal: 14, paddingTop: 14, paddingBottom: 10 }}
          showsVerticalScrollIndicator={false}
          keyboardShouldPersistTaps="handled"
        >
          <Text style={tx(11, C.text3, '400', { textAlign: 'center', marginBottom: 14, fontFamily: C.fontNum })}>今天</Text>
          {messages.map((m, i) => (
            <MessageRow
              key={m.id || i}
              m={m}
              uiMode={uiMode}
              acting={acting}
              evidence={evidenceMap[m.id]}
              onConfirm={confirmAction}
              onPickEvidence={pickEvidence}
              onReason={(v) => setEv(m.id, { reason: v })}
              onMarkNoEvidence={(m2) => {
                if (!ev(m2.id).reason) setEv(m2.id, { reason: '暂缺，月底前补' })
              }}
            />
          ))}
          {loading ? (
            <View style={{ flexDirection: 'row', marginBottom: 16, alignItems: 'flex-start' }}>
              <Avatar />
              <View style={{ backgroundColor: C.surface2, borderWidth: 1, borderColor: C.border, borderRadius: 14, borderTopLeftRadius: 4, paddingVertical: 10, paddingHorizontal: 13 }}>
                <Text style={tx(14, C.text)}>思考中…</Text>
              </View>
            </View>
          ) : null}
        </ScrollView>

        <View style={{ paddingHorizontal: 14, paddingTop: 8, paddingBottom: 10, backgroundColor: C.bgElev, borderTopWidth: 1, borderTopColor: C.border }}>
          {uiMode === 'boss' ? (
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, paddingBottom: 8 }}>
              <Text style={tx(12, C.text3)}>记一笔</Text>
              <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 6 }}>
                {SCENES.map((s) => (
                  <Pressable
                    key={s.key}
                    onPress={() => openScene(s)}
                    style={{ flexDirection: 'row', alignItems: 'center', gap: 4, paddingVertical: 6, paddingHorizontal: 10, borderRadius: 999, backgroundColor: C.surface2, borderWidth: 1, borderColor: C.border }}
                  >
                    <Text style={tx(11, C.brand, '600')}>{s.icon}</Text>
                    <Text style={tx(12, C.text)}>{s.label}</Text>
                  </Pressable>
                ))}
              </ScrollView>
            </View>
          ) : null}

          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, backgroundColor: C.surface, borderWidth: 1, borderColor: C.border, borderRadius: 14, paddingVertical: 8, paddingHorizontal: 10 }}>
            <Pressable
              onPress={() => !importing && setAttachOpen(true)}
              style={{ width: 30, height: 30, borderRadius: 15, borderWidth: 1, borderColor: C.border2, backgroundColor: C.surface2, alignItems: 'center', justifyContent: 'center' }}
            >
              <Text style={tx(18, C.cyan)}>{importing ? '…' : '＋'}</Text>
            </Pressable>
            <TextInput
              value={input}
              onChangeText={setInput}
              onSubmitEditing={() => send()}
              returnKeyType="send"
              placeholder="问我任何财务问题…"
              placeholderTextColor={C.text3}
              style={{ flex: 1, color: C.text, fontSize: 14, fontFamily: C.font, paddingVertical: 0 }}
            />
            <Pressable onPress={() => send()} style={{ width: 32, height: 32, borderRadius: 10, overflow: 'hidden' }}>
              <LinearGradient colors={GRAD} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
                <Text style={tx(14, '#04101e', '700')}>➤</Text>
              </LinearGradient>
            </Pressable>
          </View>
        </View>
      </View>

      <Sheet visible={!!sceneOpen} onClose={() => setSceneOpen(null)} title={sceneOpen?.title}>
        {(sceneOpen?.fields || []).map((f) => (
          <View key={f.key} style={{ marginBottom: 10 }}>
            <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>{f.label}</Text>
            {f.type === 'select' ? (
              <Select
                value={sceneForm[f.key]}
                options={(f.options || []).map((o) => ({ value: o, label: o }))}
                onChange={(v) => setSceneForm((s) => ({ ...s, [f.key]: v }))}
              />
            ) : (
              <Input
                value={sceneForm[f.key]}
                onChangeText={(v) => setSceneForm((s) => ({ ...s, [f.key]: v }))}
                keyboardType={f.type === 'number' ? 'decimal-pad' : 'default'}
                placeholder={f.placeholder}
              />
            )}
          </View>
        ))}
        {sceneForm._err ? <Text style={tx(12, C.danger, '400', { marginBottom: 8 })}>{sceneForm._err}</Text> : null}
        <View style={{ flexDirection: 'row', gap: 10, marginTop: 6 }}>
          <Btn variant="ghost" onPress={() => setSceneOpen(null)} style={{ flex: 1 }}>
            取消
          </Btn>
          <Btn onPress={submitScene} style={{ flex: 2 }}>
            生成记账确认
          </Btn>
        </View>
      </Sheet>

      <Sheet visible={attachOpen} onClose={() => setAttachOpen(false)} title="导入数电票">
        <AttachOption icon="文" title="选择文件" sub="支持数电票 XML / PDF" onPress={() => pickDocument('invoice')} />
        <AttachOption icon="相" title="从相册选择" sub="支持 JPG / PNG 发票照片" onPress={() => pickImage('invoice', false)} />
        <AttachOption icon="拍" title="拍照上传" sub="对准发票，保持画面清晰" onPress={() => pickImage('invoice', true)} />
      </Sheet>
    </KeyboardAvoidingView>
  )
}

function AttachOption({ icon, title, sub, onPress }) {
  return (
    <Pressable onPress={onPress} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, paddingVertical: 12, borderBottomWidth: 1, borderBottomColor: C.border }}>
      <View style={{ width: 34, height: 34, borderRadius: 10, backgroundColor: C.infoBg, alignItems: 'center', justifyContent: 'center' }}>
        <Text style={tx(12, C.cyan, '700')}>{icon}</Text>
      </View>
      <View>
        <Text style={tx(14, C.text, '600')}>{title}</Text>
        <Text style={tx(11.5, C.text3, '400', { marginTop: 3 })}>{sub}</Text>
      </View>
    </Pressable>
  )
}

function Avatar() {
  return (
    <LinearGradient colors={GRAD} start={{ x: 0, y: 0 }} end={{ x: 1, y: 1 }} style={{ width: 28, height: 28, borderRadius: 9, alignItems: 'center', justifyContent: 'center', marginRight: 8, marginTop: 2 }}>
      <Text style={tx(12, '#04101e', '800')}>云</Text>
    </LinearGradient>
  )
}

function MessageRow({ m, uiMode, acting, evidence, onConfirm, onPickEvidence, onReason, onMarkNoEvidence }) {
  if (m.role === 'user') {
    return (
      <View style={{ flexDirection: 'row', justifyContent: 'flex-end', marginBottom: 16 }}>
        <View style={{ maxWidth: 300, backgroundColor: C.brand, borderRadius: 14, borderTopRightRadius: 4, paddingVertical: 10, paddingHorizontal: 13 }}>
          <Text style={tx(14, '#fff', '600', { lineHeight: 22 })}>{m.content}</Text>
        </View>
      </View>
    )
  }

  const isBoss = uiMode !== 'pro'

  return (
    <View style={{ flexDirection: 'row', marginBottom: 16, alignItems: 'flex-start' }}>
      <Avatar />
      <View style={{ maxWidth: 310, gap: 8 }}>
        {m.content ? (
          <View style={{ backgroundColor: C.surface2, borderWidth: 1, borderColor: C.border, borderRadius: 14, borderTopLeftRadius: 4, paddingVertical: 10, paddingHorizontal: 13 }}>
            <Text style={tx(14, C.text, '400', { lineHeight: 22 })}>{m.content}</Text>
          </View>
        ) : null}

        {m.content_type === 'kpi_card' && m.payload ? (
          <Card style={{ padding: 0, overflow: 'hidden' }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, padding: 12 }}>
              <View style={{ width: 24, height: 24, borderRadius: 8, backgroundColor: C.infoBg, alignItems: 'center', justifyContent: 'center' }}>
                <Text style={tx(11, C.info)}>▤</Text>
              </View>
              <Text style={tx(13, C.text, '700')}>{m.payload.title}</Text>
            </View>
            {(m.payload.kpis || []).map((k, j) => (
              <View key={j} style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 10, paddingHorizontal: 13, borderTopWidth: 1, borderTopColor: C.border }}>
                <Text style={tx(13, C.text2)}>{k.label}</Text>
                <Text style={tx(13, C.success, '600', { fontFamily: C.fontNum })}>{k.value}</Text>
              </View>
            ))}
          </Card>
        ) : null}

        {m.content_type === 'summary_card' && m.payload ? (
          <Card style={{ padding: 0, overflow: 'hidden' }}>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, padding: 12 }}>
              <View style={{ width: 24, height: 24, borderRadius: 8, backgroundColor: C.successBg, alignItems: 'center', justifyContent: 'center' }}>
                <Text style={tx(11, C.success)}>☰</Text>
              </View>
              <Text style={tx(13, C.text, '700')}>{m.payload.title}</Text>
            </View>
            {(m.payload.rows || []).map((r, j) => (
              <View key={j} style={{ paddingVertical: 9, paddingHorizontal: 13, borderTopWidth: 1, borderTopColor: C.border }}>
                <Text style={tx(13, C.text, '600')}>{r.label}</Text>
                {r.sub ? <Text style={tx(11, C.text3, '400', { marginTop: 1 })}>{r.sub}</Text> : null}
              </View>
            ))}
          </Card>
        ) : null}

        {m.content_type === 'confirm_card' && m.payload ? (
          <ConfirmCard
            m={m}
            uiMode={uiMode}
            isBoss={isBoss}
            acting={acting}
            evidence={evidence}
            onConfirm={onConfirm}
            onPickEvidence={onPickEvidence}
            onReason={onReason}
            onMarkNoEvidence={onMarkNoEvidence}
          />
        ) : null}
      </View>
    </View>
  )
}

function ConfirmCard({ m, uiMode, isBoss, acting, evidence, onConfirm, onPickEvidence, onReason, onMarkNoEvidence }) {
  const p = m.payload
  const status = p.status
  const tone = status === 'pending' ? 'low' : status === 'confirmed' ? 'high' : 'danger'
  const statusLabel = status === 'pending' ? '待确认' : status === 'confirmed' ? '已确认' : '已取消'
  const [vouchersOpen, setVouchersOpen] = useState(uiMode === 'pro')

  return (
    <Card style={{ padding: 0, overflow: 'hidden', borderColor: C.border2 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8, paddingTop: 11, paddingHorizontal: 13, paddingBottom: 8 }}>
        <Tag tone={tone}>{statusLabel}</Tag>
        <Text style={tx(13, C.text, '700', { flex: 1 })}>{p.title}</Text>
      </View>

      <View style={{ paddingHorizontal: 13, paddingBottom: 10 }}>
        {(p.business_impact || []).length ? (
          <View style={{ paddingTop: 4, paddingBottom: 6 }}>
            {p.business_impact.map((r, j) => (
              <View key={j} style={{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 5 }}>
                <Text style={tx(13, C.text2)}>{r.label}</Text>
                <Text
                  style={tx(13, r.tone === 'good' ? C.success : r.tone === 'bad' ? C.danger : C.text, '600', {
                    fontFamily: C.fontNum,
                  })}
                >
                  {r.value}
                </Text>
              </View>
            ))}
          </View>
        ) : null}

        {(p.rows || []).map((r, j) =>
          isBoss && isProfessionalRow(r.label) ? null : (
            <View key={j} style={{ paddingVertical: 4 }}>
              <Text style={tx(12.5, C.text, '600')}>{r.label}</Text>
              {r.sub ? <Text style={tx(11, C.text3, '400', { marginTop: 1 })}>{r.sub}</Text> : null}
            </View>
          )
        )}
      </View>

      {p.vouchers && p.vouchers.length ? (
        <View style={{ marginHorizontal: 13, marginBottom: 10, borderTopWidth: 1, borderTopColor: C.border, paddingTop: 8 }}>
          <Pressable onPress={() => setVouchersOpen(!vouchersOpen)} style={{ paddingVertical: 4 }}>
            <Text style={tx(12, C.text3)}>{vouchersOpen ? '▾ ' : '▸ '}查看会计处理（专业）</Text>
          </Pressable>
          {vouchersOpen ? (
            <View style={{ gap: 8, marginTop: 6 }}>
              {p.vouchers.map((v, vi) => (
                <View key={vi} style={{ borderWidth: 1, borderColor: C.border2, borderRadius: 9, padding: 9, backgroundColor: C.surface2 }}>
                  <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginBottom: 4 }}>
                    <Text style={tx(12, C.text, '700', { flex: 1 })}>
                      {vi + 1}. {v.summary}
                    </Text>
                    <Text style={tx(11, C.text3)}>{v.date}</Text>
                  </View>
                  {(v.entries || []).map((e, ei) => (
                    <View key={ei} style={{ flexDirection: 'row', alignItems: 'center', gap: 8, paddingVertical: 2 }}>
                      {e.direction === '贷' ? <View style={{ width: 20 }} /> : null}
                      <View style={{ width: 18, height: 18, borderRadius: 4, backgroundColor: e.direction === '借' ? C.infoBg : C.successBg, alignItems: 'center', justifyContent: 'center' }}>
                        <Text style={tx(11, e.direction === '借' ? C.info : C.success, '700')}>{e.direction}</Text>
                      </View>
                      <Text style={tx(12, C.text2, '400', { flex: 1 })}>{e.account}</Text>
                      <Text style={tx(12, C.text, '400', { fontFamily: C.fontNum })}>¥{e.amount}</Text>
                    </View>
                  ))}
                  <View style={{ borderTopWidth: 1, borderTopColor: C.border, marginTop: 4, paddingTop: 4, alignItems: 'flex-end' }}>
                    <Text style={tx(11.5, C.text3)}>
                      合计 <Text style={tx(11.5, C.text, '700')}>¥{v.total}</Text>
                    </Text>
                  </View>
                </View>
              ))}
            </View>
          ) : null}
        </View>
      ) : null}

      {status === 'pending' ? (
        <View style={{ marginHorizontal: 13, marginBottom: 10, padding: 10, borderRadius: 10, backgroundColor: 'rgba(255,255,255,0.04)', borderWidth: 1, borderStyle: 'dashed', borderColor: C.border }}>
          <Text style={tx(12, C.text2, '600')}>记账依据</Text>
          <Text style={tx(11, C.text3, '400', { lineHeight: 17, marginTop: 4 })}>
            有发票、回单或合同请上传；也可先记，月结前补齐。
          </Text>
          {evidence?.docs?.length ? (
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6, marginTop: 6 }}>
              {evidence.docs.map((d, di) => (
                <View key={di} style={{ backgroundColor: C.infoBg, borderRadius: 999, paddingVertical: 3, paddingHorizontal: 8 }}>
                  <Text style={tx(11, C.info)}>
                    {d.type_label} · {d.filename || '已上传'}
                  </Text>
                </View>
              ))}
            </View>
          ) : null}
          <View style={{ flexDirection: 'row', gap: 8, marginTop: 8 }}>
            <Btn variant="soft" size="sm" onPress={() => onPickEvidence(m)}>
              {evidence?.uploading ? '上传中…' : '＋ 上传依据'}
            </Btn>
            <Btn variant="ghost" size="sm" onPress={() => onMarkNoEvidence(m)}>
              暂缺依据
            </Btn>
          </View>
          {evidence?.reason ? (
            <Input
              value={evidence.reason}
              onChangeText={(v) => onReason(v)}
              placeholder="说明暂缺原因，例如：供应商月底补票"
              style={{ marginTop: 8, fontSize: 12 }}
            />
          ) : null}
          {evidence?.error ? <Text style={tx(11, C.danger, '400', { marginTop: 6 })}>{evidence.error}</Text> : null}
        </View>
      ) : null}

      {status === 'pending' ? (
        <View style={{ flexDirection: 'row', gap: 8, paddingHorizontal: 13, paddingBottom: 12 }}>
          <Btn onPress={() => onConfirm(m, true)} size="sm" style={{ flex: 1 }}>
            {acting ? '处理中…' : '确认记账'}
          </Btn>
          <Btn variant="ghost" onPress={() => onConfirm(m, false)} size="sm" style={{ flex: 1 }}>
            取消
          </Btn>
        </View>
      ) : null}
    </Card>
  )
}
