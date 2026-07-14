import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/auth'

const routes = [
  { path: '/login', name: 'Login', component: () => import('../views/Login.vue'), meta: { title: '登录' } },
  { path: '/', name: 'SeatOverview', component: () => import('../views/SeatOverview.vue'), meta: { requiresAuth: true, title: '座位' } },
  { path: '/checkin', name: 'CheckIn', component: () => import('../views/CheckIn.vue'), meta: { requiresAuth: true, title: '签到' } },
  { path: '/attendance', name: 'MyAttendance', component: () => import('../views/MyAttendance.vue'), meta: { requiresAuth: true, title: '我的出勤' } },
  { path: '/leaderboard', name: 'Leaderboard', component: () => import('../views/Leaderboard.vue'), meta: { requiresAuth: true, title: '排行榜' } },
  { path: '/admin', name: 'Admin', component: () => import('../views/Admin.vue'), meta: { requiresAuth: true, requiresAdmin: true, title: '管理后台' } },
  { path: '/teacher', name: 'Teacher', component: () => import('../views/Teacher.vue'), meta: { requiresAuth: true, requiresTeacher: true, title: '分组管理' } },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  document.title = to.meta.title || '实验室座位系统'
  const token = localStorage.getItem('token')
  if (to.meta.requiresAuth && !token) {
    localStorage.setItem('redirectAfterLogin', to.fullPath)
    return '/login'
  }

  if (token) {
    const auth = useAuthStore()
    if (!auth.user) {
      try {
        await auth.fetchUser()
      } catch {
        return '/login'
      }
    }
    if (to.meta.requiresAdmin && !auth.isAdmin) return '/'
    if (to.meta.requiresTeacher && !auth.isTeacher) return auth.isAdmin ? '/admin' : '/'
  }

  return true
})

export default router
