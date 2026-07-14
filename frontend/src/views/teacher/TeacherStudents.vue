<template>
  <section>
    <button class="btn-add" @click="toggleAddPanel">+ 添加学生</button>
    <div v-if="showCreate" class="form-card">
      <div class="add-mode-tabs">
        <button :class="{ active: addMode === 'existing' }" @click="addMode = 'existing'">添加已有账号</button>
        <button :class="{ active: addMode === 'new' }" @click="addMode = 'new'">新建学生账号</button>
        <button :class="{ active: addMode === 'import' }" @click="addMode = 'import'">批量导入新增</button>
      </div>

      <template v-if="addMode === 'existing'">
        <div v-if="availableStudents.length" class="selection-tools">
          <span>已选择 {{ selectedExistingIds.length }} / {{ availableStudents.length }} 人</span>
          <button @click="selectAllExisting">全选</button>
          <button @click="selectedExistingIds = []">清空</button>
        </div>
        <div v-if="availableStudents.length" class="existing-list">
          <label v-for="student in availableStudents" :key="student.id" class="existing-item">
            <input v-model="selectedExistingIds" type="checkbox" :value="student.id" />
            <span><strong>{{ student.name }}</strong>（{{ student.username }}）</span>
          </label>
        </div>
        <p v-if="availableStudents.length === 0" class="empty-available">没有可添加的未分组学生账号</p>
        <div class="form-actions">
          <button :disabled="selectedExistingIds.length === 0 || saving" @click="bindExistingStudents">
            {{ saving ? '添加中...' : `将所选 ${selectedExistingIds.length} 人加入本组` }}
          </button>
          <button type="button" class="secondary" @click="showCreate = false">取消</button>
        </div>
      </template>

      <form v-else-if="addMode === 'new'" class="new-student-form" @submit.prevent="createStudent">
        <input v-model.trim="form.username" placeholder="用户名" required />
        <input v-model.trim="form.name" placeholder="姓名" required />
        <input v-model="form.password" type="password" minlength="6" placeholder="初始密码（至少6位）" required />
        <div class="form-actions">
          <button type="submit" :disabled="saving">{{ saving ? '保存中...' : '创建并加入' }}</button>
          <button type="button" class="secondary" @click="showCreate = false">取消</button>
        </div>
      </form>

      <div v-else class="import-panel">
        <p>上传 CSV 或 TXT 文件，批量创建学生并自动加入本组。</p>
        <code>username,name,password</code>
        <code>zhangsan,张三,123456</code>
        <input type="file" accept=".csv,.txt" :disabled="saving" @change="importStudents" />
        <p class="import-tip">文件需使用 UTF-8 编码，密码至少 6 位，最大 2MB。</p>
        <div class="form-actions">
          <button type="button" class="secondary" @click="showCreate = false">关闭</button>
        </div>
      </div>
    </div>

    <p v-if="message" class="message">{{ message }}</p>
    <div v-for="student in students" :key="student.id" class="student-row">
      <div class="student-info">
        <strong>{{ student.name }}</strong>
        <span>{{ student.username }}</span>
      </div>
      <div class="seat-info" :class="{ active: seatStatusFor(student.id)?.is_checked_in }">
        <template v-if="seatStatusFor(student.id)?.is_checked_in">
          <strong>{{ seatStatusFor(student.id).seat_name }}</strong>
          <span v-if="seatStatusFor(student.id).is_on_leave">临时离开</span>
          <span v-else>正在使用 · {{ formatTime(seatStatusFor(student.id).elapsed_minutes) }}</span>
        </template>
        <span v-else>当前未签到</span>
      </div>
      <div class="actions">
        <button @click="openEdit(student)">改名</button>
        <button @click="resetPassword(student)">重置密码</button>
        <button class="danger" @click="removeStudent(student)">移出组</button>
      </div>
    </div>
    <p v-if="!loading && students.length === 0" class="empty">组内还没有学生</p>

    <BaseModal v-model="showEdit" title="修改学生姓名">
      <input v-model.trim="editName" class="modal-input" placeholder="学生姓名" />
      <template #actions>
        <button class="secondary" @click="showEdit = false">取消</button>
        <button @click="saveEdit">保存</button>
      </template>
    </BaseModal>
  </section>
</template>

<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import api from '../../api'
import BaseModal from '../../components/BaseModal.vue'
import { useConfirm } from '../../composables/useConfirm'
import { formatTime } from '../../utils/format'

