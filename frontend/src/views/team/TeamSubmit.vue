<template>
  <el-card>
    <template #header><b>提交审核材料</b></template>

    <el-alert v-if="rejectHint" type="warning" :closable="false" class="mb">
      检测到您此前提交的工单（#{{ rejectHint.id }}）未通过，管理员可在此次新提交中查看历史驳回记录。
    </el-alert>

    <el-form label-width="100px">
      <el-form-item label="材料附件" required>
        <el-upload drag ref="uploader" :show-file-list="!compact" :auto-upload="false" :limit="1" :on-change="onFileChange" :on-remove="onFileRemove"
          accept=".zip,.rar,.7z,.tar,.gz,.tgz" class="uploader">
          <div class="upload-hint">
            <el-icon size="40"><UploadFilled /></el-icon>
            <div><span v-if="!compact">将压缩包拖到此处，或 </span><em>点击选择文件</em></div>
            <div class="sub">支持 .zip / .rar / .7z / .tar.gz / .tgz 等<span v-if="limitMB">，单文件不超过 {{ limitMB }} MB</span></div>
          </div>
        </el-upload>
        <div v-if="selectedFile" class="file-name">已选择：{{ selectedFile.name }}
          <el-button v-if="compact" link type="danger" @click="clearFile">移除文件</el-button>
        </div>
        <div v-if="tooLarge" class="size-error">附件超过 {{ limitMB }} MB，请移除后重新选择。</div>
      </el-form-item>
      <el-form-item label="说明备注">
        <el-input v-model="remark" type="textarea" :rows="4" placeholder="可选，用于补充说明本次提交背景" />
      </el-form-item>
      <el-form-item>
        <el-button type="primary" :loading="submitting" @click="onSubmit">提交</el-button>
        <el-button @click="$router.push('/team')">返回</el-button>
      </el-form-item>
    </el-form>
  </el-card>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { compact } from '@/utils/responsive'
import type { UploadInstance } from 'element-plus'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import http from '@/api'

const router = useRouter()
const remark = ref('')
const uploader = ref<UploadInstance>()
const selectedFile = ref<File | null>(null)
const limitMB = ref<number>()
const tooLarge = computed(() => !!(selectedFile.value && limitMB.value &&
  selectedFile.value.size > limitMB.value * 1024 * 1024))

const submitting = ref(false)
const rejectHint = ref<{ id: number } | null>(null)

async function loadLimit() {
  const { data } = await http.get('/team/upload-config')
  limitMB.value = data.max_file_size_mb
}

function onFileChange(file: any) {
  selectedFile.value = file.raw
}
function onFileRemove() {
  selectedFile.value = null
}

function clearFile() {
  uploader.value?.clearFiles()
  onFileRemove()
}

async function onSubmit() {
  if (!selectedFile.value) {
    ElMessage.warning('请选择材料附件')
    return
  }
  submitting.value = true
  const fd = new FormData()
  fd.append('file', selectedFile.value)
  fd.append('remark', remark.value)
  try {
    await loadLimit()
    if (tooLarge.value) return
    await http.post('/team/submissions', fd)
    ElMessage.success('提交成功')
    router.push('/team')
  } catch (error: any) {
    // 请求错误由全局拦截器提示，上传期间限额变更时同步页面。
    if (error.response?.status === 413) await loadLimit()
  } finally {
    submitting.value = false
  }
}

onMounted(loadLimit)

onMounted(async () => {
  const { data } = await http.get('/team/submissions')
  // 最近一次提交为“未通过”时提示关联追溯
  if (data.length) {
    const last = data[0]
    if (last.status === 'rejected') rejectHint.value = { id: last.id }
  }
})
</script>

<style scoped>
.uploader {
  width: 100%;
}
.upload-hint {
  padding: 8px 0;
}
.sub {
  color: #999;
  font-size: 12px;
}
.size-error {
  width: 100%;
  color: var(--el-color-danger);
}
.file-name {
  color: #606266;
  margin-top: 8px;
}
.mb {
  margin-bottom: 16px;
}
</style>
