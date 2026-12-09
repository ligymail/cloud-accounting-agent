import AsyncStorage from '@react-native-async-storage/async-storage'

const cache = {}

export async function initStorage() {
  try {
    const keys = await AsyncStorage.getAllKeys()
    const pairs = await AsyncStorage.multiGet(keys)
    for (const [k, v] of pairs) cache[k] = v
  } catch (e) {
    // 首次启动或存储不可用时忽略
  }
}

export function getItem(key) {
  return cache[key] === undefined ? null : cache[key]
}

export async function setItem(key, value) {
  const v = String(value)
  cache[key] = v
  try {
    await AsyncStorage.setItem(key, v)
  } catch (e) {
    // 忽略持久化失败，内存仍可用
  }
}

export async function removeItem(key) {
  delete cache[key]
  try {
    await AsyncStorage.removeItem(key)
  } catch (e) {
    // 忽略
  }
}
