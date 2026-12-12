import { createContext, useContext, useState, type ReactNode } from 'react'
import type { Member, ProjectConfig, Role } from '../api'

/**
 * Người dùng hiện tại. Khi có OAuth GitHub (Phase 4), lấy từ /api/me.
 * Hiện tại chọn người bằng ô "Đăng nhập với vai" trên thanh trên để thử từng role.
 */
interface Session {
  me?: Member
  setLogin: (login: string) => void
  has: (...roles: Role[]) => boolean
}

const Ctx = createContext<Session>({ setLogin: () => {}, has: () => false })

export function SessionProvider({ project, children }: { project?: ProjectConfig; children: ReactNode }) {
  const [login, setLoginState] = useState(() => localStorage.getItem('ads-login') ?? 'an')
  const me = project?.members.find((m) => m.login === login) ?? project?.members[0]
  const setLogin = (l: string) => {
    localStorage.setItem('ads-login', l)
    setLoginState(l)
  }
  const has = (...roles: Role[]) => !!me && me.roles.some((r) => roles.includes(r))
  return <Ctx.Provider value={{ me, setLogin, has }}>{children}</Ctx.Provider>
}

export const useSession = () => useContext(Ctx)

export const ROLE_LABEL: Record<Role, string> = { pm: 'PM', ba: 'BA', lead: 'Lead', dev: 'Dev', tester: 'Tester' }
