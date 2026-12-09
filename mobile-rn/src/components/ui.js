import React, { useState } from 'react'
import {
  ActivityIndicator,
  Modal,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  View,
} from 'react-native'
import { LinearGradient } from 'expo-linear-gradient'
import { C, GRAD } from '../theme'
import { useApp } from '../store/AppContext'

export const tx = (size = 13, color = C.text, weight = '400', extra = {}) => ({
  fontSize: size,
  color,
  fontWeight: weight,
  fontFamily: C.font,
  ...extra,
})

export function ScreenScroll({ children, style, contentStyle, ...rest }) {
  return (
    <ScrollView
      style={[{ flex: 1 }, style]}
      contentContainerStyle={[{ paddingHorizontal: 16, paddingTop: 8, paddingBottom: 28 }, contentStyle]}
      showsVerticalScrollIndicator={false}
      {...rest}
    >
      {children}
    </ScrollView>
  )
}

export function Card({ children, style }) {
  return (
    <View
      style={[
        {
          backgroundColor: C.surface,
          borderColor: C.border,
          borderWidth: 1,
          borderRadius: C.radius,
        },
        style,
      ]}
    >
      {children}
    </View>
  )
}

export function Btn({ children, onPress, variant = 'primary', size, disabled, style }) {
  const small = size === 'sm'
  const bg =
    variant === 'primary' ? null : variant === 'soft' ? C.infoBg : C.surface2
  const border = variant === 'ghost' ? C.border2 : variant === 'soft' ? C.border : 'transparent'
  const textColor = variant === 'primary' ? '#04101e' : variant === 'soft' ? C.cyan : C.text2
  return (
    <Pressable
      onPress={disabled ? undefined : onPress}
      style={({ pressed }) => [
        {
          borderRadius: small ? 10 : 13,
          paddingVertical: small ? 8 : 12,
          paddingHorizontal: small ? 14 : 16,
          alignItems: 'center',
          justifyContent: 'center',
          flexDirection: 'row',
          gap: 6,
          borderWidth: 1,
          borderColor: border,
          opacity: disabled ? 0.5 : pressed ? 0.85 : 1,
        },
        style,
      ]}
    >
      {variant === 'primary' ? (
        <LinearGradient
          colors={GRAD}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 1 }}
          style={[StyleSheet.absoluteFill, { borderRadius: small ? 10 : 13 }]}
        />
      ) : (
        <View style={[StyleSheet.absoluteFill, { backgroundColor: bg, borderRadius: small ? 10 : 13 }]} />
      )}
      <Text
        style={tx(small ? 13 : 14, textColor, '600', {
          textAlign: 'center',
          zIndex: 1,
        })}
      >
        {children}
      </Text>
    </Pressable>
  )
}

export function Tag({ children, tone = 'mute', onPress, style }) {
  const map = {
    high: [C.successBg, C.success],
    success: [C.successBg, C.success],
    low: [C.warningBg, C.warning],
    warning: [C.warningBg, C.warning],
    danger: [C.dangerBg, C.danger],
    info: [C.infoBg, C.info],
    mute: [C.surface2, C.text3],
  }
  const [bg, fg] = map[tone] || map.mute
  const body = (
    <View
      style={[
        {
          backgroundColor: bg,
          borderRadius: 999,
          paddingVertical: 3,
          paddingHorizontal: 9,
          alignSelf: 'flex-start',
        },
        style,
      ]}
    >
      <Text style={tx(11, fg, '600')}>{children}</Text>
    </View>
  )
  return onPress ? <Pressable onPress={onPress}>{body}</Pressable> : body
}

export function SectionTitle({ children, right, style }) {
  return (
    <View
      style={[
        {
          flexDirection: 'row',
          alignItems: 'center',
          justifyContent: 'space-between',
          marginTop: 20,
          marginBottom: 12,
          marginHorizontal: 2,
        },
        style,
      ]}
    >
      <Text style={tx(15, C.text, '700')}>{children}</Text>
      {right}
    </View>
  )
}

