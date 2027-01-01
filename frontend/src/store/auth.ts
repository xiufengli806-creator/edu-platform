import { defineStore } from 'pinia'
import type { User, UserCreate, UserLogin, UserUpdate } from '@/types'
import * as authApi from '@/api/auth'

interface AuthState {
  user: User | null
  token: string | null
  loading: boolean
}

export const useAuthStore = defineStore('auth', {
  state: (): AuthState => ({
    user: JSON.parse(localStorage.getItem('user') || 'null'),
    token: localStorage.getItem('token'),
    loading: false,
  }),

  getters: {
    isAuthenticated: (state) => !!state.token && !!state.user,
    userRole: (state) => state.user?.role || null,
    isSuperadmin: (state) => state.user?.role === 'superadmin',
    isAdmin: (state) => state.user?.role === 'admin' || state.user?.role === 'superadmin',
    isTeacher: (state) => state.user?.role === 'teacher' || state.user?.role === 'superadmin',
    isStudent: (state) => state.user?.role === 'student' || state.user?.role === 'superadmin',
    isParent: (state) => state.user?.role === 'parent' || state.user?.role === 'superadmin',
  },

  actions: {
    async login(credentials: UserLogin) {
      this.loading = true
      try {
        const token = await authApi.login(credentials)
        this.token = token.access_token
        localStorage.setItem('token', token.access_token)
        
        // Fetch user info
        await this.fetchUser()
      } finally {
        this.loading = false
      }
    },

    async register(userData: UserCreate) {
      this.loading = true
      try {
        const user = await authApi.register(userData)
        return user
      } finally {
        this.loading = false
      }
    },

    async fetchUser() {
      if (!this.token) return
      
      try {
        const user = await authApi.getMe()
        this.user = user
        localStorage.setItem('user', JSON.stringify(user))
      } catch (error: any) {
        // 只有服务端明确拒绝（401/403）才视为登录态失效；断网/超时没有 response，
        // 此时保留本地缓存的用户，避免弱网一下就被踢回登录页（审计第 5 项 断网恢复）
        if (!error?.response) throw error
        this.logout()
        throw error
      }
    },

    async updateProfile(data: UserUpdate) {
      this.loading = true
      try {
        const user = await authApi.updateProfile(data)
        this.user = user
        localStorage.setItem('user', JSON.stringify(user))
        return user
      } finally {
        this.loading = false
      }
    },

    logout() {
      this.user = null
      this.token = null
      localStorage.removeItem('token')
      localStorage.removeItem('user')
    },

    initAuth() {
      // Try to restore auth state from localStorage
      const token = localStorage.getItem('token')
      const user = localStorage.getItem('user')
      
      if (token && user) {
        this.token = token
        this.user = JSON.parse(user)
        
        // Verify token is still valid；失败由 fetchUser 判断是否真失效，这里不能
        // 一律 logout，否则离线/弱网启动会把缓存登录态清掉
        this.fetchUser().catch(() => {})
      }
    },
  },
})
