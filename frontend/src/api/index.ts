import axios from 'axios'
import { ElMessage } from 'element-plus'
import router from '@/router'
import { useAuthStore } from '@/stores/auth'

const http = axios.create({
  baseURL: '/api',
  timeout: 120000,
  headers: { 'X-Requested-With': 'ReviewPlatform' },
})

http.interceptors.response.use(
  (resp) => resp,
  async (error) => {
    // 下载接口失败时错误正文也是 Blob，先还原服务端提示。
    if (error.response?.data instanceof Blob && error.response.data.type.includes('json')) {
      try { error.response.data = JSON.parse(await error.response.data.text()) } catch { /* 通用错误提示 */ }
    }
    const status = error.response?.status
    const detail = error.response?.data?.detail || '请求失败，请稍后重试'
    if (status === 401) {
      const auth = useAuthStore()
      auth.clearSession()
      if (error.config?.url === '/auth/me') return Promise.reject(error)
      router.push('/login')
      ElMessage.error('登录已失效，请重新登录')
    } else if (status === 403 && detail === 'NEED_PASSWORD_CHANGE') {
      router.push('/change-password')
    } else if (status !== 403 || detail !== 'NEED_PASSWORD_CHANGE') {
      ElMessage.error(typeof detail === 'string' ? detail : '请求失败')
    }
    return Promise.reject(error)
  },
)

export default http
