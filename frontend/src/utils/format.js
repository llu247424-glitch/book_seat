/**
 * 将分钟数格式化为可读时间字符串
 * @param {number} minutes - 分钟数
 * @returns {string} 如 "2h 30min" 或 "45min"
 */
export function formatTime(minutes) {
  if (!minutes) return '0min'
  const h = Math.floor(minutes / 60)
  const m = minutes % 60
  return h > 0 ? `${h}h ${m}min` : `${m}min`
}

/**
 * 将 UTC 时间字符串格式化为本地时间显示
 * @param {string} dt - 后端返回的 UTC 时间字符串
 * @returns {string} 本地化的时间字符串，如 "06/01 14:30"
 */
export function formatDateTime(dt) {
  if (!dt) return ''
  const utcStr = dt.endsWith('Z') ? dt : dt + 'Z'
  const d = new Date(utcStr)
  return d.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}
