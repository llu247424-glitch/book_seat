<template>
  <div>
    <div class="seat-actions">
      <button class="btn-add" @click="showSeatForm = true; editingSeatId = null; seatForm = { name: '', seat_type: 'shared', assigned_user_id: null }">+ 添加座位</button>
      <button class="btn-batch" @click="refreshAllTokens">刷新全部Token</button>
      <button class="btn-batch" @click="exportAllQR">导出全部二维码</button>
    </div>
    <div v-if="showSeatForm" class="form-card">
      <input v-model="seatForm.name" placeholder="座位名称" />
      <select v-model="seatForm.seat_type" @change="onSeatTypeChange">
        <option value="shared">共享</option>
        <option value="fixed">固定</option>
      </select>
      <div v-if="seatForm.seat_type === 'fixed'" class="user-search">
        <input
          v-model="userSearch"
          placeholder="输入用户名或姓名搜索"
          @input="showUserSuggestions = true"
          @focus="showUserSuggestions = true"
        />
        <div v-if="showUserSuggestions && filteredUsers.length > 0" class="suggestions">
          <div
            v-for="u in filteredUsers"
            :key="u.id"
            class="suggestion-item"
            @mousedown.prevent="selectUser(u)"
          >
            {{ u.name }} ({{ u.username }})
          </div>
        </div>
      </div>
      <p v-if="seatForm.seat_type === 'fixed' && seatForm.assigned_user_id" class="selected-user">
        已选：{{ userSearch }}
        <button class="clear-btn" @click="clearSelectedUser">×</button>
      </p>
      <div class="form-actions">
        <button @click="editingSeatId ? updateSeat() : createSeat()">{{ editingSeatId ? '更新' : '保存' }}</button>
        <button class="cancel" @click="showSeatForm = false; editingSeatId = null">取消</button>
      </div>
    </div>
    <div v-for="s in seats" :key="s.id" class="list-row">
      <div class="row-info">
        <strong>{{ s.name }}</strong>
        <span class="meta">{{ s.seat_type === 'fixed' ? '固定' : '共享' }}{{ s.assigned_user_name ? ' · ' + s.assigned_user_name : '' }}</span>
      </div>
      <div class="row-actions">
        <button @click="editSeat(s)">编辑</button>
        <button @click="refreshToken(s.id)">刷新Token</button>
        <button @click="viewQR(s.id)">二维码</button>
        <button v-if="s.is_occupied" class="warning" @click="cancelCheckin(s)">取消签到</button>
        <button class="danger" @click="deleteSeat(s.id)">删除</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useConfirm } from '../../composables/useConfirm'
import api from '../../api'

const confirm = useConfirm()

const seats = ref([])
const users = ref([])
const showSeatForm = ref(false)
const editingSeatId = ref(null)
const seatForm = ref({ name: '', seat_type: 'shared', assigned_user_id: null })
const userSearch = ref('')
const showUserSuggestions = ref(false)

const filteredUsers = computed(() => {
  const q = userSearch.value.toLowerCase().trim()
  if (!q) return users.value
  return users.value.filter(u =>
    u.username.toLowerCase().includes(q) || u.name.toLowerCase().includes(q)
  )
})

function selectUser(user) {
  seatForm.value.assigned_user_id = user.id
  userSearch.value = `${user.name} (${user.username})`
  showUserSuggestions.value = false
}

function clearSelectedUser() {
  seatForm.value.assigned_user_id = null
  userSearch.value = ''
}

function onSeatTypeChange() {
  if (seatForm.value.seat_type === 'shared') {
    seatForm.value.assigned_user_id = null
    userSearch.value = ''
  }
}

async function loadSeats() {
  const res = await api.get('/api/admin/seats')
  seats.value = res.data
}

async function loadUsers() {
  const res = await api.get('/api/admin/users')
  users.value = res.data
}

async function createSeat() {
  await api.post('/api/admin/seats', seatForm.value)
  showSeatForm.value = false
  seatForm.value = { name: '', seat_type: 'shared', assigned_user_id: null }
  await loadSeats()
}

function editSeat(seat) {
  editingSeatId.value = seat.id
  seatForm.value = {
    name: seat.name,
    seat_type: seat.seat_type,
    assigned_user_id: seat.assigned_user_id,
  }
  if (seat.seat_type === 'fixed' && seat.assigned_user_name) {
    userSearch.value = seat.assigned_user_name
  } else {
    userSearch.value = ''
  }
  showSeatForm.value = true
}

async function updateSeat() {
  await api.put(`/api/admin/seats/${editingSeatId.value}`, seatForm.value)
  showSeatForm.value = false
  editingSeatId.value = null
  seatForm.value = { name: '', seat_type: 'shared', assigned_user_id: null }
  await loadSeats()
}

async function deleteSeat(id) {
  if (!await confirm('确定删除该座位？', { type: 'danger' })) return
  await api.delete(`/api/admin/seats/${id}`)
  await loadSeats()
}

