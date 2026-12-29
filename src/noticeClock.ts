type NoticeDates = { start?: string; end?: string; closed?: boolean | '' }

// Compare minute-precision local times in Beijing. A date alone includes the whole day.
export function noticeStatus(n: NoticeDates, at: string) {
  if (n.closed !== undefined && n.closed !== '' && typeof n.closed !== 'boolean') return '待确认'
  if (n.closed === true || (n.end && (n.end.length === 10 ? n.end < at.slice(0, 10) : n.end <= at)))
    return '已结束'
  if (n.start && n.start > at) return '未开始'
  if (!n.end || !n.start) return '待确认'
  return '报名中'
}
