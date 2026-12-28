// The time a message of the user's takes to read, held by a count of the
// work and not by a clock: a message twice as long takes about twice the
// work, whatever short lines it is made of. The work is counted at the
// methods the reading looks at its text through: one for each call, one for
// each character a pattern matched or a search went past, and one for each
// element of a list copied. A piece of a string is one call however long,
// since an engine copies none of it.

import { describe, expect, it } from 'vitest'
import { messageHtml } from '../../src/lib/markdown'

function workOf(act: () => void): number {
  let work = 0
  const undo: Array<() => void> = []
  const counted = (owner: object, name: string, passes: (result: unknown, text: unknown, args: unknown[]) => number = () => 0) => {
    const real = Reflect.get(owner, name) as (...args: unknown[]) => unknown
    Reflect.set(owner, name, function (this: unknown, ...args: unknown[]) {
      const result = real.apply(this, args)
      work += 1 + passes(result, this, args)
      return result
    })
    undo.push(() => Reflect.set(owner, name, real))
  }
  counted(String.prototype, 'slice')
  counted(String.prototype, 'charCodeAt')
  counted(String.prototype, 'startsWith')
  counted(String.prototype, 'indexOf', (found, text, [, from = 0]) => Math.max(0, (found === -1 ? String(text).length : Number(found)) - Number(from)))
  counted(RegExp.prototype, 'exec', (found) => (found as RegExpExecArray | null)?.[0].length ?? 0)
  counted(Array.prototype, 'slice', (result) => (result as unknown[]).length)
  try {
    act()
  } finally {
    for (const each of undo) each()
  }
  return work
}

const LINES = ['- a', '+ b', '  - c', '1. d', '3) e', '- ', '> f', '> ', '> > g', '> - h', '> \\# n\\*', '>', '# i', '```', '```j', '````', '~~~ k', '    l', 'm', '', '*n', 'o** `', '[p](https://a.co)', '![q](', '[](', ']r[ https://a.co']

// How much more work each character of a message is once the message has
// grown: 1 where the work grows in step with the message.
const growth = (message: (count: number) => string, from = 40) => {
  const [once, twice] = [message(from), message(2 * from)].map((text) => workOf(() => messageHtml(text)) / text.length)
  return twice / once
}

describe('the work of reading a message', () => {
  it('counts a reading that looks at the rest of the message from every line', () => {
    const rest = (count: number) => workOf(() => {
      const lines = '- a\n'.repeat(count).split('\n')
      for (let line = 0; line < count; line += 1) for (let next = line; next < count; next += 1) /^- /.test(lines[next])
    })
    expect(rest(240) / rest(120) / 2).toBeGreaterThan(1.8)
  })

  it('counts a reading that searches the rest of the message from every line', () => {
    const rest = (count: number) => workOf(() => {
      const text = '- a\n'.repeat(count)
      for (let line = 0; line < count; line += 1) text.indexOf('```', line * 4)
    })
    expect(rest(240) / rest(120) / 2).toBeGreaterThan(1.8)
  })

  it('grows in step with the message, for any two short lines in turn, and for a run of one after a run of the other', () => {
    const steep: string[] = []
    for (const one of LINES) for (const other of LINES) {
      const shapes = { 'in turn': (count: number) => `${one}\n${other}\n`.repeat(count), 'in runs': (count: number) => `${`${one}\n`.repeat(count)}${`${other}\n`.repeat(count)}` }
      for (const [how, message] of Object.entries(shapes)) {
        const grown = growth(message)
        if (grown > 1.2) steep.push(`${JSON.stringify([one, other])} ${how}: ${grown.toFixed(2)}`)
      }
    }
    expect(steep).toEqual([])
  }, 60000)

  it('grows in step with fences that nothing closes, each shorter than the one before, over many lines', () => {
    expect(growth((count) => `${Array.from({ length: count }, (_, less) => `${'`'.repeat(count + 2 - less)}a`).join('\n')}\n${'n\n'.repeat(count * count)}`, 40)).toBeLessThan(1.2)
  })
})
