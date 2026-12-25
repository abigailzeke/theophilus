// The orders a page of panels asks for (lib/arrange.ts): held over boards
// drawn at random from a seed, some of their panels hidden, for every step,
// for the first place and for every place a drag could take, that each is the
// order given with one panel moved, and that what is shown of it is the order
// the wall said.

import { describe, expect, it } from 'vitest'
import { orderOf } from '../../src/lib/arrange'
import { first, idsOf, moved, stepped } from '../../src/lib/place'
import { anyWall, numbers, without } from './any-wall'

describe('the order of every panel', () => {
  it('is the one given once the panel that moved is taken out of both, and that of the wall in what is shown, over 4,000 boards', () => {
    const next = numbers(7)
    const found = { asked: 0, astray: 0, 'otherwise than the wall': 0, 'not beside its neighbour': 0, 'asked for nothing new': 0, 'lost a move': 0 }
    for (let time = 0; time < 4000; time += 1) {
      const panels = anyWall(next).map((thing) => ({ ...thing, shown: next() < 0.6 }))
      const columns = 1 + Math.floor(next() * 6)
      const shown = panels.filter(({ shown }) => shown)
      if (!shown.length) continue
      const { id } = shown[Math.floor(next() * shown.length)]!
      const said = [first(shown, id), stepped(shown, columns, id, -1), stepped(shown, columns, id, 1), ...shown.map((to) => idsOf(moved(shown, id, to.id)))]
      for (const wall of said) {
        const order = orderOf(panels, wall, id)
        if (order === null) {
          if (wall !== null && wall.join() !== idsOf(shown).join()) found['lost a move'] += 1
          continue
        }
        found.asked += 1
        if (order.join() === idsOf(panels).join()) found['asked for nothing new'] += 1
        if (without(order, id).join() !== without(idsOf(panels), id).join()) found.astray += 1
        if (order.filter((each) => shown.some((panel) => panel.id === each)).join() !== wall!.join()) found['otherwise than the wall'] += 1
        const [at, on] = [order.indexOf(id), wall!.indexOf(id)]
        if (![-1, 1].some((by) => order[at + by] !== undefined && order[at + by] === wall![on + by])) found['not beside its neighbour'] += 1
      }
    }
    expect(found.asked).toBeGreaterThan(20000)
    expect(found).toEqual({ asked: found.asked, astray: 0, 'otherwise than the wall': 0, 'not beside its neighbour': 0, 'asked for nothing new': 0, 'lost a move': 0 })
  })

  it('is none where the wall says none, where that is the order there is, and for a panel that is not on it', () => {
    const panels = [{ id: 'a', shown: true }, { id: 'away', shown: false }, { id: 'b', shown: true }]
    expect([orderOf(panels, null, 'a'), orderOf(panels, ['a', 'b'], 'b'), orderOf(panels, ['a', 'b'], 'away'), orderOf(panels, ['b', 'a'], 'a'), orderOf(panels, ['b', 'a'], 'b')]).toEqual([null, null, null, ['away', 'b', 'a'], ['b', 'a', 'away']])
  })
})
