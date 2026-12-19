import { createContext, useContext, useState, type ReactNode } from 'react'
import type { Member, Role } from '../api'
import type { AuthUser } from '../api/auth'
import { store } from './store'
import { ProjectCtx } from './project'

/**
 * Người dùng hiện tại. Bản thật: người đăng nhập GitHub. Bản demo: chọn người ở thanh trên để thử từng role.
 * Role lấy theo thành viên của dự án đang chạy.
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
  // Người đã chọn không còn trong dự án (đổi dự án, đổi server) thì lấy người đầu tiên
  const login = user ? user.login : people.some((p) => p.login === picked) ? picked : people[0]?.login ?? picked
  return <Ctx.Provider value={{ login, people, setLogin, user }}>{children}</Ctx.Provider>
}

export function useSession() {
  const s = useContext(Ctx)
  const p = useContext(ProjectCtx)
  const me = p ? p.project.members.find((m) => m.login.toLowerCase() === s.login.toLowerCase()) : s.people.find((m) => m.login.toLowerCase() === s.login.toLowerCase())
  const has = (...roles: Role[]) => !!me && me.roles.some((r) => roles.includes(r))
  return { ...s, me, has, inProject: !!p }
}

export const ROLE_LABEL: Record<Role, string> = { pm: 'PM', ba: 'BA', lead: 'Lead', dev: 'Dev', tester: 'Tester' }
