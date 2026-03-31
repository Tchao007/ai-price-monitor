import { http } from '@/lib/http'

export interface JdAccountItem {
  name: string
  path: string
}

export interface JdAccountDetail extends JdAccountItem {
  content: string
}

export async function listJdAccounts(): Promise<JdAccountItem[]> {
  return await http('/api/jd-accounts')
}

export async function getJdAccount(name: string): Promise<JdAccountDetail> {
  return await http(`/api/jd-accounts/${encodeURIComponent(name)}`)
}

export async function createJdAccount(payload: { name: string; content: string }): Promise<JdAccountDetail> {
  return await http('/api/jd-accounts', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function updateJdAccount(name: string, content: string): Promise<JdAccountDetail> {
  return await http(`/api/jd-accounts/${encodeURIComponent(name)}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ content }),
  })
}

export async function deleteJdAccount(name: string): Promise<{ message: string }> {
  return await http(`/api/jd-accounts/${encodeURIComponent(name)}`, { method: 'DELETE' })
}
