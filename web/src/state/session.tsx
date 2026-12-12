import { createContext, useContext, useState, type ReactNode } from 'react'
import type { Member, Role } from '../api'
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
}

const Ctx = createContext<Session>({ login: '', people: [], setLogin: () => {} })

export function SessionProvider({ people, children }: { people: Member[]; children: ReactNode }) {
  const [login, setLoginState] = useState(() => store.get('ads-login') ?? 'an')
  const setLogin = (l: string) => {
    store.set('ads-login', l)
    setLoginState(l)
  }
  return <Ctx.Provider value={{ login, people, setLogin }}>{children}</Ctx.Provider>
}

export function useSession() {
  const s = useContext(Ctx)
  const ws = useContext(WsCtx)
  const me = ws ? ws.project.members.find((m) => m.login === s.login) : s.people.find((m) => m.login === s.login)
  const has = (...roles: Role[]) => !!me && me.roles.some((r) => roles.includes(r))
  return { ...s, me, has, inWorkspace: !!ws }
}

export const ROLE_LABEL: Record<Role, string> = { pm: 'PM', ba: 'BA', lead: 'Lead', dev: 'Dev', tester: 'Tester' }
