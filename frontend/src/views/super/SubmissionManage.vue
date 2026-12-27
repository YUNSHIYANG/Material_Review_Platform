<template>
  <el-card>
    <template #header>
      <div class="head">
        <b>全部工单管理</b>
        <div class="tools">
          <el-input v-model="keyword" size="small" placeholder="搜索团队名 / #ID" clearable style="width: 200px" />
          <el-select v-model="statusFilter" size="small" clearable placeholder="状态" style="width: 160px">
            <el-option v-for="(label, value) in submissionStatusLabels" :key="value" :label="label" :value="value" />
          </el-select>
          <el-select v-model="downloadStatus" size="small" style="width: 160px" placeholder="下载筛选">
            <el-option label="全部阶段材料" value="" />
            <el-option label="仅已通过材料" value="passed" />
          </el-select>
          <el-button size="small" type="primary" :loading="downloading" @click="downloadAll">下载全部材料(zip)</el-button>
          <el-button size="small" @click="load">刷新</el-button>
        </div>
      </div>
    </template>

    <RecordTable :data="filteredList" v-loading="loading" title-key="team_name" badge="status"
      :columns="[
        { prop: 'id', label: '#ID', width: 70, sortable: 'custom' },
        { prop: 'team_name', label: '提交团队', sortable: 'custom' },
        { prop: 'submit_round', label: '提交序号', width: 110, sortable: 'custom' },
        { prop: 'status', label: '状态', width: 110, sortable: 'custom' },
        { prop: 'created_at', label: '提交时间', sortable: 'custom' },
        { prop: 'total_reassign_count', label: '重分配', width: 80 },
        { prop: 'actions', label: '操作', width: 130 },
      ]">
      <template #submit_round="{ row }">第 {{ row.submit_round }} 次提交</template>
      <template #status="{ row }">
        <el-tag :type="statusTagType(row.status)">{{ submissionStatusLabels[row.status] || row.status }}</el-tag>
      </template>
      <template #created_at="{ row }">{{ formatTime(row.created_at) }}</template>
      <template #total_reassign_count="{ row }">{{ row.total_reassign_count }}次</template>
      <template #actions="{ row }">
        <el-button link type="primary" @click="$router.push(`/super/submissions/${row.id}`)">查看/干预</el-button>
      </template>
    </RecordTable>
  </el-card>
</template>

<script setup lang="ts">
import RecordTable from '@/components/RecordTable.vue'
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { confirmExport } from '@/utils/confirmExport'
import http from '@/api'
import { formatTime, statusTagType, submissionStatusLabels } from '@/utils/format'

const list = ref<any[]>([])
const loading = ref(false)
const route = useRoute()
const router = useRouter()
const statusFilter = computed({
  get() {
    const status = route.query.status
    return typeof status === 'string' && Object.keys(submissionStatusLabels).includes(status) ? status : ''
  },
  set(status: string) {
    router.replace({ query: { ...route.query, status: status || undefined } })
  },
})
const keyword = ref('')

const filteredList = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return list.value
  return list.value.filter((r: any) =>
    String(r.team_name || '').toLowerCase().includes(kw) || String(r.id).includes(kw),
  )
})

const downloadStatus = ref('')
const downloading = ref(false)

async function load() {
  loading.value = true
  try {
    const { data } = await http.get('/super/submissions', {
      params: { status: statusFilter.value || undefined },
    })
    list.value = data
  } finally {
    loading.value = false
  }
}

async function downloadAll() {
  const label = downloadStatus.value ? '仅已通过材料' : '全部阶段材料'
  if (downloading.value) return
  downloading.value = true
  try {
    const password = await confirmExport('批量下载材料', '将打包' + label + '，每队仅取该范围内最新一份。')
    if (password === null) return
    const resp = await http.post('/super/submissions/download', { password }, {
      params: { status: downloadStatus.value || undefined },
      responseType: 'blob',
    })
    const url = URL.createObjectURL(resp.data)
    const a = document.createElement('a')
    a.href = url
    a.download = `materials_${new Date().toISOString().slice(0, 19).replace(/[-:T]/g, '')}.zip`
    a.click()
    URL.revokeObjectURL(url)
    ElMessage.success('打包下载已开始')
  } finally {
    downloading.value = false
  }
}

watch(statusFilter, load, { immediate: true })
</script>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}
.tools {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.tools .el-button + .el-button {
  margin-left: 0;
}
</style>
