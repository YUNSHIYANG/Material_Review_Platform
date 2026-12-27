import { defineStore } from 'pinia'
import http from '@/api'

export interface Me {
  id: number
  username: string
  role: string
  real_name: string
  email?: string
  need_password_change?: boolean
}

// 升级后清理旧版保存在浏览器中的令牌。新会话由 HttpOnly Cookie 管理。
localStorage.removeItem('token')
const channel = typeof BroadcastChannel === 'undefined' ? null : new BroadcastChannel('review-auth')
if (channel) channel.onmessage = () => window.location.reload()

export const useAuthStore = defineStore('auth', {
  state: () => ({
    initialized: false,
    user: null as Me | null,
  }),
  getters: {
    role: (s) => s.user?.role || '',
  },
  actions: {
    async login(username: string, password: string) {
      const { data } = await http.post('/auth/login', { username, password })
      this.user = data
      this.initialized = true
      channel?.postMessage('login')
      return data
    },
    async fetchMe() {
      try {
        const { data } = await http.get('/auth/me')
        this.user = data
      } catch {
        this.user = null
      }
      this.initialized = true
    },
    clearSession(notify = false) {
      this.user = null
      this.initialized = true
      if (notify) channel?.postMessage('logout')
    },
    async logout() {
      await http.post('/auth/logout')
      this.clearSession(true)
    },
  },
})
