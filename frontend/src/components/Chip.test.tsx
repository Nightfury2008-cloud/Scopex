import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { OriginChip, SeverityChip, StatusChip } from './Chip'

describe('chips', () => {
  it('renders a textual severity label, not colour alone', () => {
    render(<SeverityChip severity="critical" />)
    expect(screen.getByText('CRITICAL')).toBeInTheDocument()
  })

  it('renders a human status label', () => {
    render(<StatusChip status="in_review" />)
    expect(screen.getByText('In Review')).toBeInTheDocument()
  })

  it('renders origin labels', () => {
    render(<OriginChip origin="import" />)
    expect(screen.getByText('Import')).toBeInTheDocument()
  })
})
