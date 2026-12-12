/** localStorage có thể bị chặn (trang nhúng, chế độ riêng tư): bọc try/catch, rơi về bộ nhớ tạm. */
const mem = new Map<string, string>()
export const store = {
  get(k: string): string | null {
    try { return localStorage.getItem(k) } catch { return mem.get(k) ?? null }
  },
  set(k: string, v: string) {
    try { localStorage.setItem(k, v) } catch { mem.set(k, v) }
  },
  del(k: string) {
    try { localStorage.removeItem(k) } catch { mem.delete(k) }
  },
}
