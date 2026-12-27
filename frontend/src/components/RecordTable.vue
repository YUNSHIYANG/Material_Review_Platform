<template>
  <el-table v-if="!compact" :data="visibleRows" :size="size" :max-height="maxHeight"
    :default-sort="sort" @sort-change="onSort" @filter-change="onFilter">
    <el-table-column v-for="col in columns" :key="col.prop" :column-key="col.prop"
      v-bind="col" :filtered-value="col.filters ? selected : undefined">
      <template #default="{ row }">
        <slot :name="col.prop" :row="row">{{ row[col.prop] }}</slot>
      </template>
    </el-table-column>
  </el-table>

  <div v-else class="records">
    <el-select v-if="filter" v-model="selected" multiple clearable :aria-label="filter.label"
      :placeholder="'筛选' + filter.label">
      <el-option v-for="item in filter.filters" :key="item.value" :value="item.value" :label="item.text" />
    </el-select>
    <div v-if="sortable.length" class="sort">
      <el-select v-model="sort.prop" aria-label="排序字段" placeholder="排序字段"
        @change="sort.order = 'ascending'">
        <el-option label="默认排序" value="" />
        <el-option v-for="col in sortable" :key="col.prop" :label="col.label" :value="col.prop" />
      </el-select>
      <el-button :disabled="!sort.prop" @click="sort.order = sort.order === 'ascending' ? 'descending' : 'ascending'">
        {{ sort.order === 'ascending' ? '↑ 升序' : '↓ 降序' }}
      </el-button>
    </div>
    <el-empty v-if="!visibleRows.length" :image-size="60" :description="emptyText || '暂无数据'" />
    <div v-else class="record-grid">
      <article v-for="(row, i) in visibleRows" :key="row.id ?? row.submission_id ?? i" class="record">
        <header>
          <strong><slot :name="titleKey" :row="row">{{ row[titleKey] || '—' }}</slot></strong>
          <slot v-if="badge" :name="badge" :row="row">{{ row[badge] }}</slot>
        </header>
        <dl>
          <template v-for="col in fields" :key="col.prop">
            <dt>{{ col.label }}</dt>
            <dd><slot :name="col.prop" :row="row">{{ row[col.prop] ?? '—' }}</slot></dd>
          </template>
        </dl>
        <footer v-if="$slots.actions"><slot name="actions" :row="row" /></footer>
      </article>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { compact } from '@/utils/responsive'

interface Column {
  prop: string
  label: string
  width?: number
  minWidth?: number
  sortable?: 'custom'
  showOverflowTooltip?: boolean
  filters?: { value: string; text: string }[]
}

const props = defineProps<{
  data: any[]
  columns: Column[]
  titleKey: string
  badge?: string
  size?: 'small'
  maxHeight?: string
  emptyText?: string
}>()

const fields = computed(() => props.columns.filter(col =>
  ![props.titleKey, props.badge, 'actions'].includes(col.prop)))
const sortable = computed(() => props.columns.filter(col => col.sortable))
// 用户管理的提交状态列在两种布局下共用筛选值和业务排序。
const filter = computed(() => props.columns.find(col => col.filters))
const selected = ref<string[]>([])
function onFilter(values: Record<string, string[]>) {
  if (filter.value) selected.value = values[filter.value.prop] || []
}

type Sort = { prop: string; order: 'ascending' | 'descending' }
const sort = ref<Sort>({ prop: '', order: 'ascending' })
function onSort({ prop, order }: { prop: string; order: Sort['order'] | null }) {
  sort.value = { prop: order ? prop : '', order: order || 'ascending' }
}

const visibleRows = computed(() => {
  const column = filter.value
  const rows = column && selected.value.length
    ? props.data.filter(row => selected.value.includes(row[column.prop]))
    : props.data
  const { prop, order } = sort.value
  if (!prop) return rows
  const sequence = column?.prop === prop ? column.filters?.map(item => item.value) : undefined
  const dir = order === 'ascending' ? 1 : -1
  return [...rows].sort((a, b) => {
    const av = a[prop]
    const bv = b[prop]
    if (sequence) return (sequence.indexOf(av) - sequence.indexOf(bv)) * dir
    if (typeof av === 'number' && typeof bv === 'number') return (av - bv) * dir
    return String(av ?? '').localeCompare(String(bv ?? ''), 'zh-Hans-CN') * dir
  })
})
</script>

<style scoped>
.records, .record-grid, .sort {
  display: grid;
  gap: 12px;
  min-width: 0;
  grid-template-columns: minmax(0, 1fr);
}
.record-grid {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 310px), 1fr));
  align-items: start;
}
.sort { grid-template-columns: minmax(0, 1fr) auto; }
.record {
  background: #fff;
  color: var(--el-text-color-primary);
  border: 1px solid var(--el-border-color-light);
  border-radius: 10px;
  padding: 12px;
  font-size: 14px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}
header, footer {
  display: flex;
  align-items: center;
  gap: 8px;
}
header {
  justify-content: space-between;
  font-size: 14px;
}
header strong { font-size: 16px; min-width: 0; overflow-wrap: anywhere; }
header :deep(.el-tag) { flex-shrink: 0; }
dl {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 6px 10px;
  margin: 10px 0 0;
}
dt { color: var(--el-text-color-regular); }
dd { margin: 0; }
footer:not(:empty) {
  border-top: 1px solid var(--el-border-color-lighter);
  padding-top: 6px;
  margin-top: 10px;
  flex-wrap: wrap;
  justify-content: flex-end;
}
footer:deep(.el-button) {
  margin: 0;
  min-width: 48px;
  padding: 0 6px;
}
footer:deep(.el-button.is-link.el-button--primary) {
  background: var(--el-color-primary-light-9);
  color: #125aaa;
  padding: 0 14px;
}
</style>
