<template>
  <div>
    <NavBar />
    <div class="container">
      <div class="stats-row">
        <div class="stat-card">
          <span class="stat-value">{{ validCount }}</span>
          <span class="stat-label">有效出勤</span>
        </div>
        <div class="stat-card">
          <span class="stat-value">{{ formatTime(totalMinutes) }}</span>
          <span class="stat-label">总时长</span>
        </div>
      </div>

      <div class="calendar">
        <div class="calendar-header">
          <button @click="prevMonth">&lt;</button>
          <span>{{ monthLabel }}</span>
          <button @click="nextMonth">&gt;</button>
        </div>
        <div class="calendar-weekdays">
          <span v-for="d in ['一','二','三','四','五','六','日']" :key="d">{{ d }}</span>
        </div>
        <div class="calendar-days">
          <span
            v-for="(day, i) in calendarDays"
            :key="i"
            class="day"
            :class="{
              'empty': !day.date,
              'valid': day.valid,
              'weekend': day.isWeekend,
              'today': day.isToday,
              'clickable': day.date,
            }"
            @click="day.date && openDayDetail(day.date)"
          >
            {{ day.dayNum }}
          </span>
        </div>
      </div>

      <div class="history">
        <div class="history-header">
          <h3>签到记录</h3>
          <button class="btn-export" @click="handleExport">导出 CSV</button>
        </div>
        <!-- 今日实时数据（如果不在已计算记录中） -->
        <div v-if="todayMinutes > 0 && !todayInRecords" class="history-row today">
          <span class="date">{{ todayStr }} (实时)</span>
          <span class="minutes">{{ todayMinutes }}min</span>
          <span class="badge" :class="todayIsValid ? 'valid' : 'invalid'">
            {{ todayIsValid ? '有效' : '进行中' }}
          </span>
        </div>
        <!-- 已计算的历史记录 -->
        <div v-for="record in records" :key="record.id" class="history-row">
          <span class="date">{{ record.date }}</span>
          <span class="minutes">{{ record.total_minutes }}min</span>
          <span v-if="record.bonus" class="badge bonus">+{{ record.bonus }} 奖励</span>
          <span class="badge" :class="record.is_valid ? 'valid' : 'invalid'">
            {{ record.is_valid ? '有效' : '无效' }}
          </span>
        </div>
      </div>
    </div>

    <!-- Day Detail Modal -->
    <BaseModal v-model="showDayDetail" :title="selectedDate + ' 出勤详情'">
      <div v-if="daySessions.length > 0">
        <table class="detail-table">
          <thead>
            <tr><th>签到时间</th><th>座位</th><th>签退时间</th></tr>
          </thead>
          <tbody>
            <tr v-for="s in daySessions" :key="s.id">
              <td>{{ formatDateTime(s.check_in_time) }}</td>
              <td>{{ s.seat_name }}</td>
              <td>{{ s.check_out_time ? formatDateTime(s.check_out_time) : '下一秒' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="empty-hint">当天无签到记录</p>
      <template #actions>
        <button @click="showDayDetail = false">关闭</button>
      </template>
    </BaseModal>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import NavBar from '../components/NavBar.vue'
import BaseModal from '../components/BaseModal.vue'
import { formatTime, formatDateTime } from '../utils/format'
import { exportCSV } from '../utils/export'
import api from '../api'

const records = ref([])
const todayMinutes = ref(0)  // 今日实时出勤时长
const todayIsValid = ref(false)  // 今日是否有效
const currentDate = ref(new Date())
const showDayDetail = ref(false)
const selectedDate = ref('')
const daySessions = ref([])

const monthLabel = computed(() => {
  return currentDate.value.toLocaleDateString('zh-CN', { year: 'numeric', month: 'long' })
})

const validCount = computed(() => {
  // 从已计算的记录中统计有效天数
  const recordsValid = records.value.filter(r => r.is_valid).length
  const recordsBonus = records.value.reduce((sum, r) => sum + (r.bonus || 0), 0)

  // 检查今日是否已在记录中（已过00:05计算）
  const todayStr = new Date().toISOString().split('T')[0]
  const todayInRecords = records.value.some(r => r.date === todayStr)

  // 如果今日不在记录中，且今日实时数据有效，则+1
  const todayValid = !todayInRecords && todayIsValid.value ? 1 : 0

  return recordsValid + recordsBonus + todayValid
})

const totalMinutes = computed(() => {
  // 从已计算的记录中统计总时长
  const recordsTotal = records.value.reduce((sum, r) => sum + r.total_minutes, 0)

  // 如果今日不在记录中，加上今日实时时长
  const todayTotal = !todayInRecords.value ? todayMinutes.value : 0

  return recordsTotal + todayTotal
})

// 今日日期字符串
const todayStr = computed(() => new Date().toISOString().split('T')[0])

// 今日是否已在已计算记录中
const todayInRecords = computed(() => records.value.some(r => r.date === todayStr.value))

const calendarDays = computed(() => {
  const year = currentDate.value.getFullYear()
  const month = currentDate.value.getMonth()
  const firstDay = new Date(year, month, 1)
  const lastDay = new Date(year, month + 1, 0)
  const days = []
  const startOffset = (firstDay.getDay() + 6) % 7

  for (let i = 0; i < startOffset; i++) {
    days.push({ date: null, dayNum: '' })
  }

  for (let d = 1; d <= lastDay.getDate(); d++) {
    const dateStr = `${year}-${String(month + 1).padStart(2, '0')}-${String(d).padStart(2, '0')}`
    const record = records.value.find(r => r.date === dateStr)
    const dateObj = new Date(year, month, d)
    const isToday = dateStr === new Date().toISOString().split('T')[0]

    days.push({
      date: dateStr,
      dayNum: d,
      // 如果是今日且不在记录中，使用实时数据判断
      valid: record?.is_valid || (isToday && !record && todayIsValid.value),
      isWeekend: dateObj.getDay() === 0 || dateObj.getDay() === 6,
      isToday: isToday,
    })
  }

  return days
})

function prevMonth() {
  currentDate.value = new Date(currentDate.value.getFullYear(), currentDate.value.getMonth() - 1, 1)
}

function nextMonth() {
  currentDate.value = new Date(currentDate.value.getFullYear(), currentDate.value.getMonth() + 1, 1)
}

async function openDayDetail(dateStr) {
  selectedDate.value = dateStr
  showDayDetail.value = true
  try {
    const res = await api.get(`/api/attendance/my/detail?date=${dateStr}`)
    daySessions.value = res.data
  } catch (e) {
    daySessions.value = []
  }
}

function handleExport() {
  const month = monthLabel.value
  const rows = records.value.map(r => [
    r.date,
    `${r.total_minutes}分钟`,
    r.is_valid ? '有效' : '无效',
    r.bonus ? `+${r.bonus}` : '',
  ])
  exportCSV(`出勤记录_${month}`, ['日期', '时长', '状态', '奖励'], rows)
}

onMounted(async () => {
  try {
    // 并行获取出勤记录和今日实时数据
    const [attendanceRes, statusRes] = await Promise.all([
      api.get('/api/attendance/my'),
      api.get('/api/checkin/status')
    ])

    records.value = attendanceRes.data

    // 获取今日实时出勤数据
    if (statusRes.data.today_total_minutes) {
      todayMinutes.value = statusRes.data.today_total_minutes
      // 判断今日是否有效（≥180分钟）
      todayIsValid.value = todayMinutes.value >= 180
    }
  } catch (e) {
    console.error('加载出勤数据失败:', e)
  }
})
</script>

<style scoped>
.container {
  max-width: 640px;
  margin: 0 auto;
  padding: 1rem;
}

.stats-row {
  display: flex;
  gap: 1rem;
  margin-bottom: 1.5rem;
}

.stat-card {
  flex: 1;
  background: white;
  border-radius: var(--radius);
  padding: 1.25rem;
  text-align: center;
  box-shadow: var(--shadow-sm);
  transition: all var(--transition-slow);
  border: 1px solid var(--border);
}

.stat-card:hover {
  box-shadow: var(--shadow-md);
  transform: translateY(-2px);
}

.stat-value {
  display: block;
  font-size: 1.75rem;
  font-weight: bold;
  background: var(--gradient);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.stat-label {
  font-size: 0.75rem;
  color: var(--text-muted);
}

.calendar {
  background: white;
  border-radius: var(--radius);
  padding: 1.25rem;
  margin-bottom: 1.5rem;
  box-shadow: var(--shadow-sm);
  border: 1px solid var(--border);
}

.calendar-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 1rem;
}

.calendar-header button {
  background: none;
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 0.25rem 0.75rem;
  cursor: pointer;
  transition: all var(--transition-normal);
}

.calendar-header button:hover {
  background: var(--primary-light);
  border-color: var(--primary);
  color: var(--primary);
}

.calendar-weekdays {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  text-align: center;
  font-size: 0.75rem;
  color: var(--text-muted);
  margin-bottom: 0.5rem;
}

.calendar-days {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 4px;
}

.day {
  aspect-ratio: 1;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  font-size: 0.8rem;
  transition: all var(--transition-normal);
}

.day.empty {
  visibility: hidden;
}

.day.valid {
  background: var(--gradient);
  color: white;
  font-weight: bold;
}

.day.weekend:not(.valid) {
  color: var(--text-muted);
}

.day.today {
  border: 2px solid var(--primary);
}

.day.clickable {
  cursor: pointer;
}

.day.clickable:hover {
  background: var(--primary-light);
}

.history-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 0.75rem;
}

.history-header h3 {
  margin: 0;
  color: var(--text);
}

.btn-export {
  padding: 0.375rem 0.75rem;
  background: var(--primary-light);
  color: var(--primary-dark);
  border: 1px solid var(--primary);
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.8rem;
  transition: all var(--transition-normal);
}

.btn-export:hover {
  background: var(--primary);
  color: white;
}

.history-row {
  display: flex;
  align-items: center;
  background: white;
  padding: 0.75rem 1rem;
  border-radius: 8px;
  margin-bottom: 0.5rem;
  box-shadow: var(--shadow-sm);
  gap: 1rem;
  transition: all var(--transition-slow);
  border: 1px solid var(--border);
}

.history-row:hover {
  box-shadow: var(--shadow-md);
}

.history-row.today {
  background: var(--primary-light);
  border: 1px solid var(--primary);
}

.date {
  flex: 1;
  font-size: 0.875rem;
  color: var(--text);
}

.minutes {
  font-size: 0.875rem;
  color: var(--text-secondary);
}

.badge {
  padding: 0.2rem 0.5rem;
  border-radius: 8px;
  font-size: 0.7rem;
}

.badge.valid {
  background: var(--success-light);
  color: var(--success-dark);
}

.badge.invalid {
  background: var(--bg);
  color: var(--text-muted);
}

.badge.bonus {
  background: var(--warning-light);
  color: var(--warning-dark);
}

.detail-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 0.8rem;
  margin-bottom: 0.5rem;
}

.detail-table th {
  background: var(--bg);
  padding: 0.5rem 0.75rem;
  text-align: left;
  font-weight: 600;
  color: var(--text-secondary);
}

.detail-table td {
  padding: 0.4rem 0.75rem;
  border-top: 1px solid var(--border);
  color: var(--text);
}

.empty-hint {
  text-align: center;
  color: var(--text-muted);
  padding: 1.5rem;
  font-size: 0.85rem;
}
</style>
