import axios from 'axios'
import router from '../router'

const api = axios.create()

api.interceptors.request.use(config => {
  const token = localStorage.getItem('token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  response => response,
  error => {
    if (error.response?.status === 401) {
      // 保存当前路径，登录后跳转回来
      const currentPath = router.currentRoute.value.fullPath
      if (currentPath !== '/login') {
        localStorage.setItem('redirectAfterLogin', currentPath)
      }
      localStorage.removeItem('token')
      router.push('/login')
    }
    return Promise.reject(error)
  }
)

export default api
