export type ExpiryStatus = 'expired' | 'soon' | 'ok'

const DAY = 24 * 60 * 60 * 1000

// Medicine packs often show only a month, such as "2027-01".
// The medicine then counts as in date until the last day of that month.
export function expiryStatus(expiryMonth: string, today: Date): ExpiryStatus {
  const [year, month] = expiryMonth.split('-').map(Number)
  const firstDayExpired = new Date(year, month, 1) // months count from 0, so this is the next month
  const daysLeft = (firstDayExpired.getTime() - today.getTime()) / DAY

  if (daysLeft <= 0) return 'expired'
  if (daysLeft <= 90) return 'soon'
  return 'ok'
}

export function monthName(expiryMonth: string): string {
  const [year, month] = expiryMonth.split('-').map(Number)
  return new Date(year, month - 1, 1).toLocaleDateString('en-GB', { month: 'long', year: 'numeric' })
}
