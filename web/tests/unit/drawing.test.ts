import { watch } from 'vue'
import { describe, expect, it } from 'vitest'
import { DRAW_EVERY } from '../../src/lib/store'
import { fake, settle } from './fake'

describe('a reply that streams in many pieces', () => {
  it('is drawn at most once in each 100 milliseconds, and once more at its end', async () => {
    const { store, world, advance } = fake()
    const piece = 'A sentence of the plan, with **bold**, `code` and a [link](https://example.com/a), and some more words after it. '
    const pieces = 600
    const drawn: number[] = []
    let finished = () => {}
    world.steps.push(async (_id, _text, handlers) => {
      handlers.started?.()
      for (let index = 0; index < pieces; index += 1) {
        handlers.text?.(piece)
        advance(10)
      }
      await new Promise<void>((resolve) => (finished = resolve))
      return { kind: 'reply', text: `${piece.repeat(pieces)}The end.`, contextTokens: 1, contextWindow: 10 }
    })
    watch(
      () => store.state.pending[0]?.reply,
      (reply) => {
        if (reply) drawn.push(reply.length)
      },
      { flush: 'sync' },
    )
    store.send('Write a long plan.')
    const pending = store.state.pending[0]
    await settle()
    const streamed = drawn.length
    expect(streamed).toBeGreaterThan(10)
    expect(streamed).toBeLessThanOrEqual((pieces * 10) / DRAW_EVERY + 1)
    expect(drawn[0]).toBe(piece.length)
    finished()
    await settle()
    expect(drawn.length).toBe(streamed + 1)
    expect(pending.reply).toBe(`${piece.repeat(pieces)}The end.`)
  })

  it('draws 100 milliseconds apart', () => {
    expect(DRAW_EVERY).toBe(100)
  })
})
