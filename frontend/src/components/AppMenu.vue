<template>
  <el-menu :default-active="$route.path" router @select="$emit('select')" background-color="#001529" text-color="#c0c4cc"
    active-text-color="#ffffff">
    <template v-if="role === 'team'">
      <el-menu-item index="/team/submit">提交材料</el-menu-item>
      <el-menu-item index="/team">我的工单</el-menu-item>
    </template>
    <template v-else-if="role === 'staff'">
      <el-menu-item index="/staff">我的待办</el-menu-item>
    </template>
    <template v-else-if="role === 'admin'">
      <el-menu-item index="/admin">终审待办</el-menu-item>
    </template>
    <template v-else-if="role === 'super_admin'">
      <el-menu-item index="/super">后台概览与告警</el-menu-item>
      <el-menu-item index="/super/users">用户管理</el-menu-item>
      <el-menu-item index="/super/submissions">工单管理</el-menu-item>
      <el-menu-item index="/super/emails">邮件日志</el-menu-item>
      <el-menu-item index="/super/config">系统配置</el-menu-item>
      <el-menu-item index="/super/load">负载监控</el-menu-item>
      <el-menu-item index="/super/audit">操作审计</el-menu-item>
    </template>
  </el-menu>
</template>

<script setup lang="ts">
defineProps<{ role: string }>()
defineEmits<{ select: [] }>()
</script>

<style scoped>
.el-menu { border-right: none; }
.el-menu-item.is-active { background: #164069; }
</style>
