import { describe, expect, it } from 'vitest'
import {
  formatBytes,
  formatRelative,
  parseRunConfig,
  safeJsonText,
  severityRank,
  titleCase,
  truncateHash,
} from './format'

describe('format helpers', () => {
  it('formats bytes with binary units', () => {
    expect(formatBytes(0)).toBe('0 B')
    expect(formatBytes(512)).toBe('512 B')
    expect(formatBytes(2048)).toBe('2.0 KB')
    expect(formatBytes(5 * 1024 * 1024)).toBe('5.0 MB')
  })

  it('truncates hashes without losing short values', () => {
    expect(truncateHash('abc', 4)).toBe('abc')
    expect(truncateHash('abcdef1234567890', 6)).toBe('abcdef…')
  })

  it('orders severities from critical to info', () => {
    expect(severityRank('critical')).toBeLessThan(severityRank('high'))
    expect(severityRank('high')).toBeLessThan(severityRank('info'))
    expect(severityRank('unexpected')).toBe(-1)
  })

  it('humanises underscored identifiers', () => {
    expect(titleCase('in_review')).toBe('In Review')
    expect(titleCase('run.scope_refused')).toBe('Run Scope Refused')
  })

  it('parses run config defensively', () => {
    expect(parseRunConfig('{"checks":["a"],"targets":["b"]}')).toEqual({
      checks: ['a'],
      targets: ['b'],
      params: {},
    })
    expect(parseRunConfig('not json')).toEqual({ checks: [], targets: [], params: {} })
  })

  it('pretty prints valid JSON and preserves invalid text', () => {
    expect(safeJsonText('{"a":1}')).toContain('"a": 1')
    expect(safeJsonText('nope')).toBe('nope')
  })

  it('reports relative times', () => {
    expect(formatRelative(null)).toBe('—')
    expect(formatRelative(new Date(Date.now() - 90_000).toISOString())).toContain('m ago')
  })
})
