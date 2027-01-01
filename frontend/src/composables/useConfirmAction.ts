import { ElMessageBox } from 'element-plus'

export interface ConfirmActionOptions {
  title: string
  message: string
  confirmButtonText: string
  cancelButtonText?: string
  danger?: boolean
}

/**
 * 平台统一的高风险操作确认入口。
 * 调用方仍负责说清对象、影响与可恢复性。
 */
export function confirmAction(options: ConfirmActionOptions) {
  return ElMessageBox.confirm(options.message, options.title, {
    type: options.danger ? 'warning' : 'info',
    confirmButtonText: options.confirmButtonText,
    cancelButtonText: options.cancelButtonText || '取消',
    confirmButtonClass: options.danger ? 'el-button--danger' : undefined,
    autofocus: false,
  })
}
