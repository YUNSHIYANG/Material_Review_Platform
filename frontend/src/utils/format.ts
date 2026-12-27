// 后端统一存储 UTC 时间且序列化为无时区 ISO 串（如 2026-08-07T01:42:00）。
// 这里按 UTC 解析，再固定转换为东八区（Asia/Shanghai）显示，避免浏览器时区差异。
export function formatTime(s?: string | null): string {
  if (!s) return '-'
  // 后端可能返回六位微秒，统一按整秒解析和显示。
  const seconds = s.replace(/(T\d{2}:\d{2}:\d{2})\.\d+/, '$1')
  const t = /(?:Z|[+-]\d{2}:\d{2})$/.test(seconds) ? seconds : seconds + 'Z'
  return new Date(t).toLocaleString('zh-CN', { timeZone: 'Asia/Shanghai', hour12: false })
}

export const submissionStatusLabels: Record<string, string> = {
  pending: '待分配',
  first_reviewing: '初审中',
  admin_reviewing: '再审中',
  pending_admin_intervention: '待超管介入',
  passed: '已通过',
  rejected: '未通过',
  returned: '已打回',
  withdrawn: '已撤回',
}

export function statusTagType(status: string): 'success' | 'danger' | 'warning' | 'info' | 'primary' {
  switch (status) {
    case 'passed':
      return 'success'
    case 'rejected':
      return 'danger'
    case 'not_submitted':
    case 'withdrawn':
    case 'returned':
      return 'info'
    case 'pending_admin_intervention':
      return 'danger'
    default:
      return 'warning'
  }
}

export function resultText(result: boolean | null): string {
  if (result === null) return '—'
  return result ? '通过' : '不通过'
}
