<template>
  <el-card>
    <template #header><b>操作审计日志</b></template>
    <div class="filters">
      <el-select v-model="operation" placeholder="全部操作" clearable @change="load(false)">
        <el-option v-for="(label, value) in operations" :key="value" :label="label" :value="value" />
      </el-select>
      <el-input v-model="actor" clearable inputmode="numeric" placeholder="操作人 ID"
        @keyup.enter="load(false)" @clear="load(false)" />
      <el-button type="primary" @click="load(false)">查询</el-button>
    </div>
    <RecordTable :data="list" v-loading="loading" title-key="operation_type" badge="outcome"
      :columns="[
        { prop: 'id', label: '#ID', width: 70 },
        { prop: 'created_at', label: '操作时间', width: 170 },
        { prop: 'operator_name', label: '操作人', minWidth: 132 },
        { prop: 'operation_type', label: '操作类型', width: 148 },
        { prop: 'outcome', label: '结果', width: 95 },
        { prop: 'target_submission_id', label: '工单', width: 80 },
        { prop: 'target_user_id', label: '目标用户', width: 90 },
        { prop: 'remark', label: '备注', minWidth: 200, showOverflowTooltip: true },
        { prop: 'ip_address', label: 'IP', width: 130 },
      ]">
      <template #created_at="{ row }">{{ formatTime(row.created_at) }}</template>
      <template #operation_type="{ row }">{{ operations[row.operation_type] || row.operation_type }}</template>
      <template #operator_name="{ row }">
        {{ row.operator_name || (row.operator_id ? '历史账号' : '系统任务') }}
        <span v-if="row.operator_id">#{{ row.operator_id }}</span>
        <div v-if="roles[row.operator_role]" class="role">{{ roles[row.operator_role] }}</div>
      </template>
      <template #outcome="{ row }">
        <el-tag :type="row.outcome === 'success' ? 'success' : row.outcome === 'partial' ? 'warning' : row.outcome ? 'danger' : 'info'">
          {{ outcomes[row.outcome] || '历史记录' }}
        </el-tag>
      </template>
    </RecordTable>
    <el-button v-if="hasMore" class="more" :loading="loading" @click="load(true)">加载更早记录</el-button>
  </el-card>
</template>

<script setup lang="ts">
import RecordTable from '@/components/RecordTable.vue'
import { onMounted, ref } from 'vue'
import http from '@/api'
import { formatTime } from '@/utils/format'

const list = ref<any[]>([])
const loading = ref(false)

const operations: Record<string, string> = {
  LOGIN: '登录', LOGIN_FAILED: '登录失败', LOGOUT: '退出登录', CHANGE_PASSWORD: '自主改密',
  VERIFY_FAILED: '二次确认失败', CREATE_USER: '创建账号', UPDATE_USER: '编辑账号',
  DELETE_USER: '停用账号', MANUAL_UNLOCK: '手动解锁', RESET_PWD: '重置密码',
  EXPORT_ACCOUNTS: '导出全部信息', EXPORT_PROGRESS: '导出团队进度', IMPORT_USERS: '批量导入用户',
  EXPORT_MATERIALS: '批量下载材料', DOWNLOAD_FILE: '下载单个附件',
  RESEND_EMAIL: '手动重发邮件', DISMISS_MAIL_ALERT: '确认邮件告警', CONFIG_UPDATE: '修改系统配置',
  SUBMIT: '提交材料', WITHDRAW: '撤回材料', FIRST_REVIEW: '初审', WITHDRAW_REVIEW: '撤回初审',
  FINAL_REVIEW: '终审', RETURN_PASSED: '打回已通过材料', INTERVENE: '干预工单',
  FORCE_PASS: '强制通过', FORCE_REJECT: '强制驳回', REASSIGN_FROM_INTERVENTION: '重新派发',
  FORCE_SUPPLEMENT_FIRST_REVIEW: '补充初审', TIMEOUT_CYCLE_ALERT: '超时循环告警',
  ADMIN_INTERVENTION_TRIGGERED: '触发超管介入',
}
const roles: Record<string, string> = { super_admin: '超管', admin: '管理员', staff: '审核员', team: '提交人' }
const outcomes: Record<string, string> = { success: '成功', failed: '失败', partial: '部分完成', denied: '未通过' }
const operation = ref('')
const actor = ref('')
const hasMore = ref(false)
let request = 0

async function load(append = false) {
  const current = ++request
  loading.value = true
  try {
    const { data } = await http.get('/super/audit-logs', {
      params: {
        operation: operation.value || undefined,
        operator_id: actor.value.trim() || undefined,
        before_id: append ? list.value[list.value.length - 1]?.id : undefined,
      },
    })
    if (current !== request) return
    list.value = append ? list.value.concat(data) : data
    hasMore.value = data.length === 200
  } finally {
    if (current === request) loading.value = false
  }
}

onMounted(() => load())
</script>

<style scoped>
.filters { display: grid; grid-template-columns: 200px 160px auto; gap: 8px; margin-bottom: 16px; justify-content: start; }
.role { color: var(--el-text-color-secondary); font-size: 12px; }
.more { margin-top: 16px; width: 100%; }
@media (max-width: 600px) {
  .filters { grid-template-columns: minmax(0, 1fr) auto; }
  .filters .el-select { grid-column: 1 / -1; }
}
</style>