async function refreshToken(id) {
  await api.post(`/api/admin/seats/${id}/refresh-token`)
  await loadSeats()
}

async function refreshAllTokens() {
  if (!await confirm('确定刷新全部座位的Token？刷新后旧二维码将失效。', { type: 'warning' })) return
  try {
    await api.post('/api/admin/seats/refresh-all-tokens')
    alert('全部Token已刷新')
    await loadSeats()
  } catch (e) {
    alert('刷新失败: ' + (e.response?.data?.detail || e.message))
  }
}

async function exportAllQR() {
  try {
    const res = await api.get('/api/admin/seats/qrcode-batch', { responseType: 'blob' })
    const contentType = res.headers['content-type']
    const url = URL.createObjectURL(res.data)
    const a = document.createElement('a')
    a.href = url
    if (contentType && contentType.includes('zip')) {
      a.download = '座位二维码.zip'
    } else {
      a.download = '座位二维码.png'
    }
    a.click()
    URL.revokeObjectURL(url)
  } catch (e) {
    alert('导出失败: ' + (e.response?.data?.detail || e.message))
  }
}

async function cancelCheckin(seat) {
  if (!await confirm(`确定取消 ${seat.occupant_name} 的签到？该段签到时间将不被记录。`, { type: 'danger' })) return
  try {
    await api.post(`/api/admin/cancel-checkin/${seat.occupant_user_id}`)
    await loadSeats()
  } catch (e) {
    alert(e.response?.data?.detail || '取消签到失败')
  }
}

async function viewQR(id) {
  const res = await api.get(`/api/admin/seats/${id}/qrcode`, { responseType: 'blob' })
  const url = URL.createObjectURL(res.data)
  window.open(url, '_blank')
}

onMounted(() => {
  loadSeats()
  loadUsers()
})
</script>

<style scoped>
.seat-actions {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 1rem;
}
.seat-actions .btn-add {
  flex: 1;
  margin-bottom: 0;
}
.btn-add {
  width: 100%;
  padding: 0.75rem;
  background: #e8f5e9;
  color: #2e7d32;
  border: 2px dashed #4caf50;
  border-radius: 10px;
  cursor: pointer;
  margin-bottom: 1rem;
  font-size: 0.9rem;
}
.btn-batch {
  padding: 0.75rem 1rem;
  background: #e3f2fd;
  color: #1565c0;
  border: 1px solid #90caf9;
  border-radius: 10px;
  cursor: pointer;
  font-size: 0.9rem;
}
.form-card {
  background: white;
  border-radius: 12px;
  padding: 1.25rem;
  margin-bottom: 1rem;
  box-shadow: 0 1px 3px rgba(0,0,0,0.08);
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.form-card input, .form-card select {
  padding: 0.75rem;
  border: 1px solid #ddd;
  border-radius: 8px;
  font-size: 0.9rem;
}
.user-search {
  position: relative;
}
.user-search input {
  width: 100%;
  box-sizing: border-box;
}
.suggestions {
  position: absolute;
  top: 100%;
  left: 0;
  right: 0;
  background: white;
  border: 1px solid #ddd;
  border-top: none;
  border-radius: 0 0 8px 8px;
  max-height: 150px;
  overflow-y: auto;
  z-index: 10;
  box-shadow: 0 4px 6px rgba(0,0,0,0.1);
}
.suggestion-item {
  padding: 0.5rem 0.75rem;
  cursor: pointer;
  font-size: 0.85rem;
}
.suggestion-item:hover {
  background: #f5f5f5;
}
.selected-user {
  font-size: 0.8rem;
  color: #4caf50;
  margin: 0;
  display: flex;
  align-items: center;
  gap: 0.5rem;
}
.clear-btn {
  background: none;
  border: none;
  color: #999;
  cursor: pointer;
  font-size: 1rem;
  padding: 0;
  line-height: 1;
}
.clear-btn:hover {
  color: #e53935;
}
.form-actions {
  display: flex;
  gap: 0.5rem;
}
.form-actions button {
  flex: 1;
  padding: 0.75rem;
  border: none;
  border-radius: 8px;
  cursor: pointer;
  background: #4caf50;
  color: white;
}
.form-actions button.cancel {
  background: #f5f5f5;
  color: #666;
}
.list-row {
  display: flex;
  align-items: center;
  background: white;
  padding: 0.875rem 1rem;
  border-radius: 10px;
  margin-bottom: 0.5rem;
  box-shadow: 0 1px 3px rgba(0,0,0,0.06);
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
  color: #999;
}
.row-actions {
  display: flex;
  gap: 0.5rem;
  flex-shrink: 0;
}
.row-actions button {
  padding: 0.375rem 0.75rem;
  border: 1px solid #ddd;
  border-radius: 6px;
  background: white;
  cursor: pointer;
  font-size: 0.75rem;
}
.row-actions button.danger {
  color: #e53935;
  border-color: #e53935;
}
.row-actions button.warning {
  color: #e65100;
  border-color: #e65100;
}
</style>
