<template>
  <el-card>
    <template #header>
      <div class="head">
        <b>终审待办（再审）</b>
        <div>
          排序：
          <el-radio-group v-model="sort" size="small" @change="load">
            <el-radio-button value="asc">最早优先</el-radio-button>
            <el-radio-button value="desc">最新优先</el-radio-button>
          </el-radio-group>
        </div>
      </div>
    </template>

    <RecordTable :data="list" v-loading="loading" title-key="team_name"
      :columns="[
        { prop: 'team_name', label: '提交团队' },
        { prop: 'submit_round', label: '提交序号', width: 110 },
        { prop: 'created_at', label: '提交时间' },
        { prop: 'first_review_marker', label: '初审状态', width: 170 },
        { prop: 'actions', label: '操作', width: 140 },
      ]">
      <template #submit_round="{ row }">第 {{ row.submit_round }} 次提交</template>
      <template #created_at="{ row }">{{ formatTime(row.created_at) }}</template>
      <template #first_review_marker="{ row }">
        <span>{{ reviewMarker(row.first_review_marker) }}</span>
        <el-tag v-if="row.urgent" type="danger" size="small" class="urgent-tag">即将超时</el-tag>
      </template>
      <template #actions="{ row }">
        <el-button link type="primary" @click="$router.push(`/admin/submissions/${row.submission_id}`)">去裁定</el-button>
      </template>
    </RecordTable>
  </el-card>
</template>

<script setup lang="ts">
import RecordTable from '@/components/RecordTable.vue'
import { onMounted, ref } from 'vue'
import http from '@/api'
import { formatTime } from '@/utils/format'

const list = ref<any[]>([])
const loading = ref(false)
const sort = ref('asc')

function reviewMarker(value?: string) {
  if (!value) return '-'
  return /^\d{4}-\d{2}-\d{2}T/.test(value) ? formatTime(value) : value
}

async function load() {
  loading.value = true
  try {
    const { data } = await http.get('/admin/todos', { params: { sort: sort.value } })
    list.value = data
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.urgent-tag {
  margin-left: 6px;
}
</style>
