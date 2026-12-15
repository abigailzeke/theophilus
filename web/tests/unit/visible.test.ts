import { describe, expect, it } from 'vitest'
import { markCount, visibleParts } from '../../src/lib/visible'

describe('the function that makes characters visible', () => {
  it('makes a line feed a mark and a new line', () => {
    expect(visibleParts('ls\nrm -rf ~', { markNonAscii: true })).toEqual([
      { kind: 'text', text: 'ls' },
      { kind: 'newline' },
      { kind: 'text', text: 'rm -rf ~' },
    ])
  })

  it('shows an escape as its code point', () => {
    expect(visibleParts('echo \u001b[2J', { markNonAscii: false })).toEqual([
      { kind: 'text', text: 'echo ' },
      { kind: 'hidden', code: 'U+001B' },
      { kind: 'text', text: '[2J' },
    ])
  })

  it('shows a zero-width joiner as its code point, even where other characters outside ASCII are not marked', () => {
    const parts = visibleParts('git\u200dpush', { markNonAscii: false })
    expect(parts).toEqual([
      { kind: 'text', text: 'git' },
      { kind: 'hidden', code: 'U+200D' },
      { kind: 'text', text: 'push' },
    ])
  })

  it('shows a right-to-left override as its code point, so that it reorders nothing', () => {
    const parts = visibleParts('cat notes\u202etxt.sh', { markNonAscii: true })
    expect(parts).toContainEqual({ kind: 'hidden', code: 'U+202E' })
    expect(parts.map((part) => (part.kind === 'text' ? part.text : '')).join('')).not.toContain('\u202e')
  })

  it('marks a Cyrillic letter in a host with its code point', () => {
    const parts = visibleParts('ex\u0430mple.com', { markNonAscii: true })
    expect(parts).toEqual([
      { kind: 'text', text: 'ex' },
      { kind: 'foreign', char: '\u0430', code: 'U+0430' },
      { kind: 'text', text: 'mple.com' },
    ])
    expect(markCount(parts)).toBe(1)
  })

  it('leaves a letter outside ASCII as it is where only hidden characters are marked', () => {
    expect(visibleParts('café', { markNonAscii: false })).toEqual([{ kind: 'text', text: 'café' }])
  })

  it('marks a tab, a carriage return, a line separator and half of a surrogate pair', () => {
    const codes = visibleParts('a\tb\rc\u2028d\ud800', { markNonAscii: false })
      .filter((part) => part.kind === 'hidden')
      .map((part) => (part.kind === 'hidden' ? part.code : ''))
    expect(codes).toEqual(['U+0009', 'U+000D', 'U+2028', 'U+D800'])
  })

  it('marks every format character, such as an interlinear annotation anchor', () => {
    expect(visibleParts('ls\ufff9', { markNonAscii: false })).toContainEqual({ kind: 'hidden', code: 'U+FFF9' })
  })

  it('marks a character that shows nothing though it is a letter, such as a Hangul filler', () => {
    expect(visibleParts('a\u3164b', { markNonAscii: false })).toContainEqual({ kind: 'hidden', code: 'U+3164' })
  })
})
