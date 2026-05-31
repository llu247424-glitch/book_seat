<template>
  <div>
    <NavBar />
    <div class="container">
      <div v-if="loading" class="loading">加载中...</div>
      <div v-else-if="error" class="error-card">
        <p>{{ error }}</p>
        <button @click="$router.push('/')">返回座位</button>
      </div>
      <div v-else class="checkin-card">
        <h2>{{ seatInfo.name }}</h2>
        <span class="badge" :class="seatInfo.seat_type">
          {{ seatInfo.seat_type === 'fixed' ? '固定座位' : '共享座位' }}
        </span>

        <div v-if="seatInfo.is_occupied && !isMySeat" class="message occupied">
          该座位已被占用：{{ seatInfo.occupant_name }}
        </div>

        <div v-else-if="seatInfo.seat_type === 'fixed' && !isAssignedToMe" class="message reserved">
          该座位为固定座位：{{ seatInfo.assigned_user_name }}
        </div>

        <div v-else-if="hasFixedSeat && seatInfo.seat_type === 'shared'" class="message reserved">
          您有固定座位，请在固定座位签到
        </div>

        <div v-else-if="cooldownRemaining > 0" class="message cooldown">
          冷静期：请等待 {{ cooldownRemaining }} 秒
        </div>

        <!-- On leave state -->
        <div v-else-if="isMySeat && isOnLeave" class="action-section">
          <div class="leave-status">
            <span class="leave-icon">⏸</span>
            <span class="leave-text">临时离开中</span>
            <span class="leave-remaining">剩余 {{ leaveRemaining }} 分钟</span>
          </div>
          <button class="btn return" @click="handleReturnLeave">确认返回</button>
        </div>

        <!-- Normal checked-in state (not on leave) -->
        <div v-else-if="isMySeat && !isOnLeave" class="action-section">
          <div class="elapsed">
            <span class="label">已用时间</span>
            <span class="time">{{ formatTime(elapsedMinutes) }}</span>
          </div>
          <button class="btn leave-btn" @click="handleStartLeave">⏸ 临时离开</button>
          <button class="btn checkout" @click="handleCheckout">确认签退</button>
        </div>

        <div v-else-if="isAlreadyCheckedIn" class="action-section">
          <div class="switch-info">
            <p>您当前在座位 <strong>{{ currentSeatName }}</strong></p>
            <p>是否切换到{{ seatInfo.name }}？</p>
          </div>
          <button class="btn switch" @click="handleCheckin">切换到该座位</button>
        </div>

        <div v-else class="action-section">
          <button class="btn checkin" @click="handleCheckin">确认签到</button>
        </div>

        <button class="back-link" @click="$router.push('/')">返回座位</button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import NavBar from '../components/NavBar.vue'
import { useAuthStore } from '../stores/auth'
import { formatTime } from '../utils/format'
import { useConfirm } from '../composables/useConfirm'
import api from '../api'

const confirm = useConfirm()
const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const seatInfo = ref(null)
const loading = ref(true)
const error = ref('')
const cooldownRemaining = ref(0)
const elapsedMinutes = ref(0)
const currentSeatName = ref('')
const isOnLeave = ref(false)
const leaveRemaining = ref(0)
let leaveTimer = null

const isMySeat = computed(() => seatInfo.value?.current_user_checked_in && seatInfo.value?.current_user_seat_id === seatInfo.value?.id)
const isAlreadyCheckedIn = computed(() => seatInfo.value?.current_user_checked_in && seatInfo.value?.current_user_seat_id !== seatInfo.value?.id)
const isAssignedToMe = computed(() => seatInfo.value?.assigned_user_id === auth.user?.id)
const hasFixedSeat = computed(() => {
  return seatInfo.value?.seat_type === 'shared' && seatInfo.value?.user_has_fixed_seat
})

function startLeaveCountdown() {
  if (leaveTimer) clearInterval(leaveTimer)
  leaveTimer = setInterval(() => {
    if (leaveRemaining.value > 0) {
      leaveRemaining.value--
    } else {
      clearInterval(leaveTimer)
      leaveTimer = null
      loadSeatInfo().then(() => {
        if (!isOnLeave.value && !isMySeat.value) {
          error.value = '临时离开超时，已自动签退'
        }
      })
    }
  }, 60000)
}

async function loadSeatInfo() {
  try {
    const token = route.query.token
    if (!token) {
      error.value = '未提供座位信息'
      return
    }
    const res = await api.get(`/api/seats/by-token/${token}`)
    seatInfo.value = res.data
    cooldownRemaining.value = res.data.cooldown_remaining || 0

    if (res.data.current_user_checked_in) {
      const statusRes = await api.get('/api/checkin/status')
      if (statusRes.data.is_checked_in) {
        elapsedMinutes.value = statusRes.data.elapsed_minutes
        currentSeatName.value = statusRes.data.seat_name
        isOnLeave.value = statusRes.data.is_on_leave || false
        if (statusRes.data.is_on_leave) {
          leaveRemaining.value = statusRes.data.leave_remaining_minutes || 0
          startLeaveCountdown()
        }
      }
    }
  } catch (e) {
    error.value = e.response?.data?.detail || '加载座位信息失败'
  } finally {
    loading.value = false
  }
}

