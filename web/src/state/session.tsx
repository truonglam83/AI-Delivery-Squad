import { createContext, useContext, useState, type ReactNode } from 'react'
import type { Member, Role } from '../api'
import type { AuthUser } from '../api/auth'
import { store } from './store'
import { WsCtx } from './workspace'

/**
 * Người dùng hiện tại (chưa có đăng nhập thật: chọn người ở thanh trên để thử từng role).
 * Role lấy theo thành viên của workspace đang mở, nên cùng một người có thể là dev ở workspace này, lead ở workspace khác.
 */
interface Session {
  login: string
  people: Member[]
  setLogin: (login: string) => void
  /** Có khi đăng nhập thật bằng GitHub; bản demo thì không có, chọn người ở thanh trên. */
  user?: AuthUser
}

const Ctx = createContext<Session>({ login: '', people: [], setLogin: () => {} })

export function SessionProvider({ people, user, children }: { people: Member[]; user?: AuthUser; children: ReactNode }) {
  const [picked, setPicked] = useState(() => store.get('ads-login') ?? 'tom')
  const setLogin = (l: string) => {
    store.set('ads-login', l)
    setPicked(l)
  }
  const login = user ? user.login : picked
  return <Ctx.Provider value={{ login, people, setLogin, user }}>{children}</Ctx.Provider>
}

export function useSession() {
  const s = useContext(Ctx)
  const ws = useContext(WsCtx)
  const me = ws ? ws.project.members.find((m) => m.login.toLowerCase() === s.login.toLowerCase()) : s.people.find((m) => m.login.toLowerCase() === s.login.toLowerCase())
  const has = (...roles: Role[]) => !!me && me.roles.some((r) => roles.includes(r))
  return { ...s, me, has, inWorkspace: !!ws }
}

export const ROLE_LABEL: Record<Role, string> = { pm: 'PM', ba: 'BA', lead: 'Lead', dev: 'Dev', tester: 'Tester' }
