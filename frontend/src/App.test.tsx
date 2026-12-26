import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, test } from 'vitest'

import App from './App'
import { expiryStatus } from './expiry'

afterEach(cleanup)

test('shows the three sample batches', () => {
  render(<App />)
  expect(screen.getAllByRole('listitem')).toHaveLength(3)
  expect(screen.getByText('Sample data')).toBeTruthy()
})

test('says so when a feature is not built yet', () => {
  render(<App />)
  fireEvent.click(screen.getByRole('button', { name: 'Add a medicine' }))
  expect(screen.getByRole('alert').textContent).toContain('Add a medicine is not built yet')
})

test('works out the expiry status from the date', () => {
  expect(expiryStatus('2027-01', new Date(2026, 11, 26))).toBe('soon')
  expect(expiryStatus('2027-08', new Date(2026, 11, 26))).toBe('ok')
  expect(expiryStatus('2027-01', new Date(2027, 0, 31, 23))).toBe('soon')
  expect(expiryStatus('2027-01', new Date(2027, 1, 1))).toBe('expired')
})
