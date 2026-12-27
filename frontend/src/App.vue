<template>
  <router-view v-if="isPlain" />
  <el-container v-else class="layout">
    <el-aside v-if="!compact" width="220px" class="aside">
      <div class="brand">材料审核平台</div>
      <AppMenu :role="role" />
    </el-aside>
    <el-container direction="vertical">
      <el-header class="header">
        <template v-if="compact">
          <button class="menu-toggle" aria-label="打开导航菜单" :aria-expanded="menuOpen" @click="menuOpen = true">
            <el-icon :size="23"><Expand /></el-icon>
          </button>
          <strong>材料审核平台</strong>
          <el-button v-if="listPath" link @click="router.push(listPath)">返回列表</el-button>
          <span v-else class="role-tag" :class="'role-' + role">{{ roleLabel }}</span>
          <el-drawer v-model="menuOpen" direction="ltr" size="min(72vw, 252px)" class="navigation" title="材料审核平台">
            <div class="profile">
              <span class="role-tag" :class="'role-' + role">{{ roleLabel }}</span>
              <div class="account-name">{{ user?.real_name || user?.username }}</div>
            </div>
            <AppMenu :role="role" @select="menuOpen = false" />
            <div class="account-actions">
              <el-button text @click="router.push('/change-password')">修改密码</el-button>
              <el-button text @click="onLogout">退出登录</el-button>
            </div>
          </el-drawer>
        </template>
        <div v-else class="user-info">
          <span class="role-tag" :class="'role-' + role">{{ roleLabel }}</span>
          <span class="account-name">{{ user?.real_name || user?.username }}</span>
          <el-button link type="primary" @click="router.push('/change-password')">修改密码</el-button>
          <el-button link type="primary" @click="onLogout">退出登录</el-button>
        </div>
      </el-header>
      <el-main class="main" ref="main">
        <el-alert v-if="role === 'super_admin' && mailBanner" type="error" :closable="false" show-icon class="mail-banner">
          <template #title>
            系统邮件服务异常，部分通知发送失败，请检查邮件服务器配置并查看邮件日志。
            <el-button size="small" type="danger" @click="dismissBanner">已处理</el-button>
          </template>
        </el-alert>
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessageBox } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { Expand } from '@element-plus/icons-vue'
import AppMenu from '@/components/AppMenu.vue'
import { compact } from '@/utils/responsive'
import http from '@/api'

const auth = useAuthStore()
const router = useRouter()

const role = computed(() => auth.role)
const user = computed(() => auth.user)
const isPlain = computed(() => ['/login', '/change-password'].includes(router.currentRoute.value.path))

const main = ref<{ $el: HTMLElement }>()
const menuOpen = ref(false)
const listPath = computed(() => {
  const route = router.currentRoute.value
  if (!route.params.id) return ''
  return role.value === 'super_admin' ? '/super/submissions' : '/' + role.value
})

watch(() => router.currentRoute.value.path, () => {
  menuOpen.value = false
  main.value?.$el.scrollTo(0, 0)
}, { flush: 'post' })
watch(compact, () => { menuOpen.value = false })

const roleLabel = computed(() => {
  const map: Record<string, string> = {
    team: '提交人',
    staff: '审核员',
    admin: '管理员',
    super_admin: '超级管理员',
  }
  return map[role.value] || role.value
})

const mailBanner = ref(false)

async function loadBanner() {
  if (role.value !== 'super_admin') return
  try {
    const { data } = await http.get('/super/dashboard')
    mailBanner.value = !!data.mail_banner
  } catch { /* ignore */ }
}

async function dismissBanner() {
  await http.post('/super/emails/banner/dismiss')
  mailBanner.value = false
}

watch(() => auth.user, current => {
  mailBanner.value = false
  if (current && !current.need_password_change) void loadBanner()
}, { immediate: true })

async function onLogout() {
  const ok = await ElMessageBox.confirm('确认退出登录吗？', '提示', { type: 'warning' })
    .then(() => true, () => false)
  if (!ok) return
  await auth.logout()
  await router.replace('/login')
}
</script>

<style scoped>
.layout {
  height: 100vh;
  height: 100dvh;
}
.aside {
  background: #001529;
}
.brand {
  color: #fff;
  font-weight: 700;
  text-align: center;
  padding: 18px 0;
  font-size: 16px;
}
.header {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  border-bottom: 1px solid #eee;
  background: #fff;
  min-height: 56px;
  height: auto;
  padding: 0 16px;
}
.mail-banner {
  margin-bottom: 12px;
}
.account-name {
  min-width: 0;
  overflow-wrap: anywhere;
  line-height: 1.5;
  padding: 6px 0;
}
.user-info .account-name { max-width: 50vw; }
.user-info {
  min-width: 0;
  display: flex;
  align-items: center;
  gap: 12px;
}
.role-tag {
  padding: 2px 10px;
  border-radius: 10px;
  font-size: 12px;
  color: #fff;
}
.role-team { background: #67c23a; }
.role-staff { background: #409eff; }
.role-admin { background: #e6a23c; }
.role-super_admin { background: #f56c6c; }
.main {
  background: #f5f7fa;
}
@media (max-width: 1000px) {
  .header {
    padding: env(safe-area-inset-top) max(14px, env(safe-area-inset-right)) 0 max(4px, env(safe-area-inset-left));
    height: calc(52px + env(safe-area-inset-top));
    justify-content: flex-start;
    background: #001529;
    color: white;
    gap: 6px;
  }
  .menu-toggle {
    display: grid;
    place-items: center;
    border: none;
    background: transparent;
    color: inherit;
    width: 44px;
    height: 44px;
  }
  .header { min-height: 0; }
  .header > strong { margin-right: auto; }
  .header .role-team { background: #29743d; }
  .header .role-staff { background: #1764b1; }
  .header .role-admin { background: #995a06; }
  .header .role-super_admin { background: #b73b47; }
  .header > .el-button { color: white; }
  .main {
    padding: 12px max(12px, env(safe-area-inset-right)) max(24px, env(safe-area-inset-bottom)) max(12px, env(safe-area-inset-left));
  }
  .profile {
    overflow-wrap: anywhere;
    padding: 10px 20px 16px;
    line-height: 1.8;
  }
  .account-actions {
    display: grid;
    padding: 8px 0;
    border-top: 1px solid #ffffff26;
  }
  .account-actions .el-button {
    margin: 0;
    padding: 0 20px;
    justify-content: flex-start;
    color: white;
  }
  .account-actions .el-button:hover { background: #123351; }
}
</style>