async function handleCheckin() {
  if (!await confirm(`确认签到到 ${seatInfo.value.name}？`)) return
  try {
    await api.post('/api/checkin', { seat_token: route.query.token })
    router.push('/')
  } catch (e) {
    error.value = e.response?.data?.detail || '签到失败'
    if (e.response?.status === 429) {
      cooldownRemaining.value = parseInt(e.response.data.detail.match(/\d+/)?.[0] || 60)
    }
  }
}

async function handleStartLeave() {
  const message = [
    '确认临时离开？',
    '',
    '⏱ 限时 30 分钟内返回',
    '❌ 超时未归将自动签退',
    '📝 本次签到记录将被取消',
    '',
    '是否继续？'
  ].join('\n')
  if (!await confirm(message, { type: 'warning' })) return
  try {
    await api.post('/api/checkin', { seat_token: route.query.token })
    await loadSeatInfo()
  } catch (e) {
    error.value = e.response?.data?.detail || '操作失败'
  }
}

async function handleReturnLeave() {
  if (!await confirm('确认返回？')) return
  try {
    await api.post('/api/checkin', { seat_token: route.query.token })
    await loadSeatInfo()
  } catch (e) {
    error.value = e.response?.data?.detail || '操作失败'
  }
}

async function handleCheckout() {
  if (!await confirm('确认签退？', { type: 'warning' })) return
  try {
    await api.post('/api/checkout', { seat_id: seatInfo.value.id })
    router.push('/')
  } catch (e) {
    error.value = e.response?.data?.detail || '签退失败'
  }
}

onMounted(loadSeatInfo)
onUnmounted(() => {
  if (leaveTimer) clearInterval(leaveTimer)
})
</script>

<style scoped>
.container {
  max-width: 480px;
  margin: 0 auto;
  padding: 1.5rem;
}
.checkin-card {
  background: white;
  border-radius: var(--radius);
  padding: 2rem;
  box-shadow: var(--shadow-md);
  text-align: center;
}
h2 {
  margin: 0 0 0.5rem;
}
.badge {
  display: inline-block;
  padding: 0.25rem 0.75rem;
  border-radius: var(--radius-sm);
  font-size: 0.75rem;
  margin-bottom: 1.5rem;
}
.badge.fixed {
  background: var(--primary-light);
  color: var(--primary-dark);
}
.badge.shared {
  background: var(--bg);
  color: var(--text-secondary);
}
.message {
  padding: 1rem;
  border-radius: var(--radius);
  margin-bottom: 1.5rem;
  font-size: 0.9rem;
}
.message.occupied {
  background: var(--warning-light);
  color: var(--warning-dark);
}
.message.reserved {
  background: #fce4ec;
  color: #c62828;
}
.message.cooldown {
  background: #f3e5f5;
  color: #6a1b9a;
}
.action-section {
  margin-bottom: 1.5rem;
}
.elapsed {
  margin-bottom: 1rem;
}
.elapsed .label {
  display: block;
  font-size: 0.75rem;
  color: var(--text-muted);
  margin-bottom: 0.25rem;
}
.elapsed .time {
  font-size: 2rem;
  font-weight: bold;
  color: var(--success);
}
.switch-info {
  margin-bottom: 1rem;
  font-size: 0.9rem;
  color: var(--text-secondary);
}
.btn {
  width: 100%;
  padding: 1rem;
  border: none;
  border-radius: var(--radius-sm);
  font-size: 1rem;
  font-weight: 600;
  cursor: pointer;
}
.btn.checkin {
  background: var(--success);
  color: white;
}
.btn.checkout {
  background: var(--warning);
  color: white;
}
.btn.switch {
  background: var(--primary);
  color: white;
}
.btn:hover {
  opacity: 0.9;
}
.back-link {
  display: block;
  margin-top: 1rem;
  color: var(--text-muted);
  background: none;
  border: none;
  cursor: pointer;
  font-size: 0.875rem;
}
.loading, .error-card {
  text-align: center;
  padding: 2rem;
}
.error-card button {
  margin-top: 1rem;
  padding: 0.5rem 1rem;
  background: var(--success);
  color: white;
  border: none;
  border-radius: var(--radius-sm);
  cursor: pointer;
}
.leave-status {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0.5rem;
  margin-bottom: 1rem;
  padding: 1rem;
  background: var(--primary-light);
  border-radius: var(--radius);
}
.leave-icon {
  font-size: 1.5rem;
}
.leave-text {
  font-weight: 600;
  color: var(--primary-dark);
}
.leave-remaining {
  font-size: 0.8rem;
  color: var(--primary-dark);
}
.btn.leave-btn {
  background: white;
  color: var(--primary);
  border: 2px solid var(--primary);
  margin-bottom: 0.5rem;
}
.btn.leave-btn:hover {
  background: var(--primary-light);
}
.btn.return {
  background: var(--primary);
  color: white;
}
</style>
