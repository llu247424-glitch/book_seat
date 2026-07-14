<template>
  <section>
    <p class="hint">将用户角色设为“老师”后，系统会自动为其创建出勤组。</p>
    <div v-if="availableTeachers.length" class="create-row">
      <select v-model="teacherToCreate">
        <option value="">选择未分组老师</option>
        <option v-for="teacher in availableTeachers" :key="teacher.id" :value="teacher.id">
          {{ teacher.name }}（{{ teacher.username }}）
        </option>
      </select>
      <input v-model.trim="newGroupName" placeholder="出勤组名称" />
      <button :disabled="!teacherToCreate || !newGroupName" @click="createGroup">新建出勤组</button>
    </div>
    <div class="layout">
      <div class="group-list">
        <button
          v-for="group in groups"
          :key="group.id"
          :class="{ active: selectedGroup?.id === group.id }"
          @click="selectGroup(group)"
        >
          <strong>{{ group.name }}</strong>
          <span>{{ group.teacher_name }} · {{ group.member_count }} 人</span>
        </button>
        <p v-if="groups.length === 0" class="empty">暂无出勤组</p>
      </div>

      <div v-if="selectedGroup" class="group-detail">
        <div class="rename-row">
          <input v-model.trim="groupName" />
          <button @click="saveGroupName">保存组名</button>
          <button class="danger" @click="deleteGroup">删除组</button>
        </div>

        <div class="add-row">
          <select v-model="studentToAdd">
            <option value="">选择未分组学生</option>
            <option v-for="student in unassigned" :key="student.id" :value="student.id">
              {{ student.name }}（{{ student.username }}）
            </option>
          </select>
          <button :disabled="!studentToAdd" @click="addStudent">加入本组</button>
        </div>

        <div v-for="student in students" :key="student.id" class="member-row">
          <div><strong>{{ student.name }}</strong><span>{{ student.username }}</span></div>
          <button class="danger" @click="removeStudent(student)">移出组</button>
        </div>
        <p v-if="students.length === 0" class="empty">该组暂无学生</p>
      </div>
      <p v-else class="empty detail-empty">请选择一个出勤组</p>
    </div>
  </section>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import api from '../../api'
import { useConfirm } from '../../composables/useConfirm'

const confirm = useConfirm()
const groups = ref([])
const selectedGroup = ref(null)
const groupName = ref('')
const students = ref([])
const unassigned = ref([])
const studentToAdd = ref('')
const users = ref([])
const teacherToCreate = ref('')
const newGroupName = ref('')

const availableTeachers = computed(() => {
  const assignedTeacherIds = new Set(groups.value.map(group => group.teacher_id))
  return users.value.filter(user => user.role === 'teacher' && !assignedTeacherIds.has(user.id))
})

async function loadGroups() {
  const [groupsRes, usersRes] = await Promise.all([
    api.get('/api/admin/groups'),
    api.get('/api/admin/users'),
  ])
  groups.value = groupsRes.data
  users.value = usersRes.data
  if (selectedGroup.value) {
    selectedGroup.value = groups.value.find(group => group.id === selectedGroup.value.id) || null
  }
}

async function createGroup() {
  await api.post('/api/admin/groups', {
    name: newGroupName.value,
    teacher_id: Number(teacherToCreate.value),
  })
  teacherToCreate.value = ''
  newGroupName.value = ''
  await loadGroups()
}

async function loadUnassigned() {
  const res = await api.get('/api/admin/unassigned-students')
  unassigned.value = res.data
}

async function selectGroup(group) {
  selectedGroup.value = group
  groupName.value = group.name
  const res = await api.get(`/api/admin/groups/${group.id}/students`)
  students.value = res.data
  await loadUnassigned()
}

async function saveGroupName() {
  if (!groupName.value) return
  await api.put(`/api/admin/groups/${selectedGroup.value.id}`, { name: groupName.value })
  await loadGroups()
}

async function addStudent() {
  await api.post(`/api/admin/groups/${selectedGroup.value.id}/students`, { student_id: Number(studentToAdd.value) })
  studentToAdd.value = ''
  await loadGroups()
  await selectGroup(selectedGroup.value)
}

async function removeStudent(student) {
  if (!await confirm(`确认将 ${student.name} 移出该组？账号和历史出勤会保留。`, { type: 'warning' })) return
  await api.delete(`/api/admin/groups/${selectedGroup.value.id}/students/${student.id}`)
  await loadGroups()
  await selectGroup(selectedGroup.value)
}

async function deleteGroup() {
  if (!await confirm(`确认删除“${selectedGroup.value.name}”？组内学生账号和历史出勤会保留。`, { type: 'danger' })) return
  await api.delete(`/api/admin/groups/${selectedGroup.value.id}`)
  selectedGroup.value = null
  students.value = []
  await loadGroups()
}

onMounted(loadGroups)
</script>

<style scoped>
.hint { padding: 0.75rem; background: var(--primary-light); color: var(--primary-dark); border-radius: var(--radius-sm); font-size: 0.85rem; }
.create-row { display: flex; gap: 0.5rem; margin: 1rem 0; }
.create-row select, .create-row input { min-width: 0; flex: 1; padding: 0.55rem; border: 1px solid var(--border); border-radius: var(--radius-sm); }
.create-row button { padding: 0.55rem 0.75rem; border: 1px solid var(--success); border-radius: var(--radius-sm); background: var(--success-light); color: var(--success-dark); cursor: pointer; }
.layout { display: grid; grid-template-columns: minmax(180px, 0.8fr) minmax(280px, 1.5fr); gap: 1rem; }
.group-list { display: flex; flex-direction: column; gap: 0.5rem; }
.group-list button { padding: 0.75rem; text-align: left; background: white; border: 1px solid var(--border); border-radius: var(--radius); cursor: pointer; }
.group-list button.active { border-color: var(--primary); background: var(--primary-light); }
.group-list strong, .group-list span, .member-row strong, .member-row span { display: block; }
.group-list span, .member-row span { margin-top: 0.2rem; color: var(--text-muted); font-size: 0.75rem; }
.group-detail { padding: 1rem; background: white; border: 1px solid var(--border); border-radius: var(--radius); }
.rename-row, .add-row { display: flex; gap: 0.5rem; margin-bottom: 1rem; }
.rename-row input, .add-row select { min-width: 0; flex: 1; padding: 0.55rem; border: 1px solid var(--border); border-radius: var(--radius-sm); }
.rename-row button, .add-row button, .member-row button { padding: 0.45rem 0.7rem; border: 1px solid var(--primary); border-radius: var(--radius-sm); background: var(--primary-light); color: var(--primary-dark); cursor: pointer; }
.member-row { display: flex; justify-content: space-between; align-items: center; padding: 0.65rem 0; border-top: 1px solid var(--border); }
.danger { color: var(--error) !important; border-color: var(--error) !important; background: white !important; }
.empty { text-align: center; color: var(--text-muted); padding: 1rem; }
.detail-empty { align-self: center; }
@media (max-width: 640px) { .layout { grid-template-columns: 1fr; } .rename-row, .create-row { flex-wrap: wrap; } .create-row > * { flex-basis: 100%; } }
</style>