const emit = defineEmits(['changed'])
const confirm = useConfirm()
const students = ref([])
const loading = ref(true)
const saving = ref(false)
const showCreate = ref(false)
const message = ref('')
const form = ref({ username: '', name: '', password: '' })
const addMode = ref('existing')
const availableStudents = ref([])
const selectedExistingIds = ref([])
const showEdit = ref(false)
const editingStudent = ref(null)
const editName = ref('')
const seatStatuses = ref([])
let seatStatusTimer = null

function seatStatusFor(studentId) {
  return seatStatuses.value.find(status => status.user_id === studentId)
}

async function loadSeatStatus() {
  try {
    const res = await api.get('/api/teacher/seat-status')
    seatStatuses.value = res.data
  } catch (e) {
    console.error('刷新学生座位状态失败:', e)
  }
}

async function loadStudents() {
  loading.value = true
  try {
    const res = await api.get('/api/teacher/students')
    students.value = res.data
  } finally {
    loading.value = false
  }
}

async function loadAvailableStudents() {
  const res = await api.get('/api/teacher/available-students')
  availableStudents.value = res.data
}

async function toggleAddPanel() {
  showCreate.value = !showCreate.value
  message.value = ''
  if (showCreate.value) {
    addMode.value = 'existing'
    selectedExistingIds.value = []
    await loadAvailableStudents()
  }
}

function selectAllExisting() {
  selectedExistingIds.value = availableStudents.value.map(student => student.id)
}

async function bindExistingStudents() {
  if (selectedExistingIds.value.length === 0) return
  saving.value = true
  message.value = ''
  try {
    const res = await api.post('/api/teacher/student-bindings/batch', {
      student_ids: selectedExistingIds.value,
    })
    selectedExistingIds.value = []
    showCreate.value = false
    await Promise.all([loadStudents(), loadAvailableStudents(), loadSeatStatus()])
    message.value = `成功添加 ${res.data.added} 名学生${res.data.skipped ? `，跳过 ${res.data.skipped} 人` : ''}`
    emit('changed')
  } catch (e) {
    message.value = e.response?.data?.detail || '添加已有学生失败'
  } finally {
    saving.value = false
  }
}

async function importStudents(event) {
  const file = event.target.files?.[0]
  if (!file) return
  saving.value = true
  message.value = ''
  try {
    const formData = new FormData()
    formData.append('file', file)
    const res = await api.post('/api/teacher/students/import', formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })
    const result = res.data
    const parts = [`成功导入 ${result.success} 人`]
    if (result.skipped) parts.push(`跳过 ${result.skipped} 人`)
    if (result.errors.length) parts.push(`${result.errors.length} 行有误：${result.errors.join('；')}`)
    message.value = parts.join('，')
    showCreate.value = false
    await Promise.all([loadStudents(), loadAvailableStudents(), loadSeatStatus()])
    emit('changed')
  } catch (e) {
    message.value = e.response?.data?.detail || '批量导入失败'
  } finally {
    event.target.value = ''
    saving.value = false
  }
}

async function createStudent() {
  saving.value = true
  message.value = ''
  try {
    await api.post('/api/teacher/students', form.value)
    form.value = { username: '', name: '', password: '' }
    showCreate.value = false
    await loadStudents()
    await loadAvailableStudents()
    emit('changed')
  } catch (e) {
    message.value = e.response?.data?.detail || '添加学生失败'
  } finally {
    saving.value = false
  }
}

function openEdit(student) {
  editingStudent.value = student
  editName.value = student.name
  showEdit.value = true
}

async function saveEdit() {
  if (!editingStudent.value || !editName.value) return
  await api.put(`/api/teacher/students/${editingStudent.value.id}`, { name: editName.value })
  showEdit.value = false
  await loadStudents()
}

async function resetPassword(student) {
  if (!await confirm(`确认将 ${student.name} 的密码重置为 123456？`, { type: 'warning' })) return
  await api.post(`/api/teacher/students/${student.id}/reset-password`)
  message.value = `${student.name} 的密码已重置为 123456`
}

async function removeStudent(student) {
  if (!await confirm(`确认将 ${student.name} 移出本组？账号和历史出勤会保留。`, { type: 'danger' })) return
  await api.delete(`/api/teacher/students/${student.id}`)
  await Promise.all([loadStudents(), loadAvailableStudents(), loadSeatStatus()])
  emit('changed')
}

