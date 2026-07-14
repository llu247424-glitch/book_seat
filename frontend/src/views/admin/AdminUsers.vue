<template>
  <div>
    <div class="user-actions">
      <button class="btn-add" @click="showUserForm = true">+ 添加用户</button>
      <button class="btn-batch" @click="showImportModal = true" :disabled="importing">
        {{ importing ? '导入中...' : '批量导入' }}
      </button>
      <input ref="importInput" type="file" accept=".csv,.txt" style="display:none" @change="handleImport" />
    </div>
    <div v-if="showUserForm" class="form-card">
      <input v-model="userForm.username" placeholder="用户名" />
      <input v-model="userForm.name" placeholder="姓名" />
      <input v-model="userForm.password" placeholder="密码" type="password" />
      <div class="form-actions">
        <button @click="createUser">保存</button>
        <button class="cancel" @click="showUserForm = false">取消</button>
      </div>
    </div>
    <div v-for="u in users" :key="u.id" class="list-row">
      <div class="row-info">
        <strong>{{ u.name }}</strong>
        <span class="meta">{{ u.username }} · {{ roleLabel(u.role) }}</span>
      </div>
      <div class="row-actions">
        <select
          v-if="auth.isSuperAdmin && u.id !== auth.user?.id"
          :value="u.role"
          @change="changeRole(u.id, $event.target.value)"
          class="role-select"
        >
          <option value="user">用户</option>
          <option value="teacher">老师</option>
          <option value="admin">管理员</option>
          <option value="superadmin">超级管理员</option>
        </select>
        <button @click="resetPassword(u.id)">重置密码</button>
        <button class="danger" @click="deleteUser(u.id)" v-if="u.role !== 'superadmin' || auth.isSuperAdmin">删除</button>
      </div>
    </div>

    <!-- Import Format Modal -->
    <BaseModal v-model="showImportModal" title="批量导入用户">
      <p>请上传 CSV 或 TXT 文件，格式要求：</p>
      <div class="format-example">
        <code>username,name,password</code><br>
        <code>zhangsan,张三,123456</code><br>
        <code>lisi,李四,abcdef</code>
      </div>
      <ul class="format-rules">
        <li>第一行必须为表头：<strong>username,name,password</strong></li>
        <li>三个字段均为必填</li>
        <li>用户名重复的行会自动跳过</li>
        <li>文件格式：CSV 或 TXT</li>
        <li>文件编码：UTF-8</li>
        <li>文件大小限制：2MB</li>
      </ul>
      <template #actions>
        <button class="cancel" @click="showImportModal = false">取消</button>
        <button @click="showImportModal = false; importInput.click()">选择文件</button>
      </template>
    </BaseModal>

    <!-- Import Preview Modal -->
    <BaseModal v-model="showImportPreview" title="预览导入数据" wide>
      <p class="preview-summary">
        共 {{ importPreview.total }} 行：
        <span class="success">{{ importPreview.rows.length }} 条有效</span>
        <span v-if="importPreview.errors.length" class="error"> · {{ importPreview.errors.length }} 条异常</span>
      </p>
      <div v-if="importPreview.errors.length" class="preview-errors">
        <p v-for="err in importPreview.errors" :key="err" class="error">{{ err }}</p>
      </div>
      <div class="preview-table-wrap">
        <table class="preview-table">
          <thead>
            <tr><th>#</th><th>用户名</th><th>姓名</th><th>密码</th></tr>
          </thead>
          <tbody>
            <tr v-for="(row, i) in importPreview.rows" :key="i">
              <td>{{ i + 1 }}</td>
              <td>{{ row.username }}</td>
              <td>{{ row.name }}</td>
              <td>{{ row.password.replace(/./g, '*') }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-if="importPreview.rows.length === 0" class="empty">没有可导入的有效数据</p>
      <template #actions>
        <button class="cancel" @click="importPreview = null">取消</button>
        <button :disabled="importPreview.rows.length === 0 || importing" @click="confirmImport">
          {{ importing ? '导入中...' : '确认导入' }}
        </button>
      </template>
    </BaseModal>

    <!-- Import Result Modal -->
    <BaseModal v-model="showImportResult" title="导入结果">
      <p>总计：{{ importResult.total }} 人</p>
      <p class="success">成功导入：{{ importResult.success }} 人</p>
      <p v-if="importResult.skipped > 0" class="skipped">
        跳过（用户名已存在）：{{ importResult.skipped }} 人
        <span v-if="importResult.skipped_users.length"> — {{ importResult.skipped_users.join('、') }}</span>
      </p>
      <p v-if="importResult.errors.length > 0" class="error">
        {{ importResult.errors.join('；') }}
      </p>
      <template #actions>
        <button @click="importResult = null">确定</button>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import BaseModal from '../../components/BaseModal.vue'
import { useAuthStore } from '../../stores/auth'
import { useConfirm } from '../../composables/useConfirm'
import api from '../../api'

const confirm = useConfirm()
const auth = useAuthStore()

const users = ref([])
const importing = ref(false)
const importInput = ref(null)
const importResult = ref(null)
const showImportResult = ref(false)
const showImportModal = ref(false)
const importPreview = ref(null)
const showImportPreview = ref(false)
const showUserForm = ref(false)
const userForm = ref({ username: '', name: '', password: '' })

function roleLabel(role) {
  if (role === 'superadmin') return '超级管理员'
  if (role === 'teacher') return '老师'
  if (role === 'admin') return '管理员'
  return '用户'
}

async function changeRole(userId, newRole) {
  try {
    await api.put(`/api/admin/users/${userId}/role?role=${newRole}`)
    await loadUsers()
  } catch (e) {
    alert(e.response?.data?.detail || '修改角色失败')
  }
}

async function loadUsers() {
  const res = await api.get('/api/admin/users')
  users.value = res.data
}

async function createUser() {
  await api.post('/api/admin/users', userForm.value)
  showUserForm.value = false
  userForm.value = { username: '', name: '', password: '' }
  await loadUsers()
}

async function deleteUser(id) {
  if (!await confirm('确定删除该用户？', { type: 'danger' })) return
  await api.delete(`/api/admin/users/${id}`)
  await loadUsers()
}

async function resetPassword(id) {
  await api.post(`/api/admin/users/${id}/reset-password`)
  alert('密码已重置为 123456')
}

async function handleImport(event) {
  const file = event.target.files[0]
  if (!file) return
  event.target.value = ''

  const text = await file.text()
  const lines = text.split(/\r?\n/).filter(l => l.trim())
  if (lines.length < 2) {
    alert('文件内容为空或缺少数据行')
    return
  }

  const header = lines[0].split(',').map(h => h.trim())
  if (header.join(',') !== 'username,name,password') {
    alert('表头必须为: username,name,password')
    return
  }

  const rows = []
  const errors = []
  for (let i = 1; i < lines.length; i++) {
    const cols = lines[i].split(',').map(c => c.trim())
    if (cols.length !== 3 || !cols[0] || !cols[1] || !cols[2]) {
      errors.push(`第 ${i + 1} 行：字段不完整`)
    } else {
      rows.push({ username: cols[0], name: cols[1], password: cols[2] })
    }
  }

  importPreview.value = { file, rows, errors, total: rows.length + errors.length }
  showImportPreview.value = true
}

async function confirmImport() {
  if (!importPreview.value) return
  importing.value = true
  const file = importPreview.value.file
  importPreview.value = null
  showImportPreview.value = false
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await api.post('/api/admin/users/import', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    importResult.value = res.data
    showImportResult.value = true
    await loadUsers()
  } catch (e) {
    alert(e.response?.data?.detail || '导入失败')
  } finally {
    importing.value = false
  }
}

onMounted(loadUsers)
</script>

<style scoped>
.user-actions {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 1rem;
}
.user-actions .btn-add {
  flex: 1;
  margin-bottom: 0;
}
.btn-add {
  width: 100%;
  padding: 0.75rem;
  background: var(--success-light);
  color: var(--success-dark);
  border: 2px dashed var(--success);
  border-radius: var(--radius);
  cursor: pointer;
  margin-bottom: 1rem;
  font-size: 0.9rem;
}
.btn-batch {
  padding: 0.75rem 1rem;
  background: #e3f2fd;
  color: #1565c0;
  border: 1px solid #90caf9;
  border-radius: var(--radius);
  cursor: pointer;
  font-size: 0.9rem;
}
.form-card {
  background: white;
  border-radius: var(--radius);
  padding: 1.25rem;
  margin-bottom: 1rem;
  box-shadow: var(--shadow-sm);
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.form-card input {
  padding: 0.75rem;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  font-size: 0.9rem;
}
.form-actions {
  display: flex;
  gap: 0.5rem;
}
.form-actions button {
  flex: 1;
  padding: 0.75rem;
  border: none;
  border-radius: var(--radius-sm);
  cursor: pointer;
  background: var(--success);
  color: white;
}
.form-actions button.cancel {
  background: var(--bg);
  color: var(--text-secondary);
}
.list-row {
  display: flex;
  align-items: center;
  background: white;
  padding: 0.875rem 1rem;
  border-radius: var(--radius);
  margin-bottom: 0.5rem;
  box-shadow: var(--shadow-sm);
}
.row-info {
  flex: 1;
  min-width: 0;
  overflow: hidden;
}
.row-info strong {
  display: block;
  font-size: 0.95rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.row-info .meta {
  font-size: 0.75rem;
  color: var(--text-muted);
}
.row-actions {
  display: flex;
  gap: 0.5rem;
  flex-shrink: 0;
}
.row-actions button {
  padding: 0.375rem 0.75rem;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  background: white;
  cursor: pointer;
  font-size: 0.75rem;
}
.row-actions button.danger {
  color: var(--error);
  border-color: var(--error);
}
.role-select {
  padding: 0.375rem 0.5rem;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  font-size: 0.75rem;
  background: white;
  cursor: pointer;
}
.skipped {
  color: #e65100;
  font-size: 0.85rem;
  margin: 0;
}
.success {
  color: var(--success-dark);
  font-weight: 600;
}
.error {
  color: var(--error);
  font-size: 0.85rem;
}
.empty {
  text-align: center;
  color: var(--text-muted);
  padding: 1rem;
}
.format-example {
  background: var(--bg);
  border-radius: var(--radius-sm);
  padding: 0.75rem 1rem;
  margin: 0.75rem 0;
  font-size: 0.85rem;
  line-height: 1.8;
}
.format-example code {
  background: #e8e8e8;
  padding: 0.15rem 0.4rem;
  border-radius: var(--radius-sm);
  font-size: 0.8rem;
}
.format-rules {
  margin: 0.5rem 0;
  padding-left: 1.25rem;
  font-size: 0.85rem;
  color: #555;
  line-height: 1.8;
}
.format-rules strong {
  color: var(--text);
}
.preview-summary {
  font-size: 0.9rem;
  margin-bottom: 0.5rem;
}
.preview-errors {
  margin-bottom: 0.5rem;
}
.preview-errors .error {
  font-size: 0.8rem;
  margin: 0.15rem 0;
}
.preview-table-wrap {
  max-height: 300px;
  overflow-y: auto;
  border: 1px solid #eee;
  border-radius: var(--radius-sm);
  margin-bottom: 0.75rem;
}
.preview-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.85rem;
}
.preview-table th {
  background: var(--bg);
  padding: 0.5rem 0.75rem;
  text-align: left;
  font-weight: 600;
  position: sticky;
  top: 0;
}
.preview-table td {
  padding: 0.4rem 0.75rem;
  border-top: 1px solid #f0f0f0;
}
.preview-table tr:hover td {
  background: #fafafa;
}
</style>