export function RowKV({ k, v, vColor = C.text, sub, onPress, style }) {
  return (
    <Pressable onPress={onPress} disabled={!onPress} style={[{ flexDirection: 'row', justifyContent: 'space-between', paddingVertical: 6, alignItems: 'center' }, style]}>
      <Text style={[tx(13, C.text2), { flex: 1, paddingRight: 10 }]}>{k}</Text>
      {sub ? <Text style={tx(11, C.text3, '400', { marginRight: 6 })}>{sub}</Text> : null}
      <Text style={tx(13, vColor, '400', { fontFamily: C.fontNum })}>{v}</Text>
    </Pressable>
  )
}

export function Empty({ children, style }) {
  return <Text style={[tx(13, C.text3, '400', { textAlign: 'center', paddingVertical: 40 }), style]}>{children}</Text>
}

export function Seg({ options, value, onChange, style }) {
  return (
    <View
      style={[
        {
          flexDirection: 'row',
          backgroundColor: C.surface,
          borderRadius: 12,
          padding: 4,
          marginBottom: 12,
        },
        style,
      ]}
    >
      {options.map((o) => {
        const active = o.value === value
        return (
          <Pressable key={o.value} onPress={() => onChange(o.value)} style={{ flex: 1 }}>
            {active ? (
              <LinearGradient
                colors={GRAD}
                start={{ x: 0, y: 0 }}
                end={{ x: 1, y: 1 }}
                style={{ borderRadius: 9, paddingVertical: 8, alignItems: 'center' }}
              >
                <Text style={tx(13, '#04101e', '600')}>{o.label}</Text>
              </LinearGradient>
            ) : (
              <View style={{ paddingVertical: 8, alignItems: 'center' }}>
                <Text style={tx(13, C.text3, '600')}>{o.label}</Text>
              </View>
            )}
          </Pressable>
        )
      })}
    </View>
  )
}

export function Bar({ pct, color = GRAD, trackColor = C.surface2, height = 10 }) {
  return (
    <View style={{ flex: 1, height, backgroundColor: trackColor, borderRadius: height / 2, overflow: 'hidden' }}>
      <View style={{ width: `${Math.max(0, Math.min(100, pct || 0))}%`, height: '100%', borderRadius: height / 2, overflow: 'hidden' }}>
        {Array.isArray(color) ? (
          <LinearGradient colors={color} start={{ x: 0, y: 0 }} end={{ x: 1, y: 0 }} style={{ flex: 1 }} />
        ) : (
          <View style={{ flex: 1, backgroundColor: color }} />
        )}
      </View>
    </View>
  )
}

export function Field({ label, children, style }) {
  return (
    <View style={[{ marginBottom: 14 }, style]}>
      {label ? <Text style={tx(12, C.text2, '400', { marginBottom: 6 })}>{label}</Text> : null}
      {children}
    </View>
  )
}

export function Input(props) {
  return (
    <TextInput
      placeholderTextColor={C.text3}
      {...props}
      style={[
        {
          backgroundColor: C.surface,
          borderColor: C.border,
          borderWidth: 1,
          borderRadius: 10,
          paddingVertical: 11,
          paddingHorizontal: 12,
          color: C.text,
          fontSize: 14,
          fontFamily: C.font,
        },
        props.style,
      ]}
    />
  )
}

