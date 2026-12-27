<template>
  <div>
    <el-card class="mb" v-loading="loading">
      <template #header><b>后台概览</b></template>
      <el-alert
        v-if="!smtpConfigured"
        class="mb"
        type="warning"
        :closable="false"
        title="邮件服务未配置"
        description="系统当前未配置 SMTP 邮箱，所有通知邮件（任务指派/审核结果/告警）将发送失败。请在服务器环境变量中配置 SMTP_HOST、SMTP_PORT、SMTP_USER、SMTP_PASSWORD、MAIL_FROM 后重启服务。"
      />
      <div class="status-grid">
        <router-link v-for="(label, status) in submissionStatusLabels" :key="status"
          :to="{ path: '/super/submissions', query: { status } }"
          class="status-card" :class="'status-' + status">
          <span>{{ label }} <el-icon><ArrowRight /></el-icon></span>
          <strong>{{ statusCounts[status] ?? 0 }}</strong>
        </router-link>
      </div>
    </el-card>

    <el-card>
      <template #header>
        <b class="red">待超管介入工单（红色告警）</b>
      </template>
      <RecordTable :data="pendingIntervention" empty-text="暂无待超管介入工单" title-key="team_name"
        :columns="[
          { prop: 'id', label: '工单 #ID', width: 90 },
          { prop: 'team_name', label: '提交团队' },
          { prop: 'submit_round', label: '提交序号', width: 110 },
          { prop: 'reason', label: '挂起原因', width: 240 },
          { prop: 'reassign_history_names', label: '派发历史' },
          { prop: 'actions', label: '操作', width: 140 },
        ]">
        <template #submit_round="{ row }">第 {{ row.submit_round }} 次提交</template>
        <template #reason="{ row }">
          <span v-if="row.total_reassign_count >= 5">全局重分配耗尽（{{ row.total_reassign_count }}次）</span>
          <span v-else-if="row.cycle_count >= 3">同人循环（{{ row.cycle_count }}次）</span>
          <span v-else>交替循环/管理员不足</span>
        </template>
        <template #reassign_history_names="{ row }">{{ row.reassign_history_names.join(' → ') }}</template>
        <template #actions="{ row }">
          <el-button type="danger" size="small" @click="$router.push(`/super/submissions/${row.id}`)">人工干预</el-button>
        </template>
      </RecordTable>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import RecordTable from '@/components/RecordTable.vue'
import { onMounted, ref } from 'vue'
import { ArrowRight } from '@element-plus/icons-vue'
import { submissionStatusLabels } from '@/utils/format'
import http from '@/api'

const loading = ref(false)
const pendingIntervention = ref<any[]>([])
const statusCounts = ref<Record<string, number>>({})
const smtpConfigured = ref(true)

async function load() {
  loading.value = true
  try {
    const { data } = await http.get('/super/dashboard')
    pendingIntervention.value = data.pending_intervention
    statusCounts.value = data.status_counts || {}
    smtpConfigured.value = data.smtp_configured
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.status-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
}
.status-card {
  --accent: #2563a6;
  background: #f5f8fd;
  padding: 14px 18px;
  border-radius: 8px;
  color: #475569;
  text-decoration: none;
  border: 1px solid transparent;
}
.status-card:hover, .status-card:focus-visible { border-color: var(--accent); }
.status-card span { display: flex; align-items: center; justify-content: space-between; font-size: 14px; }
.status-card strong { display: block; margin-top: 6px; font-size: 24px; color: var(--accent); }
.status-passed { --accent: #16724d; background: #edf8f2; }
.status-rejected, .status-pending_admin_intervention { --accent: #b93136; background: #fff2f1; }
.status-returned { --accent: #935611; background: #fff7e8; }
.status-withdrawn { --accent: #536173; background: #f3f4f6; }
@media (max-width: 650px) {
  .status-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .status-card { padding: 10px; }
}
.red {
  color: #f56c6c;
}
.mb {
  margin-bottom: 16px;
}
</style>
