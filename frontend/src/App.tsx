import { useState } from 'react'

import HomePage from './HomePage'
import Icon from './Icon'
import type { IconName } from './Icon'

const computerMenu = ['Search', 'Scan', 'Medicine info', 'My cabinet', 'Expiry tracker', 'Reminders', 'Profile']

const phoneMenu: { label: string; icon: IconName; feature: string }[] = [
  { label: 'Search', icon: 'search', feature: 'Search' },
  { label: 'My cabinet', icon: 'cabinet', feature: 'My cabinet' },
  { label: 'Reminders', icon: 'bell', feature: 'Reminders' },
  { label: 'More', icon: 'more', feature: 'The menu with Medicine info and Expiry tracker' },
]

export default function App() {
  const [notReady, setNotReady] = useState('')

  return (
    <>
      <header className="top-bar">
        <span className="logo">
          <svg viewBox="0 0 32 32" className="size-8" aria-hidden="true">
            <circle cx="16" cy="16" r="16" fill="#1d5561" />
            <path d="M16 8v16M8 16h16" stroke="#fff" strokeWidth="5" strokeLinecap="round" />
          </svg>
          MedAlert
        </span>

        <nav className="computer-menu" aria-label="Main">
          <a href="/" aria-current="page">
            Home
          </a>
          {computerMenu.map((label) => (
            <button key={label} type="button" onClick={() => setNotReady(label)}>
              {label}
            </button>
          ))}
        </nav>

        <button type="button" className="profile-button" aria-label="Profile" onClick={() => setNotReady('Profile')}>
          <Icon name="user" />
        </button>
      </header>

      <HomePage onNotReady={setNotReady} />

      <div role="alert">
        {notReady && (
          <div className="notice">
            <p>{notReady} is not built yet. It will work in a later step.</p>
            <button type="button" onClick={() => setNotReady('')}>
              Close
            </button>
          </div>
        )}
      </div>

      <nav className="phone-menu" aria-label="Main">
        <a href="/" aria-current="page">
          <Icon name="home" />
          Home
        </a>
        {phoneMenu.map(({ label, icon, feature }) => (
          <button key={label} type="button" onClick={() => setNotReady(feature)}>
            <Icon name={icon} />
            {label}
          </button>
        ))}
      </nav>
    </>
  )
}
