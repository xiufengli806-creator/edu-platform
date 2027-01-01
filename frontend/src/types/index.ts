// User types
export type UserRole = 'student' | 'teacher' | 'parent' | 'admin' | 'superadmin'

export interface User {
  id: string
  username: string
  email?: string
  phone?: string
  real_name?: string
  role: UserRole
  is_active: boolean
  created_at: string
  updated_at: string
}

export interface UserCreate {
  username: string
  password: string
  email?: string
  phone?: string
  real_name?: string
  role?: UserRole
}

export interface UserUpdate {
  email?: string
  phone?: string
  real_name?: string
  password?: string
}

export interface UserLogin {
  username: string
  password: string
}

export interface Token {
  access_token: string
  token_type: string
}

// API Response types
export interface ApiResponse<T> {
  data: T
  message?: string
  success: boolean
}

export interface PaginatedResponse<T> {
  items: T[]
  total: number
  page: number
  page_size: number
}
