import axios, { type AxiosInstance, type AxiosResponse, type InternalAxiosRequestConfig } from 'axios'
import { ElMessage } from 'element-plus'
import { NotificationService, getErrorMessage } from './notification'

// 扩展配置类型，支持静默错误处理
declare module 'axios' {
  interface AxiosRequestConfig {
    silentErrors?: boolean | number[]  // true = 静默所有错误, number[] = 静默指定的状态码
  }
  interface InternalAxiosRequestConfig {
    silentErrors?: boolean | number[]  // true = 静默所有错误, number[] = 静默指定的状态码
  }
}

// API Response types
interface APIError {
  code: string
  message: string
  details?: Record<string, unknown>
  timestamp?: string
  request_id?: string
}

interface APIErrorResponse {
  success: false
  error: APIError
}

interface APISuccessResponse<T = unknown> {
  success: true
  data: T
  message?: string
  timestamp?: string
}

export type APIResponse<T = unknown> = APISuccessResponse<T> | APIErrorResponse

// Create axios instance
const request: AxiosInstance = axios.create({
  // 留空时走同源相对路径（由 vite 代理转发到后端），手机局域网访问开发机时免跨域
  baseURL: import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000',
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
})

// Request interceptor
request.interceptors.request.use(
  (config: InternalAxiosRequestConfig) => {
    // Add token to headers
    const token = localStorage.getItem('token')
    if (token && config.headers) {
      config.headers.Authorization = `Bearer ${token}`
    }
    return config
  },
  (error) => {
    return Promise.reject(error)
  }
)

// Response interceptor
request.interceptors.response.use(
  (response: AxiosResponse) => {
    return response
  },
  (error) => {
    const config = error.config as InternalAxiosRequestConfig
    
    // 检查是否静默处理此错误
    const shouldSilence = config?.silentErrors === true || 
      (Array.isArray(config?.silentErrors) && config.silentErrors.includes(error.response?.status))
    
    if (error.response) {
      const { status, data } = error.response
      
      // Handle standardized error format
      if (data?.error) {
        const errorCode = data.error.code
        const errorMessage = data.error.message || getErrorMessage(errorCode)
        
        switch (status) {
          case 401:
            // Token expired or invalid
            if (!shouldSilence) {
              localStorage.removeItem('token')
              localStorage.removeItem('user')
              
              // Don't redirect if already on login page
              if (!window.location.pathname.includes('/login')) {
                NotificationService.warning('登录已过期，请重新登录', '认证失效')
                window.location.href = '/login'
              }
            }
            break
          case 403:
            if (!shouldSilence) NotificationService.error(errorMessage, '权限不足')
            break
          case 404:
            if (!shouldSilence) NotificationService.warning(errorMessage, '资源不存在')
            break
          case 422:
            // Validation error - show details if available
            if (data.error.details?.errors) {
              const validationErrors = data.error.details.errors as Array<{ field: string; message: string }>
              const messages = validationErrors.map(e => `${e.field}: ${e.message}`).join('\n')
              NotificationService.warning(messages, '数据验证失败')
            } else {
              NotificationService.warning(errorMessage, '数据验证失败')
            }
            break
          case 500:
            NotificationService.error('服务器内部错误，请稍后再试', '系统错误')
            break
          case 429:
            if (!shouldSilence) NotificationService.warning('请求过于频繁，请稍后再试', '请求限制')
            break
          default:
            if (!shouldSilence) NotificationService.error(errorMessage)
        }
      } else {
        // Legacy error format fallback
        switch (status) {
          case 401:
            if (!shouldSilence) {
              localStorage.removeItem('token')
              localStorage.removeItem('user')
              if (!window.location.pathname.includes('/login')) {
                ElMessage.error('登录已过期，请重新登录')
                window.location.href = '/login'
              }
            }
            break
          case 403:
            if (!shouldSilence) ElMessage.error('没有权限访问')
            break
          case 404:
            if (!shouldSilence) ElMessage.error('请求的资源不存在')
            break
          case 500:
            if (!shouldSilence) ElMessage.error('服务器错误')
            break
          default:
            if (!shouldSilence) ElMessage.error(data?.detail || '请求失败')
        }
      }
    } else if (error.request) {
      // Request was made but no response received
      if (!shouldSilence) NotificationService.error('网络连接失败，请检查网络', '网络错误')
    } else {
      // Something happened in setting up the request
      if (!shouldSilence) NotificationService.error('请求配置错误', '请求失败')
    }
    return Promise.reject(error)
  }
)

export default request
