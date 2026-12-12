import type { ParsedRepoUrl } from './types'

/**
 * Chỉ nhận URL SSH: git@host:owner/name(.git) hoặc ssh://git@host[:port]/owner/name(.git).
 * Trả về undefined nếu không hợp lệ.
 */
export function parseRepoUrl(raw: string): ParsedRepoUrl | undefined {
  const u = raw.trim()
  let host: string | undefined
  let path: string | undefined
  const scp = /^[\w.-]+@([\w.-]+):([\w.\-/]+?)(\.git)?\/?$/.exec(u)
  const ssh = /^ssh:\/\/[\w.-]+@([\w.-]+)(?::\d+)?\/([\w.\-/]+?)(\.git)?\/?$/.exec(u)
  if (scp) [host, path] = [scp[1], scp[2]]
  else if (ssh) [host, path] = [ssh[1], ssh[2]]
  if (!host || !path || !path.includes('/')) return undefined
  const webBase = ['github.com', 'gitlab.com', 'bitbucket.org'].includes(host) ? `https://${host}/${path}` : undefined
  return { host, path, webBase }
}

/** Kiểm tra sơ bộ private key dán vào (định dạng OpenSSH/PEM). */
export function looksLikePrivateKey(k: string) {
  const t = k.trim()
  return /^-----BEGIN (OPENSSH|RSA|EC|DSA) PRIVATE KEY-----[\s\S]+-----END (OPENSSH|RSA|EC|DSA) PRIVATE KEY-----$/.test(t)
}
