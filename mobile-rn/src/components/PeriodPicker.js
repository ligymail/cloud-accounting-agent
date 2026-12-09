import React, { useState } from 'react'
import { Modal, Pressable, StyleSheet, Text, View } from 'react-native'
import { C } from '../theme'
import { monthLabel } from '../utils'
import { useApp } from '../store/AppContext'
import { tx } from './ui'

const pad = (n) => String(n).padStart(2, '0')

export function PeriodPicker({ style }) {
  const { period, setPeriod } = useApp()
  const [open, setOpen] = useState(false)
  const [year, setYear] = useState(Number((period || '').slice(0, 4)) || new Date().getFullYear())

  const pick = (m) => {
    setPeriod(`${year}-${pad(m)}`)
    setOpen(false)
  }

  return (
    <>
      <Pressable
        onPress={() => {
          setYear(Number((period || '').slice(0, 4)) || new Date().getFullYear())
          setOpen(true)
        }}
        style={[
          {
            backgroundColor: C.infoBg,
            borderRadius: 99,
            paddingVertical: 3,
            paddingHorizontal: 10,
            flexDirection: 'row',
            alignItems: 'center',
            gap: 4,
          },
          style,
        ]}
      >
        <Text style={tx(12, C.info, '600')}>{period}</Text>
        <Text style={tx(9, C.info)}>▾</Text>
      </Pressable>

      <Modal transparent visible={open} animationType="fade" onRequestClose={() => setOpen(false)}>
        <Pressable style={styles.mask} onPress={() => setOpen(false)}>
          <Pressable style={styles.card} onPress={() => {}}>
            <Text style={tx(15, C.text, '700', { marginBottom: 4 })}>选择会计期间</Text>
            <View style={styles.yearRow}>
              <Pressable onPress={() => setYear(year - 1)} hitSlop={10}>
                <Text style={tx(20, C.text2)}>‹</Text>
              </Pressable>
              <Text style={tx(16, C.text, '700')}>{year} 年</Text>
              <Pressable onPress={() => setYear(year + 1)} hitSlop={10}>
                <Text style={tx(20, C.text2)}>›</Text>
              </Pressable>
            </View>
            <View style={styles.grid}>
              {Array.from({ length: 12 }, (_, i) => i + 1).map((m) => {
                const p = `${year}-${pad(m)}`
                const active = p === period
                return (
                  <Pressable key={m} onPress={() => pick(m)} style={[styles.cell, active && styles.cellActive]}>
                    <Text style={tx(13, active ? '#04101e' : C.text2, active ? '700' : '400')}>
                      {m} 月
                    </Text>
                  </Pressable>
                )
              })}
            </View>
            <Text style={tx(11, C.text3, '400', { marginTop: 10 })}>
              当前：{monthLabel(period)}
            </Text>
          </Pressable>
        </Pressable>
      </Modal>
    </>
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
  yearRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginVertical: 14,
  },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  cell: {
    width: '30%',
    paddingVertical: 10,
    borderRadius: 10,
    backgroundColor: C.surface2,
    alignItems: 'center',
  },
  cellActive: { backgroundColor: C.cyan },
})
