<template>
  <nav class="navbar">
    <div class="nav-brand">
      <img :src="'/api/logo'" alt="" class="nav-logo" @error="$event.target.style.display='none'" />
      QFNUACM实验室出勤系统
    </div>
    <button class="hamburger" @click="menuOpen = !menuOpen" :class="{ active: menuOpen }">
      <span></span><span></span><span></span>
    </button>
    <div class="nav-links" :class="{ open: menuOpen }">
      <router-link to="/" @click="menuOpen = false">座位</router-link>
      <router-link v-if="!auth.isTeacher" to="/attendance" @click="menuOpen = false">我的出勤</router-link>
      <router-link to="/leaderboard" @click="menuOpen = false">排行榜</router-link>
      <router-link v-if="auth.isTeacher" to="/teacher" @click="menuOpen = false">分组管理</router-link>
      <router-link v-if="auth.isAdmin" to="/admin" @click="menuOpen = false">管理</router-link>
    </div>
    <div class="nav-user">
      <span class="user-name">{{ auth.user?.name }}</span>
      <button @click="showPasswordModal = true">修改密码</button>
      <button @click="handleLogout">退出</button>
    </div>
  </nav>

  <!-- Change Password Modal -->
  <BaseModal v-model="showPasswordModal" title="修改密码">
    <div class="password-form">
      <input v-model="oldPassword" type="password" placeholder="当前密码" />
      <input v-model="newPassword" type="password" placeholder="新密码" />
      <input v-model="confirmPassword" type="password" placeholder="确认新密码" />
      <p v-if="passwordError" class="error">{{ passwordError }}</p>
      <p v-if="passwordSuccess" class="success">{{ passwordSuccess }}</p>
    </div>
    <template #actions>
      <button class="cancel" @click="showPasswordModal = false">取消</button>
      <button @click="handleChangePassword">保存</button>
    </template>
  </BaseModal>
</template>

<script setup>
import { ref } from 'vue'
import { useAuthStore } from '../stores/auth'
import { useRouter } from 'vue-router'
import BaseModal from './BaseModal.vue'
import api from '../api'

const auth = useAuthStore()
const router = useRouter()

const menuOpen = ref(false)
const showPasswordModal = ref(false)
const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const passwordError = ref('')
const passwordSuccess = ref('')

function handleLogout() {
  auth.logout()
  router.push('/login')
}

async function handleChangePassword() {
  passwordError.value = ''
  passwordSuccess.value = ''

  if (!oldPassword.value || !newPassword.value || !confirmPassword.value) {
    passwordError.value = '请填写所有字段'
    return
  }
  if (newPassword.value.length < 6) {
    passwordError.value = '新密码至少6位'
    return
  }
  if (newPassword.value !== confirmPassword.value) {
    passwordError.value = '两次密码不一致'
    return
  }

  try {
    await api.post('/api/auth/change-password', {
      old_password: oldPassword.value,
      new_password: newPassword.value,
    })
    passwordSuccess.value = '密码修改成功！'
    oldPassword.value = ''
    newPassword.value = ''
    confirmPassword.value = ''
    setTimeout(() => {
      showPasswordModal.value = false
      passwordSuccess.value = ''
    }, 1500)
  } catch (e) {
    passwordError.value = e.response?.data?.detail || '修改密码失败'
  }
}
</script>

<style scoped>
.navbar {
  display: flex;
  align-items: center;
  padding: 0.75rem 1.5rem;
  background: white;
  box-shadow: var(--shadow-md);
  gap: 1.5rem;
  flex-wrap: wrap;
}

.nav-brand {
  font-weight: bold;
  font-size: 1.125rem;
  display: flex;
  align-items: center;
  gap: 0.5rem;
  background: var(--gradient);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
  white-space: nowrap;
}

.nav-logo {
  height: 28px;
  width: auto;
  object-fit: contain;
}

.nav-links {
  display: flex;
  gap: 1rem;
  flex: 1;
}

.nav-links a {
  text-decoration: none;
  color: var(--text-secondary);
  font-size: 0.875rem;
  white-space: nowrap;
  position: relative;
  padding-bottom: 4px;
  transition: color var(--transition-fast);
}

.nav-links a:hover {
  color: var(--text);
}

.nav-links a.router-link-active {
  color: var(--primary);
  font-weight: bold;
}

.nav-links a.router-link-active::after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 0;
  right: 0;
  height: 2px;
  background: var(--gradient);
  border-radius: 1px;
}

.nav-user {
  display: flex;
  align-items: center;
  gap: 0.75rem;
  font-size: 0.875rem;
}

.user-name {
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.nav-user button {
  padding: 0.375rem 0.75rem;
  background: var(--bg);
  border: 1px solid var(--border);
  border-radius: 6px;
  cursor: pointer;
  font-size: 0.8rem;
  white-space: nowrap;
  transition: all var(--transition-normal);
}

.nav-user button:hover {
  background: var(--primary-light);
  border-color: var(--primary);
  color: var(--primary);
}

/* Hamburger button - hidden on desktop */
.hamburger {
  display: none;
  background: none;
  border: none;
  cursor: pointer;
  padding: 0.25rem;
  width: 28px;
  height: 24px;
  position: relative;
  flex-shrink: 0;
}

.hamburger span {
  display: block;
  width: 100%;
  height: 2px;
  background: var(--text);
  position: absolute;
  left: 0;
  transition: all 0.3s ease;
}

.hamburger span:nth-child(1) { top: 2px; }
.hamburger span:nth-child(2) { top: 11px; }
.hamburger span:nth-child(3) { top: 20px; }

.hamburger.active span:nth-child(1) {
  top: 11px;
  transform: rotate(45deg);
}

.hamburger.active span:nth-child(2) {
  opacity: 0;
}

.hamburger.active span:nth-child(3) {
  top: 11px;
  transform: rotate(-45deg);
}

/* Password form inside modal */
.password-form {
  display: flex;
  flex-direction: column;
  gap: 0.75rem;
}

.password-form input {
  padding: 0.75rem;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  font-size: 0.9rem;
  transition: all var(--transition-normal);
}

.password-form input:focus {
  outline: none;
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

.error {
  color: var(--error);
  font-size: 0.8rem;
  margin: 0;
}

.success {
  color: var(--success);
  font-size: 0.8rem;
  margin: 0;
}

/* Mobile responsive */
@media (max-width: 768px) {
  .navbar {
    padding: 0.75rem 1rem;
    gap: 0.75rem;
  }

  .hamburger {
    display: block;
    order: 1;
  }

  .nav-brand {
    order: 0;
    flex: 1;
  }

  .nav-links {
    display: none;
    width: 100%;
    flex-direction: column;
    gap: 0;
    order: 3;
    border-top: 1px solid var(--border);
    padding-top: 0.5rem;
  }

  .nav-links.open {
    display: flex;
  }

  .nav-links a {
    padding: 0.625rem 0.5rem;
    border-radius: var(--radius-sm);
  }

  .nav-links a:hover {
    background: var(--bg);
  }

  .nav-user {
    order: 2;
    gap: 0.5rem;
  }

  .user-name {
    display: none;
  }
}
</style>
