// One long session: nothing in the conversation says a session ended or
// that a new one began, and no word the user can see says save of the
// memory. These
// are the blocks of words the conversation itself can show: its messages'
// failures and notes, the lines where the memory was updated, the failed
// updates, the top, the question Update now asks, what Update now is told,
// and the suggested answers.

import { describe, expect, it } from 'vitest'
import { W } from '../../src/lib/words'

const SHOWN_IN_THE_CONVERSATION = ['conversation', 'failure', 'earlier', 'unsaved', 'top', 'update', 'newSession', 'suggest'] as const

// Every sentence of a block, a function's called with a name and a time.
function sentences(block: Record<string, unknown>, path: string): [string, string][] {
  const found: [string, string][] = []
  for (const [name, value] of Object.entries(block)) {
    const at = `${path}.${name}`
    if (typeof value === 'string') found.push([at, value])
    else if (typeof value === 'function') {
      const given = (value as (...args: string[]) => unknown)('Rowan', 'Sunday 13 December at 04:00')
      for (const each of Array.isArray(given) ? given : [given]) if (typeof each === 'string') found.push([at, each])
    } else if (Array.isArray(value)) value.forEach((each, index) => typeof each === 'string' && found.push([`${at}[${index}]`, each]))
  }
  return found
}

describe('the conversation is one long session', () => {
  it('says nothing of a session, and nothing of saving to the memory', () => {
    const offending = SHOWN_IN_THE_CONVERSATION.flatMap((block) => sentences(W[block] as Record<string, unknown>, `W.${block}`)).filter(
      ([, words]) => /\bsessions?\b/i.test(words) || /\bsav(e|ed|es|ing)\b/i.test(words),
    )
    expect(offending).toEqual([])
  })
})
