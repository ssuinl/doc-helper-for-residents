import { t } from './i18n.js'
export function daysLeftFrom(dateStr) {
  if (!dateStr) return null
  const today = new Date()
  today.setHours(0, 0, 0, 0)
  return Math.round((new Date(dateStr + 'T00:00:00') - today) / 86400000)
}

// 0~7 빨강, 8~30 주황, 그 이후 회색, 지난 기한은 흐리게
export function dueClass(n) {
  if (n == null) return ''
  if (n < 0) return 'past'
  if (n <= 7) return 'red'
  if (n <= 30) return 'orange'
  return ''
}

// 오늘 마감·기한 지남은 글자로, 나머지는 D-n
export function dLabel(n) {
  if (n == null) return ''
  if (n === 0) return t('dueToday')
  return n > 0 ? `D-${n}` : t('overdue', { n: -n })
}

export const fmtNum = (n) => (n == null ? '' : n.toLocaleString('ko-KR'))

// 서류별 색 띠 (근거 카드·원문)
const STRIPES = ['var(--stripe-1)', 'var(--stripe-2)', 'var(--stripe-3)']
export function stripeFor(docIds, id) {
  const uniq = [...new Set(docIds)]
  return STRIPES[uniq.indexOf(id) % STRIPES.length]
}
