/**
 * Notification service for global toast notifications.
 * Provides centralized notification management.
 */

import { ElNotification, ElMessage } from 'element-plus'

export type NotificationType = 'success' | 'warning' | 'info' | 'error'

interface NotificationOptions {
  title?: string
  message: string
  type?: NotificationType
  duration?: number
  showClose?: boolean
}

/**
 * Notification service for displaying toast notifications
 */
export const NotificationService = {
  /**
   * Show a success notification
   */
  success(message: string, title: string = '成功'): void {
    ElNotification({
      title,
      message,
      type: 'success',
      duration: 3000,
    })
  },

  /**
   * Show an error notification
   */
  error(message: string, title: string = '错误'): void {
    ElNotification({
      title,
      message,
      type: 'error',
      duration: 5000,
    })
  },

  /**
   * Show a warning notification
   */
  warning(message: string, title: string = '警告'): void {
    ElNotification({
      title,
      message,
      type: 'warning',
      duration: 4000,
    })
  },

  /**
   * Show an info notification
   */
  info(message: string, title: string = '提示'): void {
    ElNotification({
      title,
      message,
      type: 'info',
      duration: 3000,
    })
  },

  /**
   * Show a custom notification
   */
  show(options: NotificationOptions): void {
    ElNotification({
      title: options.title || '通知',
      message: options.message,
      type: options.type || 'info',
      duration: options.duration ?? 3000,
      showClose: options.showClose ?? true,
    })
  },

  /**
   * Show a quick message (toast style)
   */
  message(message: string, type: NotificationType = 'info'): void {
    ElMessage({
      message,
      type,
      duration: 2000,
    })
  },
}

/**
 * Error codes from backend
 */
export const ErrorCodes = {
  // Authentication errors
  AUTH_INVALID_CREDENTIALS: 'AUTH-001',
  AUTH_TOKEN_EXPIRED: 'AUTH-002',
  AUTH_TOKEN_INVALID: 'AUTH-003',
  AUTH_UNAUTHORIZED: 'AUTH-004',
  AUTH_USER_INACTIVE: 'AUTH-005',

  // Authorization errors
  AUTHZ_FORBIDDEN: 'AUTHZ-001',
  AUTHZ_INSUFFICIENT_PERMISSIONS: 'AUTHZ-002',
  AUTHZ_ROLE_NOT_ALLOWED: 'AUTHZ-003',

  // Validation errors
  VAL_INVALID_INPUT: 'VAL-001',
  VAL_MISSING_FIELD: 'VAL-002',
  VAL_INVALID_FORMAT: 'VAL-003',
  VAL_OUT_OF_RANGE: 'VAL-004',

  // Resource errors
  RES_NOT_FOUND: 'RES-001',
  RES_ALREADY_EXISTS: 'RES-002',
  RES_CONFLICT: 'RES-003',
  RES_LOCKED: 'RES-004',

  // Business logic errors
  BIZ_OPERATION_FAILED: 'BIZ-001',
  BIZ_INVALID_STATE: 'BIZ-002',
  BIZ_DEPENDENCY_ERROR: 'BIZ-003',

  // System errors
  SYS_INTERNAL_ERROR: 'SYS-001',
  SYS_DATABASE_ERROR: 'SYS-002',
  SYS_EXTERNAL_SERVICE_ERROR: 'SYS-003',
  SYS_RATE_LIMITED: 'SYS-004',
} as const

/**
 * Get user-friendly error message for error code
 */
export function getErrorMessage(code: string): string {
  const messages: Record<string, string> = {
    [ErrorCodes.AUTH_INVALID_CREDENTIALS]: '用户名或密码错误',
    [ErrorCodes.AUTH_TOKEN_EXPIRED]: '登录已过期，请重新登录',
    [ErrorCodes.AUTH_TOKEN_INVALID]: '无效的登录凭证',
    [ErrorCodes.AUTH_UNAUTHORIZED]: '请先登录',
    [ErrorCodes.AUTH_USER_INACTIVE]: '账户已被禁用',
    [ErrorCodes.AUTHZ_FORBIDDEN]: '没有权限访问',
    [ErrorCodes.AUTHZ_INSUFFICIENT_PERMISSIONS]: '权限不足',
    [ErrorCodes.AUTHZ_ROLE_NOT_ALLOWED]: '角色权限不允许',
    [ErrorCodes.VAL_INVALID_INPUT]: '输入数据无效',
    [ErrorCodes.VAL_MISSING_FIELD]: '缺少必填字段',
    [ErrorCodes.VAL_INVALID_FORMAT]: '数据格式不正确',
    [ErrorCodes.VAL_OUT_OF_RANGE]: '数值超出范围',
    [ErrorCodes.RES_NOT_FOUND]: '请求的资源不存在',
    [ErrorCodes.RES_ALREADY_EXISTS]: '资源已存在',
    [ErrorCodes.RES_CONFLICT]: '资源冲突',
    [ErrorCodes.RES_LOCKED]: '资源已锁定',
    [ErrorCodes.BIZ_OPERATION_FAILED]: '操作失败',
    [ErrorCodes.BIZ_INVALID_STATE]: '状态不正确',
    [ErrorCodes.BIZ_DEPENDENCY_ERROR]: '依赖资源错误',
    [ErrorCodes.SYS_INTERNAL_ERROR]: '系统内部错误',
    [ErrorCodes.SYS_DATABASE_ERROR]: '数据库错误',
    [ErrorCodes.SYS_EXTERNAL_SERVICE_ERROR]: '外部服务错误',
    [ErrorCodes.SYS_RATE_LIMITED]: '请求过于频繁，请稍后再试',
  }
  return messages[code] || '操作失败，请稍后再试'
}
