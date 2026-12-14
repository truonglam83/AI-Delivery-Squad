import { API_MODE } from '.'

/** Người đăng nhập bằng GitHub (token GitHub chỉ nằm ở server). */
export interface AuthUser {
  login: string
  name: string
  avatarUrl: string
}

export type AuthState =
  | { mode: 'demo' }
  | { mode: 'github'; user: AuthUser | null }

const BASE = import.meta.env.VITE_API_BASE ?? '/api'

/** Bản demo (mock) và server chưa cấu hình OAuth: không đăng nhập, chọn người ở thanh trên. */
export async function loadAuth(): Promise<AuthState> {
  if (API_MODE === 'mock') return { mode: 'demo' }
  const cfg = await fetch(`${BASE}/auth/config`, { credentials: 'include' }).then((r) => r.json())
  if (cfg.mode !== 'github') return { mode: 'demo' }
  const r = await fetch(`${BASE}/auth/me`, { credentials: 'include' })
  return { mode: 'github', user: r.ok ? await r.json() : null }
}

export const loginUrl = `${BASE}/auth/github/login`

export async function logout() {
  await fetch(`${BASE}/auth/logout`, { method: 'POST', credentials: 'include' })
  location.href = location.pathname
}
