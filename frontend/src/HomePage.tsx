import { useState } from 'react'

import { expiryStatus, monthName } from './expiry'
import type { ExpiryStatus } from './expiry'
import Icon from './Icon'

// Sample data from the project plan. Real medicines will come from the database later.
const batches = [
  { batch: 'B001', name: 'Paracetamol', strength: '500 mg', expiry: '2027-01' },
  { batch: 'B002', name: 'Paracetamol', strength: '500 mg', expiry: '2027-08' },
  { batch: 'B003', name: 'Paracetamol', strength: '500 mg', expiry: '2027-12' },
]

const labels: Record<ExpiryStatus, string> = {
  expired: 'Expired',
  soon: 'Expires soon',
  ok: 'In date',
}

function summary(statuses: ExpiryStatus[]): { status: ExpiryStatus; text: string } {
  const count = (status: ExpiryStatus) => statuses.filter((s) => s === status).length
  const batchWord = (n: number) => (n === 1 ? '1 batch' : `${n} batches`)
  const expired = count('expired')
  const soon = count('soon')

  if (expired > 0) return { status: 'expired', text: `${batchWord(expired)} expired` }
  if (soon > 0) return { status: 'soon', text: `${batchWord(soon)} ${soon === 1 ? 'expires' : 'expire'} soon` }
  return { status: 'ok', text: 'All in date' }
}

type Props = {
  onNotReady: (feature: string) => void
}

export default function HomePage({ onNotReady }: Props) {
  const [today] = useState(() => new Date())
  const statuses = batches.map((item) => expiryStatus(item.expiry, today))
  const overall = summary(statuses)

  return (
    <main className="scene">
      <div className="stage">
        <div className="mirror">
          <h1>
            Good morning. <span>Your medicine for today</span>
          </h1>
          <p className="tagline">The things you use, all in one place.</p>
          <p className={`chip chip-${overall.status} phone-only`}>{overall.text}</p>
        </div>

        <form
          className="finder"
          onSubmit={(event) => {
            event.preventDefault()
            onNotReady('Search')
          }}
        >
          <label className="search-box">
            <Icon name="search" />
            <input type="search" aria-label="Search by medicine name" placeholder="Search medicine" />
          </label>
          <button type="button" className="button" onClick={() => onNotReady('Scan')}>
            <Icon name="scan" />
            <span>
              Scan<span className="computer-only"> medicine</span>
            </span>
          </button>
        </form>

        <ul className="shelf" aria-label="Medicine on your shelf">
          {batches.map((item, index) => (
            <li key={item.batch} className="tag">
              <strong>{item.name}</strong>
              <span>
                {item.strength}, <span className="computer-only">batch </span>
                {item.batch}
              </span>
              <span>{monthName(item.expiry)}</span>
              <span className={`chip chip-${statuses[index]}`}>{labels[statuses[index]]}</span>
            </li>
          ))}
        </ul>

        <button type="button" className="button add-button" onClick={() => onNotReady('Add a medicine')}>
          <Icon name="plus" />
          Add a medicine
        </button>

        <p className="footnote">Sample data</p>
      </div>
    </main>
  )
}
