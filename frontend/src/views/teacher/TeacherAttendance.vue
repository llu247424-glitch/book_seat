<template>
  <section>
    <div class="live-panel">
      <div class="live-header">
        <div>
          <strong><span class="live-dot"></span> 实时座位使用</strong>
          <span class="live-meta">{{ checkedInCount }} / {{ seatStatuses.length }} 人正在使用座位</span>
        </div>
        <button @click="loadSeatStatus">刷新</button>
      </div>
      <div class="seat-grid">
        <div
          v-for="status in seatStatuses"
          :key="status.user_id"
          class="seat-card"
          :class="{ occupied: status.is_checked_in, leaving: status.is_on_leave }"
        >
          <div class="seat-student">
            <strong>{{ status.name }}</strong>
            <span>{{ status.username }}</span>
          </div>
          <div class="seat-state">
            <template v-if="status.is_checked_in">
              <strong>{{ status.seat_name }}</strong>
              <span>{{ status.is_on_leave ? '临时离开' : `已使用 ${formatTime(status.elapsed_minutes)}` }}</span>
            </template>
            <span v-else>当前未签到</span>
          </div>
        </div>
      </div>
      <p v-if="seatStatuses.length === 0" class="empty live-empty">组内暂无学生</p>
      <span v-if="lastUpdated" class="updated-at">最后更新：{{ lastUpdated }}</span>
    </div>

    <div class="filters">
      <input v-model="startDate" type="date" />
      <span>至</span>
      <input v-model="endDate" type="date" />
      <button @click="loadAttendance">筛选</button>
      <button class="export" @click="exportSummary">导出</button>
    </div>

    <div v-for="item in attendance" :key="item.user_id" class="attendance-row" @click="openDetail(item)">
      <div>
        <strong>{{ item.name }}</strong>
        <span>{{ item.username }}</span>
      </div>
      <div class="summary">
        <strong>{{ item.total_valid }} 天有效</strong>
        <span>{{ item.total_minutes }} 分钟</span>
        <span v-if="seatStatusFor(item.user_id)?.is_checked_in" class="current-seat">
          当前：{{ seatStatusFor(item.user_id).seat_name }}
        </span>
      </div>
    </div>
    <p v-if="attendance.length === 0" class="empty">当前范围内暂无组员出勤数据</p>

    <BaseModal v-model="showDetail" :title="`${selected?.name || ''} 出勤详情`" wide>
      <div v-if="history" class="detail-summary">
        <span>累计有效：{{ history.summary.total_valid_days }} 天</span>
        <span>累计时长：{{ history.summary.total_minutes }} 分钟</span>
      </div>
      <div class="table-wrap">
        <table>
          <thead><tr><th>座位</th><th>签到</th><th>签退</th><th>时长</th></tr></thead>
          <tbody>
            <tr v-for="(session, index) in history?.sessions || []" :key="index">
              <td>{{ session.seat_name }}</td>
              <td>{{ formatDateTime(session.check_in_time) }}</td>
              <td>{{ session.check_out_time ? formatDateTime(session.check_out_time) : '—' }}</td>
              <td>{{ session.duration_minutes == null ? '—' : `${session.duration_minutes}min` }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <template #actions><button @click="showDetail = false">关闭</button></template>
    </BaseModal>
  </section>
</template>

<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import api from '../../api'
import BaseModal from '../../components/BaseModal.vue'
import { exportCSV } from '../../utils/export'
import { formatDateTime, formatTime } from '../../utils/format'

const attendance = ref([])
const startDate = ref('')
const endDate = ref('')
const showDetail = ref(false)
const selected = ref(null)
const history = ref(null)
const seatStatuses = ref([])
const lastUpdated = ref('')
let seatStatusTimer = null

const checkedInCount = computed(() => seatStatuses.value.filter(status => status.is_checked_in).length)

function seatStatusFor(userId) {
  return seatStatuses.value.find(status => status.user_id === userId)
}

async function loadSeatStatus() {
  try {
    const res = await api.get('/api/teacher/seat-status')
    seatStatuses.value = res.data
    lastUpdated.value = new Date().toLocaleTimeString('zh-CN', { hour12: false })
  } catch (e) {
    console.error('刷新组内座位状态失败:', e)
  }
}

async function loadAttendance() {
  const params = {}
  if (startDate.value) params.start_date = startDate.value
  if (endDate.value) params.end_date = endDate.value
  const res = await api.get('/api/teacher/attendance', { params })
  attendance.value = res.data
}

async function openDetail(item) {
  selected.value = item
  history.value = null
  showDetail.value = true
  const res = await api.get(`/api/teacher/attendance/${item.user_id}`)
  history.value = res.data
}

function exportSummary() {
  const rows = attendance.value.map(item => [item.name, item.username, item.total_valid, item.total_minutes])
  exportCSV('组内出勤汇总', ['姓名', '用户名', '有效天数', '总分钟数'], rows)
}

onMounted(async () => {
  await Promise.all([loadAttendance(), loadSeatStatus()])
  seatStatusTimer = setInterval(loadSeatStatus, 5000)
})

onUnmounted(() => {
  if (seatStatusTimer) clearInterval(seatStatusTimer)
})
</script>

<style scoped>
.live-panel { padding: 1rem; margin-bottom: 1rem; background: white; border: 1px solid var(--border); border-radius: var(--radius); }
.live-header { display: flex; justify-content: space-between; align-items: center; gap: 1rem; margin-bottom: 0.75rem; }
.live-header strong, .live-meta { display: block; }
.live-meta { margin-top: 0.2rem; color: var(--text-muted); font-size: 0.75rem; }
.live-header button { padding: 0.4rem 0.7rem; border: 1px solid var(--primary); border-radius: var(--radius-sm); background: var(--primary-light); color: var(--primary-dark); cursor: pointer; }
.live-dot { display: inline-block; width: 8px; height: 8px; margin-right: 0.25rem; border-radius: 50%; background: var(--success); box-shadow: 0 0 0 4px var(--success-light); }
.seat-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 0.5rem; }
.seat-card { display: flex; justify-content: space-between; gap: 0.75rem; padding: 0.7rem; border: 1px solid var(--border); border-radius: var(--radius-sm); background: var(--bg); }
.seat-card.occupied { border-color: var(--success); background: var(--success-light); }
.seat-card.leaving { border-color: var(--primary); background: var(--primary-light); }
.seat-student strong, .seat-student span, .seat-state strong, .seat-state span { display: block; }
.seat-student span, .seat-state span { margin-top: 0.15rem; color: var(--text-muted); font-size: 0.72rem; }
.seat-state { text-align: right; }
.updated-at { display: block; margin-top: 0.65rem; text-align: right; color: var(--text-muted); font-size: 0.7rem; }
.live-empty { padding: 0.75rem !important; }
.filters { display: flex; align-items: center; gap: 0.5rem; flex-wrap: wrap; margin-bottom: 1rem; }
.filters input, .filters button { padding: 0.5rem; border: 1px solid var(--border); border-radius: var(--radius-sm); }
.filters button { background: var(--success); color: white; border-color: var(--success); cursor: pointer; }
.filters .export { background: var(--primary-light); color: var(--primary-dark); border-color: var(--primary); }
.attendance-row { display: flex; justify-content: space-between; align-items: center; padding: 0.85rem 1rem; margin-bottom: 0.5rem; background: white; border: 1px solid var(--border); border-radius: var(--radius); cursor: pointer; }
.attendance-row:hover { border-color: var(--primary); }
.attendance-row span { display: block; margin-top: 0.2rem; color: var(--text-muted); font-size: 0.75rem; }
.summary { text-align: right; }
.current-seat { color: var(--success-dark) !important; font-weight: 600; }
.detail-summary { display: flex; gap: 1.5rem; padding: 0.75rem; margin-bottom: 0.75rem; background: var(--success-light); color: var(--success-dark); border-radius: var(--radius-sm); }
.table-wrap { max-height: 360px; overflow: auto; }
table { width: 100%; border-collapse: collapse; font-size: 0.8rem; }
th, td { padding: 0.5rem; text-align: left; border-bottom: 1px solid var(--border); }
th { background: var(--bg); }
.empty { text-align: center; color: var(--text-muted); padding: 2rem; }
@media (max-width: 600px) { .seat-grid { grid-template-columns: 1fr; } }
</style>
