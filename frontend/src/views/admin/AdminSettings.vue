<template>
  <div>
    <div class="settings-section">
      <h3>实验室 Logo</h3>
      <p class="hint">上传后将显示在登录页、导航栏和浏览器标签页。支持 PNG/JPG/SVG/WebP，最大 2MB。</p>

      <div class="logo-preview">
        <img v-if="logoUrl" :src="logoUrl" alt="Logo" class="logo-img" @error="logoUrl = ''" />
        <div v-else class="logo-placeholder">暂无 Logo</div>
      </div>

      <div class="logo-actions">
        <label class="btn-upload">
          {{ uploading ? '上传中...' : '选择图片' }}
          <input
            ref="fileInput"
            type="file"
            accept="image/png,image/jpeg,image/svg+xml,image/webp"
            style="display:none"
            @change="handleUpload"
            :disabled="uploading"
          />
        </label>
        <button v-if="logoUrl" class="btn-delete" @click="handleDelete" :disabled="uploading">删除 Logo</button>
      </div>
      <p v-if="message" :class="messageType" class="msg">{{ message }}</p>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import api from '../../api'

const logoUrl = ref('')
const uploading = ref(false)
const fileInput = ref(null)
const message = ref('')
const messageType = ref('success')

function loadLogo() {
  // 加时间戳避免缓存
  logoUrl.value = `/api/logo?t=${Date.now()}`
}

async function handleUpload(event) {
  const file = event.target.files[0]
  if (!file) return
  event.target.value = ''

  uploading.value = true
  message.value = ''
  try {
    const formData = new FormData()
    formData.append('file', file)
    await api.post('/api/admin/logo', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    message.value = 'Logo 上传成功！'
    messageType.value = 'success'
    loadLogo()
  } catch (e) {
    message.value = e.response?.data?.detail || '上传失败'
    messageType.value = 'error'
  } finally {
    uploading.value = false
  }
}

async function handleDelete() {
  if (!confirm('确定删除 Logo？')) return
  uploading.value = true
  message.value = ''
  try {
    await api.delete('/api/admin/logo')
    message.value = 'Logo 已删除'
    messageType.value = 'success'
    logoUrl.value = ''
  } catch (e) {
    message.value = e.response?.data?.detail || '删除失败'
    messageType.value = 'error'
  } finally {
    uploading.value = false
  }
}

onMounted(() => {
  // 检查是否有 Logo
  fetch('/api/logo')
    .then(res => {
      if (res.ok) loadLogo()
      else logoUrl.value = ''
    })
    .catch(() => { logoUrl.value = '' })
})
</script>

<style scoped>
.settings-section {
  background: white;
  border-radius: var(--radius);
  padding: 1.5rem;
  box-shadow: var(--shadow-sm);
}
.settings-section h3 {
  margin: 0 0 0.25rem;
  font-size: 1rem;
}
.hint {
  font-size: 0.8rem;
  color: var(--text-muted);
  margin: 0 0 1rem;
}
.logo-preview {
  width: 100%;
  max-width: 320px;
  min-height: 120px;
  border: 2px dashed var(--border);
  border-radius: var(--radius-sm);
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 1rem;
  overflow: hidden;
  background: var(--bg);
}
.logo-img {
  max-width: 100%;
  max-height: 160px;
  object-fit: contain;
}
.logo-placeholder {
  color: #ccc;
  font-size: 0.9rem;
}
.logo-actions {
  display: flex;
  gap: 0.75rem;
  margin-bottom: 0.75rem;
}
.btn-upload {
  padding: 0.6rem 1.25rem;
  background: var(--success);
  color: white;
  border-radius: var(--radius-sm);
  cursor: pointer;
  font-size: 0.9rem;
  display: inline-block;
}
.btn-upload:hover {
  background: var(--success-dark);
}
.btn-delete {
  padding: 0.6rem 1.25rem;
  background: #ffebee;
  color: #c62828;
  border: 1px solid #ef9a9a;
  border-radius: var(--radius-sm);
  cursor: pointer;
  font-size: 0.9rem;
}
.btn-delete:hover {
  background: #ffcdd2;
}
.msg {
  font-size: 0.85rem;
  margin: 0;
}
.msg.success {
  color: #2e7d32;
}
.msg.error {
  color: var(--error);
}
</style>
