/**
 * 页面级"后退"覆盖注册表
 *
 * 背景：全局 Android 返回键（useBackButton）默认用 getParentRoute 按 URL 路径
 * 截断算上一层，但像语法知识树这种「层级由数据(parent_code)决定、URL 里不含父级」
 * 的钻取页面，纯路径截断会把中间层级全部跳过（叶子/大类都直接跳首页）。
 *
 * 解决：组件挂载时注册自己的逐级后退函数（返回 true 表示已消费本次后退），
 * 全局返回键优先调用它；组件卸载时注销，其它页面回落到默认 getParentRoute。
 */

type BackHandler = () => boolean

let activeHandler: BackHandler | null = null

/** 注册当前页面的自定义后退逻辑（重复注册以最后一次为准） */
export function registerPageBack(handler: BackHandler): void {
  activeHandler = handler
}

/** 注销后退逻辑；传入 handler 时仅当它仍是当前生效者才清除，避免误清其它页面的注册 */
export function unregisterPageBack(handler?: BackHandler): void {
  if (!handler || activeHandler === handler) activeHandler = null
}

/** 全局返回键调用：若页面注册了自定义后退则执行并返回 true（已消费），否则返回 false 走默认逻辑 */
export function consumePageBack(): boolean {
  if (!activeHandler) return false
  try {
    return activeHandler() === true
  } catch {
    return false
  }
}