onMounted(async () => {
  await Promise.all([loadStudents(), loadSeatStatus()])
  seatStatusTimer = setInterval(loadSeatStatus, 5000)
})

onUnmounted(() => {
  if (seatStatusTimer) clearInterval(seatStatusTimer)
})
</script>

<style scoped>
.btn-add { width: 100%; padding: 0.75rem; margin-bottom: 1rem; background: var(--success-light); color: var(--success-dark); border: 2px dashed var(--success); border-radius: var(--radius); cursor: pointer; }
.form-card { display: grid; gap: 0.75rem; padding: 1rem; margin-bottom: 1rem; background: white; border: 1px solid var(--border); border-radius: var(--radius); }
.form-card > input, .form-card select, .modal-input, .new-student-form input { box-sizing: border-box; width: 100%; padding: 0.7rem; border: 1px solid var(--border); border-radius: var(--radius-sm); background: white; }
.new-student-form { display: grid; gap: 0.75rem; }
.add-mode-tabs { display: flex; gap: 0.5rem; }
.add-mode-tabs button { flex: 1; padding: 0.6rem; border: 1px solid var(--border); border-radius: var(--radius-sm); background: var(--bg); color: var(--text-secondary); cursor: pointer; }
.add-mode-tabs button.active { border-color: var(--success); background: var(--success-light); color: var(--success-dark); }
.empty-available { margin: 0; padding: 0.5rem; text-align: center; color: var(--text-muted); font-size: 0.85rem; }
.selection-tools { display: flex; align-items: center; gap: 0.5rem; color: var(--text-secondary); font-size: 0.85rem; }
.selection-tools span { flex: 1; }
.selection-tools button { padding: 0.3rem 0.6rem; border: 1px solid var(--border); border-radius: var(--radius-sm); background: white; cursor: pointer; }
.existing-list { max-height: 260px; overflow-y: auto; border: 1px solid var(--border); border-radius: var(--radius-sm); }
.existing-item { display: flex; align-items: center; gap: 0.65rem; padding: 0.65rem 0.75rem; border-bottom: 1px solid var(--border); cursor: pointer; }
.existing-item:last-child { border-bottom: 0; }
.existing-item:hover { background: var(--bg); }
.existing-item input { width: auto; margin: 0; }
.import-panel { display: grid; gap: 0.65rem; }
.import-panel p { margin: 0; color: var(--text-secondary); }
.import-panel code { display: block; padding: 0.4rem 0.6rem; background: var(--bg); border-radius: var(--radius-sm); }
.import-panel .import-tip { color: var(--text-muted); font-size: 0.8rem; }
.form-actions { display: flex; gap: 0.5rem; }
.form-actions button { flex: 1; padding: 0.65rem; border: 0; border-radius: var(--radius-sm); background: var(--success); color: white; cursor: pointer; }
.secondary { background: var(--bg) !important; color: var(--text-secondary) !important; }
.student-row { display: flex; align-items: center; gap: 1rem; padding: 0.85rem 1rem; margin-bottom: 0.5rem; background: white; border: 1px solid var(--border); border-radius: var(--radius); }
.student-info { flex: 1; min-width: 0; }
.student-info strong, .student-info span { display: block; }
.student-info span { margin-top: 0.2rem; color: var(--text-muted); font-size: 0.75rem; }
.seat-info { min-width: 130px; padding: 0.45rem 0.65rem; text-align: center; color: var(--text-muted); background: var(--bg); border: 1px solid var(--border); border-radius: var(--radius-sm); }
.seat-info.active { color: var(--success-dark); background: var(--success-light); border-color: var(--success); }
.seat-info strong, .seat-info span { display: block; }
.seat-info span { margin-top: 0.15rem; font-size: 0.72rem; }
.actions { display: flex; gap: 0.4rem; flex-wrap: wrap; justify-content: flex-end; }
.actions button { padding: 0.35rem 0.6rem; background: white; border: 1px solid var(--border); border-radius: var(--radius-sm); cursor: pointer; }
.actions .danger { color: var(--error); border-color: var(--error); }
.message { padding: 0.65rem; background: var(--primary-light); color: var(--primary-dark); border-radius: var(--radius-sm); }
.empty { text-align: center; color: var(--text-muted); padding: 2rem; }
@media (max-width: 600px) { .student-row { align-items: flex-start; flex-direction: column; } .seat-info { box-sizing: border-box; width: 100%; text-align: left; } .actions { width: 100%; justify-content: flex-start; } }
</style>
