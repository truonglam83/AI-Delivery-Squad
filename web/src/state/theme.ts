import { useEffect, useState } from 'react'
import { store } from './store'

export type Theme = 'light' | 'dark'
const KEY = 'ads-theme'

const systemTheme = (): Theme => (typeof matchMedia !== 'undefined' && matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')
const saved = (): Theme | null => {
  const v = store.get(KEY)
  return v === 'light' || v === 'dark' ? v : null
}

/** Gọi trước khi render để không bị nháy màu. Chưa chọn thì theo hệ điều hành. */
export function applyTheme(t: Theme = saved() ?? systemTheme()) {
  document.documentElement.dataset.theme = t
  return t
}

export function useTheme() {
  const [theme, setTheme] = useState<Theme>(() => saved() ?? systemTheme())
  useEffect(() => {
    applyTheme(theme)
  }, [theme])
  useEffect(() => {
    if (typeof matchMedia === 'undefined') return
    const mq = matchMedia('(prefers-color-scheme: dark)')
    const on = () => !saved() && setTheme(systemTheme())
    mq.addEventListener('change', on)
    return () => mq.removeEventListener('change', on)
  }, [])
  const toggle = () => {
    const next: Theme = theme === 'dark' ? 'light' : 'dark'
    store.set(KEY, next)
    setTheme(next)
  }
  return { theme, toggle }
}
