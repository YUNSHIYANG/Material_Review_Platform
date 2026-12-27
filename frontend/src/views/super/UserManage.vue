<template>
  <el-card>
    <template #header>
      <div class="head">
        <b>用户管理</b>
        <div class="user-tools">
          <el-radio-group v-model="roleFilter" size="small" @change="load">
            <el-radio-button value="">全部</el-radio-button>
            <el-radio-button value="team">提交人</el-radio-button>
            <el-radio-button value="staff">审核员</el-radio-button>
            <el-radio-button value="admin">管理员</el-radio-button>
            <el-radio-button value="super_admin">超管</el-radio-button>
          </el-radio-group>
          <el-button type="primary" size="small" @click="openCreate">新建用户</el-button>
          <el-button size="small" @click="downloadTemplate">下载导入模板</el-button>
          <el-upload :show-file-list="false" :http-request="doImport" accept=".xlsx">
            <el-button size="small" type="success">导入Excel</el-button>
          </el-upload>
          <el-button size="small" type="warning" @click="exportVisible = true">导出全部信息</el-button>
        </div>
      </div>
    </template>

    <RecordTable :key="roleFilter" :data="list" v-loading="loading" title-key="real_name" badge="role"
      :columns="[
        { prop: 'username', label: '用户名', width: 130, sortable: 'custom' },
        { prop: 'role', label: '角色', width: 100, sortable: 'custom' },
        { prop: 'real_name', label: '姓名/团队', minWidth: 125, sortable: 'custom' },
        ...(!roleFilter || roleFilter === 'team' ? [{ prop: 'submission_status', label: '提交状态', width: 142, sortable: 'custom' as const, filters: statusFilters }] : []),
        { prop: 'student_id', label: '学工号', width: 110, sortable: 'custom' },
        { prop: 'email', label: '邮箱', sortable: 'custom' },
        { prop: 'current_pending_count', label: '待办/完成', width: 110, sortable: 'custom' },
        { prop: 'locked_until', label: '锁定', width: 80 },
        { prop: 'actions', label: '操作', width: 260 },
      ]">
      <template #role="{ row }">{{ roleText(row.role) }}</template>
      <template #submission_status="{ row }">
        <el-tag v-if="row.role === 'team'" :type="statusTagType(row.submission_status)" size="small">
          {{ statusLabels[row.submission_status] || row.submission_status }}
        </el-tag>
        <span v-else>—</span>
      </template>
      <template #current_pending_count="{ row }">{{ row.current_pending_count }} / {{ row.total_completed_count }}</template>
      <template #locked_until="{ row }">
        <el-tag v-if="row.locked_until" type="danger" size="small">锁定中</el-tag>
      </template>
      <template #actions="{ row }">
        <el-button link type="primary" @click="openEdit(row)">编辑</el-button>
        <el-button v-if="row.locked_until" link type="warning" @click="unlock(row)">解锁</el-button>
        <el-button link type="danger" @click="resetPwd(row)">重置密码</el-button>
        <el-button link type="danger" @click="remove(row)">删除</el-button>
      </template>
    </RecordTable>

    <el-dialog v-model="exportVisible" title="导出 Excel" width="460px" :close-on-click-modal="false">
      <div class="export-options">
        <p>包含所有未删除的用户和团队进度。文件含成员资料和未改密账号的初始或重置密码，请妥善保管。</p>
        <el-button type="warning" :loading="exporting === 'all'" :disabled="!!exporting" @click="exportUsers('all')">
          导出全部信息
        </el-button>
        <p>只含所有团队的名称、提交状态、最新工单 ID、提交序号和时间，含未提交团队。</p>
        <el-button type="primary" :loading="exporting === 'progress'" :disabled="!!exporting" @click="exportUsers('progress')">
          仅导出团队进度
        </el-button>
        <small>两种导出均不受当前列表筛选条件限制。</small>
      </div>
    </el-dialog>

    <el-dialog v-model="dialogVisible" :title="editing ? '编辑用户' : '新建用户'" width="640px">
      <el-form :model="form" label-width="120px">
        <el-form-item label="用户名" required>
          <el-input v-model="form.username" :disabled="!!editing" />
        </el-form-item>
        <el-form-item label="角色" required>
          <el-select v-model="form.role" style="width: 100%" :disabled="!!editing">
            <el-option label="提交人（团队）" value="team" />
            <el-option label="审核员" value="staff" />
            <el-option label="管理员" value="admin" />
            <el-option label="超级管理员" value="super_admin" />
          </el-select>
        </el-form-item>
        <el-form-item label="姓名/团队名" required>
          <el-input v-model="form.real_name" :placeholder="form.role === 'team' ? '团队名称' : '真实姓名'" />
        </el-form-item>
        <el-form-item v-if="form.role !== 'team'" label="学工号" required>
          <el-input v-model="form.student_id" />
        </el-form-item>
        <el-form-item label="邮箱" required>
          <el-input v-model="form.email" placeholder="通知邮箱" />
        </el-form-item>
        <template v-if="form.role === 'team'">
          <el-form-item label="成员姓名" required>
            <el-input v-model="membersText" type="textarea" :rows="2" placeholder="JSON数组，如 [&quot;张三&quot;,&quot;李四&quot;]" />
          </el-form-item>
          <el-form-item label="成员学工号" required>
            <el-input v-model="sidsText" type="textarea" :rows="2" placeholder="JSON数组，与姓名一一对应，如 [&quot;2024001&quot;,&quot;2024002&quot;]" />
          </el-form-item>
        </template>
        <el-form-item v-if="!editing" label="初始密码">
          <el-input v-model="form.password" placeholder="留空则由系统生成8位临时密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" @click="save">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="importVisible" title="导入结果" width="640px">
      <el-alert type="success" :closable="false" :title="`成功导入 ${importCreated} 个用户`" class="mb" />
      <el-alert v-if="importErrors.length" type="error" :closable="false" title="以下行导入失败（已跳过，不影响其他行）" class="mb" />
      <RecordTable v-if="importErrors.length" :data="importErrors" size="small" max-height="300" title-key="username"
        :columns="[
          { prop: 'row', label: '行号', width: 70 },
          { prop: 'username', label: '用户名', width: 150 },
          { prop: 'error', label: '失败原因' },
        ]" />
      <template #footer>
        <el-button @click="importVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </el-card>
