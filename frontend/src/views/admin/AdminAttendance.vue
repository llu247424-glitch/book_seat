<template>
  <div>
    <div class="date-filter">
      <input type="date" v-model="startDate" />
      <span>至</span>
      <input type="date" v-model="endDate" />
      <button @click="loadAttendance">筛选</button>
      <button class="btn-export" @click="handleExportSummary">导出</button>
      <button class="btn-clear" @click="clearAttendance">清空出勤记录</button>
    </div>

    <div class="sub-tabs">
      <button :class="{ active: subTab === 'summary' }" @click="subTab = 'summary'">出勤汇总</button>
      <button :class="{ active: subTab === 'bySeat' }" @click="subTab = 'bySeat'">按座位查询</button>
      <button :class="{ active: subTab === 'byUser' }" @click="subTab = 'byUser'">按人员查询</button>
    </div>

    <!-- Summary sub-tab -->
    <div v-if="subTab === 'summary'">
      <div v-for="a in attendance" :key="a.user_id" class="list-row">
        <div class="row-info">
          <strong>{{ a.name }}</strong>
          <span class="meta">有效：{{ a.total_valid }} · 总时长：{{ a.total_minutes }}min</span>
        </div>
      </div>
    </div>

    <!-- By Seat sub-tab -->
    <div v-if="subTab === 'bySeat'">
      <div class="query-row">
        <div class="search-input-wrap">
          <input
            v-model="seatSearchText"
            placeholder="输入座位名称搜索"
            @input="onSeatSearchInput"
            @focus="showSeatSuggestions = true"
            @blur="hideSeatSuggestions"
          />
          <div v-if="showSeatSuggestions && filteredSeats.length > 0" class="suggestions">
            <div
              v-for="s in filteredSeats"
              :key="s.id"
              class="suggestion-item"
              @mousedown.prevent="selectSeatForQuery(s)"
            >
              {{ s.name }}
            </div>
          </div>
        </div>
        <button v-if="selectedSeatId" class="clear-btn" @click="clearSeatQuery">清除</button>
      </div>
      <div v-if="seatHistory.length > 0" class="history-table-wrap">
        <table class="history-table">
          <thead>
            <tr><th>用户</th><th>签到时间</th><th>签退时间</th><th>时长</th></tr>
          </thead>
          <tbody>
            <tr v-for="(item, i) in seatHistory" :key="i">
              <td>{{ item.user_name }}</td>
              <td>{{ formatDateTime(item.check_in_time) }}</td>
              <td>{{ item.check_out_time ? formatDateTime(item.check_out_time) : '—' }}</td>
              <td>{{ item.duration_minutes != null ? item.duration_minutes + 'min' : '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else-if="selectedSeatId" class="empty-hint">暂无记录</p>
    </div>

    <!-- By User sub-tab -->
    <div v-if="subTab === 'byUser'">
      <div class="query-row">
        <div class="search-input-wrap">
          <input
            v-model="userQuerySearchText"
            placeholder="输入用户名或姓名搜索"
            @input="onUserQuerySearchInput"
            @focus="showUserQuerySuggestions = true"
            @blur="hideUserQuerySuggestions"
          />
          <div v-if="showUserQuerySuggestions && filteredUsers.length > 0" class="suggestions">
            <div
              v-for="u in filteredUsers"
              :key="u.id"
              class="suggestion-item"
              @mousedown.prevent="selectUserForQuery(u)"
            >
              {{ u.name }} ({{ u.username }})
            </div>
          </div>
        </div>
        <button v-if="selectedUserId" class="clear-btn" @click="clearUserQuery">清除</button>
      </div>
      <div v-if="userHistory">
        <div class="user-summary">
          <span>有效出勤：{{ userHistory.summary.total_valid_days }} 天</span>
          <span>总时长：{{ userHistory.summary.total_minutes }}min</span>
        </div>
        <div class="history-table-wrap">
          <table class="history-table">
            <thead>
              <tr><th>座位</th><th>签到时间</th><th>签退时间</th><th>时长</th></tr>
            </thead>
            <tbody>
              <tr v-for="(item, i) in userHistory.sessions" :key="i">
                <td>{{ item.seat_name }}</td>
                <td>{{ formatDateTime(item.check_in_time) }}</td>
                <td>{{ item.check_out_time ? formatDateTime(item.check_out_time) : '—' }}</td>
                <td>{{ item.duration_minutes != null ? item.duration_minutes + 'min' : '—' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { formatDateTime } from '../../utils/format'
import { useConfirm } from '../../composables/useConfirm'
import { exportCSV } from '../../utils/export'
import api from '../../api'

const confirm = useConfirm()

const attendance = ref([])
const seats = ref([])
const users = ref([])
const subTab = ref('summary')
const startDate = ref('')
const endDate = ref('')
const selectedSeatId = ref(null)
const selectedUserId = ref(null)
const seatHistory = ref([])
const userHistory = ref(null)
const seatSearchText = ref('')
const showSeatSuggestions = ref(false)
const userQuerySearchText = ref('')
const showUserQuerySuggestions = ref(false)

async function loadAttendance() {
  let url = '/api/admin/attendance'
  const params = []
  if (startDate.value) params.push(`start_date=${startDate.value}`)
  if (endDate.value) params.push(`end_date=${endDate.value}`)
  if (params.length) url += '?' + params.join('&')
  const res = await api.get(url)
  attendance.value = res.data
}

async function clearAttendance() {
  if (!await confirm('确定清空所有出勤记录和签到历史吗？此操作不可恢复！', { type: 'danger' })) return
  try {
    const res = await api.delete('/api/admin/attendance/clear')
    alert(res.data.message)
    await loadAttendance()
  } catch (e) {
    alert(e.response?.data?.detail || '清空失败')
  }
}

async function loadSeatHistory() {
  if (!selectedSeatId.value) return
  try {
    const res = await api.get(`/api/admin/attendance/seat-history?seat_id=${selectedSeatId.value}`)
    seatHistory.value = res.data.sessions
  } catch (e) {
    alert(e.response?.data?.detail || '查询失败')
  }
}

async function loadUserHistory() {
  if (!selectedUserId.value) return
  try {
    const res = await api.get(`/api/admin/attendance/user-history?user_id=${selectedUserId.value}`)
    userHistory.value = res.data
  } catch (e) {
    alert(e.response?.data?.detail || '查询失败')
  }
}

const filteredSeats = computed(() => {
  const q = seatSearchText.value.toLowerCase().trim()
  if (!q) return seats.value
  return seats.value.filter(s => s.name.toLowerCase().includes(q))
})

function onSeatSearchInput() {
  showSeatSuggestions.value = true
  selectedSeatId.value = null
  seatHistory.value = []
}

function selectSeatForQuery(seat) {
  selectedSeatId.value = seat.id
  seatSearchText.value = seat.name
  showSeatSuggestions.value = false
  loadSeatHistory()
}

function clearSeatQuery() {
  selectedSeatId.value = null
  seatSearchText.value = ''
  seatHistory.value = []
}

function hideSeatSuggestions() {
  setTimeout(() => { showSeatSuggestions.value = false }, 150)
}

const filteredUsers = computed(() => {
  const q = userQuerySearchText.value.toLowerCase().trim()
  if (!q) return users.value
  return users.value.filter(u =>
    u.username.toLowerCase().includes(q) || u.name.toLowerCase().includes(q)
  )
})

function onUserQuerySearchInput() {
  showUserQuerySuggestions.value = true
  selectedUserId.value = null
  userHistory.value = null
}

function selectUserForQuery(user) {
  selectedUserId.value = user.id
  userQuerySearchText.value = `${user.name} (${user.username})`
  showUserQuerySuggestions.value = false
  loadUserHistory()
}

function clearUserQuery() {
  selectedUserId.value = null
  userQuerySearchText.value = ''
  userHistory.value = null
}

function hideUserQuerySuggestions() {
  setTimeout(() => { showUserQuerySuggestions.value = false }, 150)
}

function handleExportSummary() {
  if (attendance.value.length === 0) {
    alert('没有可导出的数据')
    return
  }
  const dateRange = [startDate.value, endDate.value].filter(Boolean).join('_') || '全部'
  const rows = attendance.value.map(a => [
    a.name,
    String(a.total_valid),
    `${a.total_minutes}分钟`,
  ])
  exportCSV(`出勤汇总_${dateRange}`, ['姓名', '有效天数', '总时长'], rows)
}

onMounted(async () => {
  const [usersRes, seatsRes] = await Promise.all([
    api.get('/api/admin/users'),
    api.get('/api/admin/seats'),
  ])
  users.value = usersRes.data
  seats.value = seatsRes.data
  await loadAttendance()
})
</script>

<style scoped>
.date-filter {
  display: flex;
  gap: 0.5rem;
  align-items: center;
  margin-bottom: 1rem;
  flex-wrap: wrap;
}
.date-filter input {
  padding: 0.5rem;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
}
.date-filter button {
  padding: 0.5rem 1rem;
  background: var(--success);
  color: white;
  border: none;
  border-radius: var(--radius-sm);
  cursor: pointer;
}
.btn-export {
  background: var(--primary-light) !important;
  color: var(--primary-dark) !important;
  border: 1px solid var(--primary) !important;
}
.btn-export:hover {
  background: var(--primary) !important;
}
.btn-clear {
  padding: 0.5rem 1rem;
  background: var(--error-light);
  color: var(--error-dark);
  border: 1px solid var(--error);
  border-radius: var(--radius-sm);
  cursor: pointer;
  font-size: 0.85rem;
}
.btn-clear:hover {
  background: var(--error-light);
}
.sub-tabs {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 1rem;
}
.sub-tabs button {
  flex: 1;
  padding: 0.5rem;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: white;
  cursor: pointer;
  font-size: 0.85rem;
}
.sub-tabs button.active {
  background: var(--success-light);
  color: var(--success-dark);
  border-color: var(--success);
}
.query-row {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 1rem;
}
.search-input-wrap {
  position: relative;
  flex: 1;
}
.search-input-wrap input {
  width: 100%;
  padding: 0.5rem;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  font-size: 0.9rem;
  box-sizing: border-box;
}
.suggestions {
  position: absolute;
  top: 100%;
  left: 0;
  right: 0;
  background: white;
  border: 1px solid var(--border);
  border-top: none;
  border-radius: 0 0 var(--radius) var(--radius);
  max-height: 150px;
  overflow-y: auto;
  z-index: 10;
  box-shadow: var(--shadow-md);
}
.suggestion-item {
  padding: 0.5rem 0.75rem;
  cursor: pointer;
  font-size: 0.85rem;
}
.suggestion-item:hover {
  background: var(--bg);
}
.clear-btn {
  background: none;
  border: none;
  color: var(--text-muted);
  cursor: pointer;
  font-size: 1rem;
  padding: 0;
  line-height: 1;
}
.clear-btn:hover {
  color: var(--error);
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
.user-summary {
  display: flex;
  gap: 1.5rem;
  padding: 0.75rem 1rem;
  background: var(--success-light);
  border-radius: var(--radius);
  margin-bottom: 1rem;
  font-size: 0.85rem;
  color: var(--success-dark);
}
.history-table-wrap {
  max-height: 400px;
  overflow-y: auto;
  border: 1px solid var(--border);
  border-radius: var(--radius);
}
.history-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.8rem;
}
.history-table th {
  background: var(--bg);
  padding: 0.5rem 0.75rem;
  text-align: left;
  font-weight: 600;
  position: sticky;
  top: 0;
}
.history-table td {
  padding: 0.4rem 0.75rem;
  border-top: 1px solid var(--border);
}
.history-table tr:hover td {
  background: var(--bg);
}
.empty-hint {
  text-align: center;
  color: var(--text-muted);
  padding: 1.5rem;
  font-size: 0.85rem;
}
</style>
