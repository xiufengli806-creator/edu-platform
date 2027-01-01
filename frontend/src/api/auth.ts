import request from '@/utils/request'
import type { User, UserCreate, UserUpdate, UserLogin, Token } from '@/types'

// Register
export async function register(data: UserCreate): Promise<User> {
  const response = await request.post<User>('/api/v1/auth/register', data)
  return response.data
}

// Login
export async function login(data: UserLogin): Promise<Token> {
  const params = new URLSearchParams()
  params.append('username', data.username)
  params.append('password', data.password)
  
  const response = await request.post<Token>('/api/v1/auth/login', params, {
    headers: {
      'Content-Type': 'application/x-www-form-urlencoded',
    },
  })
  return response.data
}

// Get current user
export async function getMe(): Promise<User> {
  const response = await request.get<User>('/api/v1/auth/me')
  return response.data
}

// Update current user profile
export async function updateProfile(data: UserUpdate): Promise<User> {
  const response = await request.patch<User>('/api/v1/users/me', data)
  return response.data
}
