<template>
  <div>
    <NavBar />
    <div class="container">
      <div class="period-toggle">
        <button :class="{ active: period === 'week' }" @click="period = 'week'; load()">本周</button>
        <button :class="{ active: period === 'month' }" @click="period = 'month'; load()">本月</button>
      </div>

      <div class="leaderboard">
        <div
          v-for="(entry, i) in visibleEntries"
          :key="entry.user_id"
          class="entry-row"
          :class="{ 'top': i < 3, 'is-me': entry.user_id === auth.user?.id }"
        >
          <div class="rank" :class="rankClass(i)">{{ i + 1 }}</div>
          <div class="name">
            {{ entry.name }}
            <span v-if="entry.user_id === auth.user?.id" class="me-tag">我</span>
          </div>
          <div class="stats">
            <span class="rate">{{ (entry.attendance_rate * 100).toFixed(1) }}%</span>
            <span class="count">{{ entry.valid_count }}次有效</span>
          </div>
        </div>
        <p v-if="entries.length === 0" class="empty">暂无数据</p>
      </div>

      <!-- 展开/收起 -->
      <button v-if="entries.length > defaultShow" class="btn-toggle" @click="showAll = !showAll">
        {{ showAll ? '收起' : `查看全部 ${entries.length} 人` }}
      </button>

      <!-- 我的排名（不在可见列表中时固定底部显示） -->
      <div v-if="myRank && !myRankVisible" class="my-rank-card">
        <span class="my-rank-label">我的排名</span>
        <span class="my-rank-value">第 {{ myRank.rank }} 名</span>
        <span class="my-rank-rate">{{ (myRank.attendance_rate * 100).toFixed(1) }}%</span>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import NavBar from '../components/NavBar.vue'
import { useAuthStore } from '../stores/auth'
import api from '../api'

const defaultShow = 10

const auth = useAuthStore()
const period = ref('week')
const entries = ref([])
const showAll = ref(false)

const visibleEntries = computed(() => {
  return showAll.value ? entries.value : entries.value.slice(0, defaultShow)
})

const myRank = computed(() => {
  const idx = entries.value.findIndex(e => e.user_id === auth.user?.id)
  if (idx === -1) return null
  return { rank: idx + 1, ...entries.value[idx] }
})

// 我的排名是否在当前可见列表中
const myRankVisible = computed(() => {
  return visibleEntries.value.some(e => e.user_id === auth.user?.id)
})

function rankClass(index) {
  if (index === 0) return 'rank-1'
  if (index === 1) return 'rank-2'
  if (index === 2) return 'rank-3'
  return ''
}

async function load() {
  showAll.value = false
  const res = await api.get(`/api/attendance/leaderboard?period=${period.value}`)
  entries.value = res.data
}

onMounted(load)
</script>

<style scoped>
.container {
  max-width: 480px;
  margin: 0 auto;
  padding: 1rem;
}
.period-toggle {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 1.5rem;
}
.period-toggle button {
  flex: 1;
  padding: 0.75rem;
  border: 1px solid #ddd;
  border-radius: 10px;
  background: white;
  cursor: pointer;
  font-size: 0.9rem;
}
.period-toggle button.active {
  background: #4caf50;
  color: white;
  border-color: #4caf50;
}
.leaderboard {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}
.entry-row {
  display: flex;
  align-items: center;
  background: white;
  border-radius: 12px;
  padding: 1rem;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08);
  gap: 1rem;
  transition: background 0.2s;
}
.entry-row.top {
  border-left: 4px solid #4caf50;
}
.entry-row.is-me {
  background: #f1f8e9;
}
.rank {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: bold;
  font-size: 1rem;
  background: #f5f5f5;
  color: #666;
  flex-shrink: 0;
}
.rank-1 {
  background: #ffd700;
  color: white;
}
.rank-2 {
  background: #c0c0c0;
  color: white;
}
.rank-3 {
  background: #cd7f32;
  color: white;
}
.name {
  flex: 1;
  font-weight: 600;
}
.me-tag {
  display: inline-block;
  font-size: 0.65rem;
  background: #4caf50;
  color: white;
  padding: 0.1rem 0.35rem;
  border-radius: 4px;
  margin-left: 0.35rem;
  vertical-align: middle;
}
.stats {
  text-align: right;
}
.rate {
  display: block;
  font-size: 1.125rem;
  font-weight: bold;
  color: #4caf50;
}
.count {
  font-size: 0.75rem;
  color: #999;
}
.empty {
  text-align: center;
  color: #999;
  padding: 2rem;
}
.btn-toggle {
  width: 100%;
  padding: 0.75rem;
  margin-top: 0.75rem;
  background: #f5f5f5;
  border: 1px solid #ddd;
  border-radius: 10px;
  cursor: pointer;
  font-size: 0.85rem;
  color: #666;
}
.btn-toggle:hover {
  background: #eee;
}
.my-rank-card {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  background: #e3f2fd;
  border: 1px solid #90caf9;
  border-radius: 10px;
  padding: 0.875rem 1rem;
  margin-top: 0.75rem;
}
.my-rank-label {
  font-size: 0.8rem;
  color: #1565c0;
}
.my-rank-value {
  font-weight: bold;
  color: #1565c0;
}
.my-rank-rate {
  margin-left: auto;
  font-weight: 600;
  color: #1565c0;
}
</style>