</template>

<script setup lang="ts">
import RecordTable from '@/components/RecordTable.vue'
import { onMounted, reactive, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import type { UploadRequestOptions } from 'element-plus'
import http from '@/api'
import { confirmExport } from '@/utils/confirmExport'
import { statusTagType, submissionStatusLabels } from '@/utils/format'

const statusLabels: Record<string, string> = { not_submitted: '未提交', ...submissionStatusLabels }
const statusOrder = Object.keys(statusLabels)
const statusFilters = statusOrder.map(value => ({ value, text: statusLabels[value] }))

const list = ref<any[]>([])
const loading = ref(false)
const roleFilter = ref('')
const dialogVisible = ref(false)
const editing = ref<any>(null)
const membersText = ref('')
const sidsText = ref('')
const importVisible = ref(false)
const importCreated = ref(0)
const importErrors = ref<any[]>([])
const form = reactive({
  username: '',
  role: 'team',
  real_name: '',
  student_id: '',
  email: '',
  password: '',
})

function roleText(r: string) {
  return { team: '提交人', staff: '审核员', admin: '管理员', super_admin: '超管' }[r] || r
}

async function load() {
  const role = roleFilter.value
  loading.value = true
  try {
    const { data } = await http.get('/super/users', { params: { role: role || undefined } })
    if (roleFilter.value === role) list.value = data
  } finally {
    if (roleFilter.value === role) loading.value = false
  }
}

function parseJsonArray(text: string, field: string): string[] | null {
  try {
    const v = JSON.parse(text)
    if (!Array.isArray(v)) throw new Error()
    return v
  } catch {
    ElMessage.error(`${field} 必须是JSON数组格式`)
    return null
  }
}

function openCreate() {
  editing.value = null
  Object.assign(form, { username: '', role: 'team', real_name: '', student_id: '', email: '', password: '' })
  membersText.value = ''
  sidsText.value = ''
  dialogVisible.value = true
}

function openEdit(row: any) {
  editing.value = row
  Object.assign(form, {
    username: row.username,
    role: row.role,
    real_name: row.real_name || '',
    student_id: row.student_id || '',
    email: row.email || '',
    password: '',
  })
  membersText.value = JSON.stringify(row.member_names || [])
  sidsText.value = JSON.stringify(row.member_student_ids || [])
  dialogVisible.value = true
}

async function save() {
  const payload: any = {
    username: form.username,
    role: form.role,
    real_name: form.real_name,
    student_id: form.student_id,
    email: form.email,
  }
  if (form.role === 'team') {
    const names = parseJsonArray(membersText.value, '成员姓名')
    const sids = parseJsonArray(sidsText.value, '成员学工号')
    if (!names || !sids) return
    payload.member_names = names
    payload.member_student_ids = sids
  }
  if (!editing.value) payload.password = form.password
  if (editing.value) {
    await http.put(`/super/users/${editing.value.id}`, payload)
    ElMessage.success('更新成功')
  } else {
    const { data } = await http.post('/super/users', payload)
    if (data.temp_password) {
      ElMessageBox.alert(`临时密码：${data.temp_password}`, '创建成功，请记录并告知用户', { type: 'warning' })
    } else {
      ElMessage.success('创建成功')
    }
  }
  dialogVisible.value = false
  load()
}

async function unlock(row: any) {
  await http.post(`/super/users/${row.id}/unlock`)
  ElMessage.success('已解锁')
  load()
}

async function resetPwd(row: any) {
  const { value } = await ElMessageBox.prompt('请二次输入您的登录密码以确认身份', '重置密码', {
    inputType: 'password',
    confirmButtonText: '确认',
    cancelButtonText: '取消',
  })
  const { data } = await http.post(`/super/users/${row.id}/reset-password`, { password: value })
  ElMessageBox.alert(`新临时密码：${data.temp_password}`, '密码已重置', { type: 'warning' })
}

async function remove(row: any) {
  await ElMessageBox.confirm(`确认删除用户 ${row.username} 吗？（软删除）`, '删除确认', { type: 'warning' })
  await http.delete(`/super/users/${row.id}`)
  ElMessage.success('已删除')
  load()
}

function saveBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

async function downloadTemplate() {
  const resp = await http.get('/super/users/template', { responseType: 'blob' })
  saveBlob(resp.data, '用户导入模板.xlsx')
}

const exportVisible = ref(false)
const exporting = ref('')

async function exportUsers(scope: 'all' | 'progress') {
  if (exporting.value) return
  exporting.value = scope
  try {
    const password = scope === 'all'
      ? await confirmExport('导出全部信息', '将导出所有账号资料及未改密账号的初始或重置密码。')
      : ''
    if (password === null) return
    const resp = await http.post('/super/users/export', { password }, { params: { scope }, responseType: 'blob' })
    const title = scope === 'progress' ? '团队提交进度' : '全部用户信息'
    const timestamp = new Date().toLocaleString('sv-SE', { timeZone: 'Asia/Shanghai' }).replace(/[-:]/g, '').replace(' ', '_')
    saveBlob(resp.data, `${title}_${timestamp}.xlsx`)
    exportVisible.value = false
    ElMessage.success(`已导出${title}`)
  } finally {
    exporting.value = ''
  }
}

async function doImport(options: UploadRequestOptions) {
  const fd = new FormData()
  fd.append('file', options.file)
  try {
    const { data } = await http.post('/super/users/import', fd)
    importCreated.value = data.created_count
    importErrors.value = data.errors || []
    importVisible.value = true
    load()
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.detail || '导入失败，请检查文件格式')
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
@media (min-width: 1001px) {
  .head, .user-tools {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 12px;
  }
  .user-tools .el-button { margin: 0; }
}
.export-options {
  display: grid;
  gap: 12px;
  line-height: 1.6;
}
.export-options p { margin: 0; }
.export-options p:nth-of-type(2) {
  margin-top: 6px;
  padding-top: 16px;
  border-top: 1px solid var(--el-border-color-lighter);
}
.mb {
  margin-bottom: 12px;
}
</style>