export function Select({ value, options, onChange, placeholder = '请选择', style }) {
  const [open, setOpen] = useState(false)
  const current = options.find((o) => String(o.value) === String(value))
  return (
    <>
      <Pressable
        onPress={() => setOpen(true)}
        style={[
          {
            backgroundColor: C.surface,
            borderColor: C.border,
            borderWidth: 1,
            borderRadius: 10,
            paddingVertical: 12,
            paddingHorizontal: 12,
            flexDirection: 'row',
            alignItems: 'center',
          },
          style,
        ]}
      >
        <Text numberOfLines={1} style={tx(14, current ? C.text : C.text3, '400', { flex: 1 })}>
          {current ? current.label : placeholder}
        </Text>
        <Text style={tx(11, C.text3)}>▾</Text>
      </Pressable>
      <Modal transparent visible={open} animationType="fade" onRequestClose={() => setOpen(false)}>
        <Pressable style={{ flex: 1, backgroundColor: 'rgba(2,6,16,0.72)', justifyContent: 'flex-end' }} onPress={() => setOpen(false)}>
          <Pressable style={{ backgroundColor: C.bgElev, borderTopLeftRadius: 16, borderTopRightRadius: 16, maxHeight: '70%', paddingBottom: 24 }} onPress={() => {}}>
            <Text style={tx(15, C.text, '700', { padding: 16 })}>{placeholder}</Text>
            <ScrollView>
              {options.map((o) => (
                <Pressable
                  key={String(o.value)}
                  onPress={() => {
                    onChange(o.value)
                    setOpen(false)
                  }}
                  style={{ paddingVertical: 14, paddingHorizontal: 16, borderTopWidth: 1, borderTopColor: C.border }}
                >
                  <Text style={tx(14, String(o.value) === String(value) ? C.cyan : C.text)}>{o.label}</Text>
                </Pressable>
              ))}
            </ScrollView>
          </Pressable>
        </Pressable>
      </Modal>
    </>
  )
}

export function Collapsible({ title, defaultOpen = false, children, style }) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <View style={style}>
      <Pressable onPress={() => setOpen(!open)} style={{ paddingVertical: 9, paddingHorizontal: 2 }}>
        <Text style={tx(12, C.text3)}>
          {open ? '▾ ' : '▸ '}
          {title}
        </Text>
      </Pressable>
      {open ? children : null}
    </View>
  )
}

export function Loading({ label = '加载中…' }) {
  return (
    <View style={{ paddingVertical: 40, alignItems: 'center' }}>
      <ActivityIndicator color={C.cyan} />
      <Text style={tx(13, C.text3, '400', { marginTop: 10 })}>{label}</Text>
    </View>
  )
}

export function NavBar({ title, right, style }) {
  return (
    <View style={[{ flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: 2, marginBottom: 16 }, style]}>
      <Text style={tx(17, C.text, '700', { letterSpacing: -0.3 })}>{title}</Text>
      <View style={{ flex: 1 }} />
      {right}
    </View>
  )
}

export function SubHeader({ title, right }) {
  const { closeSub } = useApp()
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10, marginTop: 2, marginBottom: 16 }}>
      <Pressable
        onPress={closeSub}
        style={{
          width: 34,
          height: 34,
          borderRadius: 11,
          backgroundColor: C.surface2,
          borderWidth: 1,
          borderColor: C.border,
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <Text style={{ color: C.text, fontSize: 20, lineHeight: 22 }}>‹</Text>
      </Pressable>
      <Text style={tx(17, C.text, '700')}>{title}</Text>
      <View style={{ flex: 1 }} />
      {right}
    </View>
  )
}

export function Sheet({ visible, onClose, title, children }) {
  return (
    <Modal transparent visible={visible} animationType="slide" onRequestClose={onClose}>
      <Pressable style={{ flex: 1, backgroundColor: 'rgba(2,6,16,0.68)', justifyContent: 'flex-end' }} onPress={onClose}>
        <Pressable
          style={{
            backgroundColor: C.bgElev,
            borderTopLeftRadius: 16,
            borderTopRightRadius: 16,
            borderTopWidth: 1,
            borderColor: C.border2,
            padding: 16,
            paddingBottom: 28,
          }}
          onPress={() => {}}
        >
          <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: 12 }}>
            <Text style={tx(16, C.text, '700')}>{title}</Text>
            <Pressable onPress={onClose} hitSlop={10}>
              <Text style={tx(16, C.text3)}>✕</Text>
            </Pressable>
          </View>
          {children}
        </Pressable>
      </Pressable>
    </Modal>
  )
}
