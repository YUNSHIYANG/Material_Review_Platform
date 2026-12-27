<template>
  <el-card v-loading="loading">
    <template #header><b>系统配置</b></template>
    <el-skeleton v-if="loading" :rows="6" />
    <el-result v-else-if="loadFailed" icon="warning" title="无法读取系统配置">
      <template #extra><el-button @click="load">重新加载</el-button></template>
    </el-result>
    <el-form v-else :model="form" label-width="220px" style="max-width: 640px" :disabled="saving">
      <el-divider content-position="left">材料提交与初审</el-divider>
      <el-form-item label="单个附件大小上限（MB）">
        <el-input-number v-model="form.max_file_size_mb" :min="1" :max="2048" :precision="0" />
        <span class="range">1–2048 MB</span>
        <div class="hint">保存后对新上传的附件生效，已上传的文件不受影响。</div>
      </el-form-item>
      <el-form-item label="每份材料初审人数">
        <el-input-number v-model="form.first_review_count" :min="1" :max="20" :precision="0" />
        <span class="range">1–20 人</span>
        <div class="hint">仅影响新派发的初审。排除本团队成员后，如人数不足，工单将跳过初审，转交管理员。</div>
      </el-form-item>
      <el-divider content-position="left">时限与派发</el-divider>
      <el-form-item label="超时时长（小时）">
        <el-input-number v-model="form.timeout_hours" :min="1" :max="720" />
        <div class="hint">已派发任务的截止时间保持不变。</div>
      </el-form-item>
      <el-form-item label="同人循环挂起阈值（次）">
        <el-input-number v-model="form.cycle_threshold" :min="1" :max="20" />
      </el-form-item>
      <el-form-item label="全局重分配挂起阈值（次）">
        <el-input-number v-model="form.global_reassign_threshold" :min="1" :max="50" />
      </el-form-item>
      <el-form-item label="分配候选倍数">
        <el-input-number v-model="form.assignment_pending_multiplier" :min="1" :max="10" :step="0.5" />
        <div class="hint">待办数 &lt; 平均待办数 × 分配候选倍数时，优先派发。</div>
      </el-form-item>
      <el-divider />
      <el-form-item label="二次确认密码">
        <el-input v-model="password" type="password" show-password placeholder="请输入您的登录密码" />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="saving" @click="save">保存配置</el-button>
      </el-form-item>
    </el-form>
  </el-card>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { ElMessage } from 'element-plus'
import http from '@/api'

const loading = ref(true)
const loadFailed = ref(false)
const saving = ref(false)
const password = ref('')
const form = reactive({
  max_file_size_mb: 50,
  first_review_count: 2,
  timeout_hours: 72,
  cycle_threshold: 3,
  global_reassign_threshold: 5,
  assignment_pending_multiplier: 2,
})

async function load() {
  loading.value = true
  try {
    const { data } = await http.get('/super/config')
    Object.assign(form, data)
    loadFailed.value = false
  } catch {
    loadFailed.value = true
  } finally {
    loading.value = false
  }
}

async function save() {
  if (Object.values(form).some(value => !Number.isFinite(value))) {
    ElMessage.warning('请填写所有配置项')
    return
  }
  if (!password.value) {
    ElMessage.warning('请输入您的登录密码')
    return
  }
  saving.value = true
  try {
    const { data } = await http.put('/super/config', { ...form, password: password.value })
    Object.assign(form, data.config)
    ElMessage.success('配置已更新')
    password.value = ''
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<style scoped>
.range {
  margin-left: 12px;
  color: var(--el-text-color-secondary);
  font-size: 13px;
}
.hint {
  width: 100%;
  margin-top: 5px;
  color: var(--el-text-color-regular);
  font-size: 13px;
  line-height: 1.6;
}
</style>
