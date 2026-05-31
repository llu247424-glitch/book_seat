<template>
  <div>
    <NavBar />
    <div class="container">
      <div class="tabs">
        <button :class="{ active: tab === 'users' }" @click="tab = 'users'">用户管理</button>
        <button :class="{ active: tab === 'seats' }" @click="tab = 'seats'">座位管理</button>
        <button :class="{ active: tab === 'attendance' }" @click="tab = 'attendance'">出勤统计</button>
        <button :class="{ active: tab === 'settings' }" @click="tab = 'settings'">系统设置</button>
      </div>

      <AdminUsers v-if="tab === 'users'" />
      <AdminSeats v-if="tab === 'seats'" />
      <AdminAttendance v-if="tab === 'attendance'" />
      <AdminSettings v-if="tab === 'settings'" />
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import NavBar from '../components/NavBar.vue'
import AdminUsers from './admin/AdminUsers.vue'
import AdminSeats from './admin/AdminSeats.vue'
import AdminAttendance from './admin/AdminAttendance.vue'
import AdminSettings from './admin/AdminSettings.vue'

const tab = ref('users')
</script>

<style scoped>
.container {
  max-width: 640px;
  margin: 0 auto;
  padding: 1rem;
}
.tabs {
  display: flex;
  gap: 0.5rem;
  margin-bottom: 1.5rem;
}
.tabs button {
  flex: 1;
  padding: 0.75rem;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  background: white;
  cursor: pointer;
}
.tabs button.active {
  background: var(--success);
  color: white;
  border-color: var(--success);
}
</style>
