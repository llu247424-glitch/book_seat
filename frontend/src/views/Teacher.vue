<template>
  <div>
    <NavBar />
    <main class="container">
      <div class="page-header">
        <div>
          <h2>{{ group?.name || '我的出勤组' }}</h2>
          <p v-if="group">共 {{ group.member_count }} 名学生</p>
        </div>
      </div>
      <div class="tabs">
        <button :class="{ active: tab === 'students' }" @click="tab = 'students'">学生管理</button>
        <button :class="{ active: tab === 'attendance' }" @click="tab = 'attendance'">组内出勤</button>
      </div>
      <p v-if="error" class="error-card">{{ error }}</p>
      <template v-else>
        <TeacherStudents v-if="tab === 'students'" @changed="loadGroup" />
        <TeacherAttendance v-else />
      </template>
    </main>
  </div>
</template>

<script setup>
import { onMounted, ref } from 'vue'
import api from '../api'
import NavBar from '../components/NavBar.vue'
import TeacherStudents from './teacher/TeacherStudents.vue'
import TeacherAttendance from './teacher/TeacherAttendance.vue'

const tab = ref('students')
const group = ref(null)
const error = ref('')

async function loadGroup() {
  try {
    const res = await api.get('/api/teacher/group')
    group.value = res.data
    error.value = ''
  } catch (e) {
    error.value = e.response?.data?.detail || '加载出勤组失败'
  }
}

onMounted(loadGroup)
</script>

<style scoped>
.container { max-width: 720px; margin: 0 auto; padding: 1rem; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 1rem; }
.page-header h2 { margin: 0; }
.page-header p { margin: 0.25rem 0 0; color: var(--text-muted); font-size: 0.85rem; }
.tabs { display: flex; gap: 0.5rem; margin-bottom: 1rem; }
.tabs button { flex: 1; padding: 0.75rem; border: 1px solid var(--border); border-radius: var(--radius); background: white; cursor: pointer; }
.tabs button.active { background: var(--success); color: white; border-color: var(--success); }
.error-card { padding: 1rem; border-radius: var(--radius); background: var(--error-light); color: var(--error-dark); }
</style>
