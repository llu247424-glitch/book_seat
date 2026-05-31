import { ref, createVNode, render } from 'vue'
import ConfirmModal from '../components/ConfirmModal.vue'

/**
 * 编程式确认弹窗，替代原生 confirm()
 *
 * 用法：
 *   const confirm = useConfirm()
 *   const ok = await confirm('确定删除？')
 *   if (ok) { ... }
 *
 *   // 带类型
 *   const ok = await confirm('确定删除？', { type: 'danger' })
 */
export function useConfirm() {
  return function confirm(message, options = {}) {
    return new Promise((resolve) => {
      const { type = 'primary' } = options

      const container = document.createElement('div')
      document.body.appendChild(container)

      function cleanup() {
        render(null, container)
        container.remove()
      }

      const vnode = createVNode(ConfirmModal, {
        visible: true,
        message,
        type,
        onConfirm: () => {
          cleanup()
          resolve(true)
        },
        onCancel: () => {
          cleanup()
          resolve(false)
        },
      })

      render(vnode, container)
    })
  }
}
