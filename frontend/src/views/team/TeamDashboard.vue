<template>
  <el-card>
    <template #header>
      <div class="head">
        <b>我的工单</b>
        <el-button type="primary" size="small" @click="$router.push('/team/submit')">提交材料</el-button>
      </div>
    </template>

    <RecordTable :data="list" v-loading="loading" title-key="submit_round" badge="status"
      :columns="[
        { prop: 'submit_round', label: '提交序号', width: 90 },
        { prop: 'created_at', label: '提交时间' },
        { prop: 'status', label: '状态', width: 120 },
        { prop: 'file_stored_name', label: '附件' },
        { prop: 'actions', label: '操作', width: 200 },
      ]">
      <template #submit_round="{ row }">第 {{ row.submit_round }} 次提交</template>
      <template #created_at="{ row }">{{ formatTime(row.created_at) }}</template>
      <template #status="{ row }">
        <el-tag :type="statusTagType(row.status)">{{ row.user_status }}</el-tag>
      </template>
      <template #file_stored_name="{ row }">
        <el-button link type="primary" @click="download(row.id, row.file_stored_name)">{{ row.file_stored_name }}</el-button>
      </template>
      <template #actions="{ row }">
        <el-button link type="primary" @click="$router.push(`/team/submissions/${row.id}`)">查看详情</el-button>
        <el-button v-if="row.can_withdraw" link type="danger" @click="onWithdraw(row)">撤回</el-button>
      </template>
    </RecordTable>
  </el-card>
</template>

<script setup lang="ts">
import RecordTable from '@/components/RecordTable.vue'
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import http from '@/api'
import { formatTime, statusTagType } from '@/utils/format'

const list = ref<any[]>([])
const loading = ref(false)

async function load() {
  loading.value = true
  try {
    const { data } = await http.get('/team/submissions')
    list.value = data
  } finally {
    loading.value = false
  }
}

async function download(id: number, name: string) {
  const resp = await http.get(`/files/${id}`, { responseType: 'blob' })
  const url = URL.createObjectURL(resp.data)
  const a = document.createElement('a')
  a.href = url
  a.download = name
  a.click()
  URL.revokeObjectURL(url)
}

async function onWithdraw(row: any) {
  const confirmed = await ElMessageBox.confirm(
    row.status === 'passed'
      ? '确认撤回本次提交吗？撤回后需重新提交材料并重走审核流程，原有审核意见将作废但会留档。'
      : '确认撤回本次提交吗？已完成的审核意见将作废但会留档。',
    '撤回确认',
    { type: 'warning', confirmButtonText: '确定', cancelButtonText: '取消' },
  ).then(() => true, () => false)
  if (!confirmed) return
  await http.post(`/team/submissions/${row.id}/withdraw`, { version: row.version })
  ElMessage.success('已撤回')
  load()
}

onMounted(load)
</script>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
</style>
