<template>
  <div class="login-container">
    <div class="login-card">
      <img :src="'/api/logo'" alt="Logo" class="login-logo" @error="$event.target.style.display='none'" />
      <h2>QFNUACM实验室出勤系统</h2>
      <form @submit.prevent="handleLogin">
        <div class="form-group">
          <label>用户名</label>
          <input v-model="username" type="text" required placeholder="请输入用户名" />
        </div>
        <div class="form-group">
          <label>密码</label>
          <input v-model="password" type="password" required placeholder="请输入密码" />
        </div>
        <div class="form-group remember">
          <label class="checkbox-label">
            <input v-model="rememberMe" type="checkbox" />
            <span>7 天内免登录</span>
          </label>
        </div>
        <p v-if="error" class="error">{{ error }}</p>
        <button type="submit" :disabled="loading">
          {{ loading ? '登录中...' : '登录' }}
        </button>
      </form>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const router = useRouter()
const auth = useAuthStore()

const username = ref('')
const password = ref('')
const rememberMe = ref(false)
const error = ref('')
const loading = ref(false)

async function handleLogin() {
  loading.value = true
  error.value = ''
  try {
    await auth.login(username.value, password.value, rememberMe.value)
    const redirect = localStorage.getItem('redirectAfterLogin') || '/'
    localStorage.removeItem('redirectAfterLogin')
    router.push(redirect)
  } catch (e) {
    error.value = e.response?.data?.detail || '登录失败'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-container {
  display: flex;
  justify-content: center;
  align-items: center;
  min-height: 100vh;
  background: var(--bg);
}

.login-card {
  background: white;
  padding: 2rem;
  border-radius: var(--radius);
  box-shadow: var(--shadow-lg);
  width: 100%;
  max-width: 360px;
  transition: box-shadow var(--transition-slow);
}

.login-card:hover {
  box-shadow: var(--shadow-xl);
}

h2 {
  text-align: center;
  margin-bottom: 1.5rem;
  color: var(--text);
}

.login-logo {
  display: block;
  max-width: 120px;
  max-height: 80px;
  margin: 0 auto 1rem;
  object-fit: contain;
}

.form-group {
  margin-bottom: 1rem;
}

label {
  display: block;
  margin-bottom: 0.25rem;
  font-size: 0.875rem;
  color: var(--text-secondary);
}

input {
  width: 100%;
  padding: 0.75rem;
  border: 1px solid var(--border);
  border-radius: var(--radius-sm);
  font-size: 1rem;
  box-sizing: border-box;
  transition: all var(--transition-normal);
}

input:focus {
  outline: none;
  border-color: var(--primary);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

button {
  width: 100%;
  padding: 0.75rem;
  background: var(--gradient);
  color: white;
  border: none;
  border-radius: var(--radius-sm);
  font-size: 1rem;
  cursor: pointer;
  margin-top: 0.5rem;
  transition: all var(--transition-normal);
}

button:hover {
  opacity: 0.9;
  transform: scale(0.98);
}

button:disabled {
  background: var(--border);
  cursor: not-allowed;
  transform: none;
}

.error {
  color: var(--error);
  font-size: 0.875rem;
  text-align: center;
}

.remember {
  margin-bottom: 0.5rem;
}

.checkbox-label {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  cursor: pointer;
  font-size: 0.875rem;
  color: var(--text-secondary);
}

.checkbox-label input[type="checkbox"] {
  width: 16px;
  height: 16px;
  accent-color: var(--primary);
}
</style>
