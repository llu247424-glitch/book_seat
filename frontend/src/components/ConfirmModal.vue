<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="visible" class="confirm-overlay" @click.self="onCancel">
        <div class="confirm-dialog">
          <p class="confirm-message" v-html="message"></p>
          <div class="confirm-actions">
            <button class="cancel" @click="onCancel">取消</button>
            <button :class="type" @click="onConfirm">确定</button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
defineProps({
  visible: {
    type: Boolean,
    required: true,
  },
  message: {
    type: String,
    default: '确认执行此操作？',
  },
  type: {
    type: String,
    default: 'primary',
    validator: (v) => ['primary', 'danger', 'warning'].includes(v),
  },
})

const emit = defineEmits(['confirm', 'cancel'])

function onConfirm() {
  emit('confirm')
}

function onCancel() {
  emit('cancel')
}
</script>

<style scoped>
.confirm-overlay {
  position: fixed;
  inset: 0;
  background: var(--bg-overlay, rgba(0, 0, 0, 0.5));
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1100;
}

.confirm-dialog {
  background: var(--bg);
  border-radius: var(--radius);
  padding: 1.5rem;
  max-width: 360px;
  width: 85%;
  box-shadow: var(--shadow-md);
}

.confirm-message {
  margin: 0 0 1.25rem;
  font-size: 0.95rem;
  line-height: 1.6;
  color: var(--text);
  white-space: pre-line;
}

.confirm-actions {
  display: flex;
  gap: 0.75rem;
  justify-content: flex-end;
}

.confirm-actions button {
  padding: 0.5rem 1.5rem;
  border: none;
  border-radius: var(--radius-sm);
  cursor: pointer;
  font-size: 0.9rem;
  font-family: inherit;
}

.confirm-actions button.cancel {
  background: var(--bg);
  color: var(--text-secondary);
}

.confirm-actions button.primary {
  background: var(--success);
  color: white;
}

.confirm-actions button.danger {
  background: var(--error);
  color: white;
}

.confirm-actions button.warning {
  background: var(--warning);
  color: white;
}

/* Transition */
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.15s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}
</style>
