/**
 * Users API
 */
import request from '@/utils/request'
import type { UserRole } from '@/types'

export interface User {
  id: string
  username: string
  email: string | null
  phone: string | null
  real_name: string | null
  role: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface UserListResponse {
  items: User[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface UserCreate {
  username: string
  password: string
  email?: string
  phone?: string
  real_name?: string
  role: UserRole
  is_active?: boolean
}

export interface UserUpdate {
  email?: string
  phone?: string
  real_name?: string
  password?: string
  role?: UserRole
  is_active?: boolean
}

export interface UserListParams {
  page?: number
  page_size?: number
  role?: string
  is_active?: boolean
  username?: string
}

export const usersApi = {
  /**
   * Get user list (admin)
   */
  async getList(params: UserListParams = {}): Promise<UserListResponse> {
    const response = await request.get('/api/v1/users', { params })
    return response.data
  },

  /**
   * Create user (admin)
   */
  async create(data: UserCreate): Promise<User> {
    const response = await request.post('/api/v1/users', data)
    return response.data
  },

  /**
   * Get user by ID (admin)
   */
  async getById(id: string): Promise<User> {
    const response = await request.get(`/api/v1/users/${id}`)
    return response.data
  },

  /**
   * Update user (admin)
   */
  async update(id: string, data: UserUpdate): Promise<User> {
    const response = await request.patch(`/api/v1/users/${id}`, data)
    return response.data
  },

  /**
   * Delete user (admin)
   */
  async delete(id: string): Promise<void> {
    await request.delete(`/api/v1/users/${id}`)
  },
}
