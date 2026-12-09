import React, { useEffect, useRef, useState } from 'react'
import { Modal, Pressable, StyleSheet, Text, TextInput, View } from 'react-native'
import { LinearGradient } from 'expo-linear-gradient'
import { C, GRAD } from '../theme'

function DialogBtn({ children, onPress, ghost, danger }) {
  return (
    <Pressable
      onPress={onPress}
      style={[
        {
          flex: 1,
          borderRadius: 13,
          paddingVertical: 12,
          alignItems: 'center',
          borderWidth: 1,
          borderColor: ghost ? C.border2 : 'transparent',
          backgroundColor: ghost ? C.surface2 : danger ? C.danger : C.brand,
        },
      ]}
    >
      {!ghost ? (
        <LinearGradient
          colors={danger ? ['#fb7185', '#f43f5e'] : GRAD}
          start={{ x: 0, y: 0 }}
          end={{ x: 1, y: 1 }}
          style={[StyleSheet.absoluteFill, { borderRadius: 13 }]}
        />
      ) : null}
      <Text
        style={{
          fontSize: 14,
          fontWeight: '600',
          fontFamily: C.font,
          color: ghost ? C.text2 : '#04101e',
          zIndex: 1,
        }}
      >
        {children}
      </Text>
    </Pressable>
  )
}

export function DialogHost({ state, onClose }) {
  const [value, setValue] = useState('')
  const inputRef = useRef(null)

  useEffect(() => {
    if (state) {
      setValue(state.defaultValue != null ? String(state.defaultValue) : '')
      if (state.kind === 'prompt') {
        setTimeout(() => inputRef.current?.focus?.(), 120)
      }
    }
  }, [state])

  if (!state) return null

  const confirm = () => {
    if (state.kind === 'prompt') onClose(value)
    else onClose(true)
  }
  const cancel = () => onClose(state.kind === 'prompt' ? null : false)

  return (
    <Modal transparent visible animationType="fade" onRequestClose={cancel}>
      <View style={styles.mask}>
        <View style={styles.card}>
          <Text style={styles.title}>{state.title || ''}</Text>
          {state.message ? <Text style={styles.message}>{state.message}</Text> : null}
          {state.kind === 'prompt' ? (
            <TextInput
              ref={inputRef}
              value={value}
              onChangeText={setValue}
              placeholder={state.placeholder || ''}
              placeholderTextColor={C.text3}
              keyboardType={state.keyboardType || 'default'}
              style={styles.input}
            />
          ) : null}
          <View style={{ flexDirection: 'row', gap: 10, marginTop: 16 }}>
            {state.kind !== 'alert' ? (
              <DialogBtn ghost onPress={cancel}>
                {state.cancelText || '取消'}
              </DialogBtn>
            ) : null}
            <DialogBtn onPress={confirm} danger={!!state.danger}>
              {state.confirmText || '确定'}
            </DialogBtn>
          </View>
        </View>
      </View>
    </Modal>
  )
}

const styles = StyleSheet.create({
  mask: {
    flex: 1,
    backgroundColor: 'rgba(2,6,16,0.72)',
    alignItems: 'center',
    justifyContent: 'center',
    padding: 24,
  },
  card: {
    width: '100%',
    maxWidth: 340,
    backgroundColor: C.bgElev,
    borderRadius: 18,
    borderWidth: 1,
    borderColor: C.border2,
    padding: 18,
  },
  title: {
    fontSize: 16,
    fontWeight: '700',
    color: C.text,
    fontFamily: C.font,
  },
  message: {
    fontSize: 13,
    color: C.text2,
    lineHeight: 20,
    marginTop: 8,
    fontFamily: C.font,
  },
  input: {
    marginTop: 14,
    backgroundColor: C.surface,
    borderWidth: 1,
    borderColor: C.border,
    borderRadius: 10,
    paddingVertical: 10,
    paddingHorizontal: 12,
    color: C.text,
    fontSize: 14,
    fontFamily: C.font,
  },
})
