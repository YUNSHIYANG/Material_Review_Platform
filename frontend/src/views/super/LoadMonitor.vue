<template>
  <el-card>
    <template #header><b>负载监控面板（审核员与管理员）</b></template>
    <RecordTable :data="list" v-loading="loading" title-key="real_name" badge="role"
      :columns="[
        { prop: 'real_name', label: '姓名', width: 150 },
        { prop: 'role', label: '角色', width: 90 },
        { prop: 'current_pending_count', label: '当前待办', width: 160 },
        { prop: 'total_completed_count', label: '累计完成', width: 160 },
        { prop: 'timeout_count', label: '超时权重', width: 100 },
        { prop: 'system_forced_penalty', label: '强制惩罚因子', width: 120 },
      ]">
      <template #role="{ row }">
        <el-tag :type="row.role === 'admin' ? 'warning' : 'primary'" size="small">
          {{ row.role === 'admin' ? '管理员' : '审核员' }}
        </el-tag>
      </template>
      <template #current_pending_count="{ row }">
        <div class="bar-row">
          <div class="bar" :style="{ width: barWidth(row.current_pending_count, 'pending'), background: '#409eff' }"></div>
          <span class="bar-val">{{ row.current_pending_count }}</span>
        </div>
      </template>
      <template #total_completed_count="{ row }">
        <div class="bar-row">
          <div class="bar" :style="{ width: barWidth(row.total_completed_count, 'completed'), background: '#67c23a' }"></div>
          <span class="bar-val">{{ row.total_completed_count }}</span>
        </div>
      </template>
    </RecordTable>
    <p class="tip">负载不均衡时可结合工单管理主动干预。</p>
  </el-card>
</template>

<script setup lang="ts">
import RecordTable from '@/components/RecordTable.vue'
import { onMounted, ref } from 'vue'
import http from '@/api'

const list = ref<any[]>([])
const loading = ref(false)

function barWidth(value: number, kind: 'pending' | 'completed'): string {
  const max = kind === 'pending' ? 10 : 30
  return `${Math.min(100, (value / max) * 100)}%`
}

async function load() {
  loading.value = true
  try {
    const { data } = await http.get('/super/load')
    list.value = data
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.bar-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.bar {
  height: 14px;
  border-radius: 4px;
  max-width: 180px;
}
.bar-val {
  font-size: 13px;
}
.tip {
  color: #909399;
  font-size: 12px;
  margin-top: 12px;
}
</style>
