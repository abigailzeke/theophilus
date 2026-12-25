// The orders a page of panels asks for (lib/arrange.ts): held over boards
// drawn at random from a seed, some of their panels hidden, for every step,
// for the first place and for every place a drag could take, that each is the
// order given with one panel moved, and that what is shown of it is the order
// the wall said; and over orders drawn so, that one asked for again of panels
// that stand otherwise by then asks for what was moved, and for nothing else.

import { describe, expect, it } from 'vitest'
import { askedAgain, askedFor, isArranged, leftOf, madeOf, orderOf, type Asked } from '../../src/lib/arrange'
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

describe('an order that was asked for', () => {
  const next = numbers(11)
  const some = <T>(of: readonly T[]) => of[Math.floor(next() * of.length)]!
  // One panel of an order put in another place, and that asked for.
  const move = (now: readonly string[], id = some(now)) => {
    const ids = without(now, id)
    ids.splice(Math.floor(next() * now.length), 0, id)
    return { ids, id, asked: askedFor(now, ids, id) }
  }
  const board = () => Array.from({ length: 3 + Math.floor(next() * 7) }, (_, at) => String(at))
  // As many moves, each made of the one before it.
  const moves = (from: readonly string[], count: number) => {
    let last: { ids: readonly string[]; asked: Asked | null } = { ids: from, asked: null }
    for (let time = 0; time < count; time += 1) {
      const { ids, asked } = move(last.ids)
      last = { ids, asked: last.asked ? madeOf(last.asked, asked) : asked }
    }
    return { ids: last.ids, asked: last.asked! }
  }

  it('is there once the panels stand so, and is the same order asked for again where they stand as they did, however many moves it was made by, over 4,000 boards', () => {
    const found = { 'not there': 0, 'otherwise asked for': 0, 'there before': 0 }
    for (let time = 0; time < 4000; time += 1) {
      const now = board()
      const { ids, asked } = moves(now, 1 + (time % 5))
      if (!isArranged(ids, asked)) found['not there'] += 1
      if (askedAgain(now, asked).ids.join() !== ids.join()) found['otherwise asked for'] += 1
      if (time % 5 === 0 && ids.join() !== now.join() && isArranged(now, asked)) found['there before'] += 1
    }
    expect(found).toEqual({ 'not there': 0, 'otherwise asked for': 0, 'there before': 0 })
  })

  it('asked for again once others have been moved, takes what it moved past the same panels, past no other that it need not, and moves none of those, over 4,000 boards', () => {
    const found = { 'on the side it came from': 0, 'another moved': 0, 'past more than it had to': 0 }
    for (let time = 0; time < 4000; time += 1) {
      const was = board()
      const { id, asked } = move(was)
      let now: readonly string[] = was
      for (let more = 0; more < 3; more += 1) now = move(now, some(without(now, id))).ids
      const { ids } = askedAgain(now, asked)
      if (!isArranged(ids, asked)) found['on the side it came from'] += 1
      if (without(ids, id).join() !== without(now, id).join()) found['another moved'] += 1
      // In every place where it has what was asked for, how many it went past.
      const others = without(now, id)
      const places = now.map((_, to) => [...others.slice(0, to), id, ...others.slice(to)]).filter((order) => isArranged(order, asked))
      const passed = (order: readonly string[]) => Math.abs(order.indexOf(id) - now.indexOf(id))
      if (passed(ids) > Math.min(...places.map(passed))) found['past more than it had to'] += 1
    }
    expect(found).toEqual({ 'on the side it came from': 0, 'another moved': 0, 'past more than it had to': 0 })
  })

  // By the letters of the panels: as they stood, as they were asked for, by
  // which, as they stand by then, and what is asked for of those.
  it.each([
    ['one step later, the other last since', 'abc', 'bac', 'a', 'acb', 'cba'],
    ['one step earlier, the one before both last since', 'abc', 'acb', 'c', 'bca', 'cba'],
    ['two steps earlier, the one it came to last since', 'pbca', 'pabc', 'a', 'bcap', 'abcp'],
    ['first, the one that was first last since', 'pbca', 'apbc', 'a', 'bcap', 'abcp'],
    ['past one that has gone, and one that is there', 'abcd', 'bcad', 'a', 'acd', 'cad'],
    ['past none that is there', 'abc', 'bac', 'a', 'acd', 'acd'],
    ['and gone itself', 'abc', 'bac', 'a', 'bcd', 'bcd'],
  ])('is asked for again as what was moved: %s', (_how, was, asked, id, now, again) => {
    expect(askedAgain([...now], askedFor([...was], [...asked], id)).ids.join('')).toBe(again)
  })

  // By the letters of the panels: as they stand by then, and whether they have it.
  it.each([
    ['past one that has gone, and one that is there', 'cad', true],
    ['past one that has gone, and not past one that is there', 'acd', false],
    ['past none that is there', 'cd', true],
    ['and gone itself', 'abd', false],
  ])('is there once what was moved is where it was asked to be, of those that are there still: %s', (_how, now, is) => {
    expect(isArranged([...now], askedFor([...'abcd'], [...'cabd'], 'c'))).toBe(is)
  })

  it('has nothing left to ask for of a panel that is moved anew, or of two that are moved past each other anew, and all of the rest', () => {
    const [one, two] = [askedFor([...'abcd'], [...'bcad'], 'a'), askedFor([...'bcad'], [...'dbca'], 'd')]
    const both = madeOf(one, two)
    const left = (anew: Asked) => leftOf(both, anew)?.past.map(({ id, other }) => id + other) ?? null
    // It is of the one that was moved last, of those that are left.
    expect([askedFor([...'bcad'], [...'dbca'], 'd'), askedFor([...'abcd'], [...'acdb'], 'b')].map((anew) => leftOf(both, anew)?.id)).toEqual(['a', 'd'])
    expect([left(askedFor([...'abcd'], [...'abcd'], 'a')), left(askedFor([...'abcd'], [...'bacd'], 'a')), left(askedFor([...'abcd'], [...'acdb'], 'b')), left(both)]).toEqual([['ab', 'ac', 'db', 'dc', 'da'], ['db', 'dc', 'da'], ['ab', 'ac', 'dc', 'da'], null])
    // Of two moved past each other, the one that was moved last.
    expect(leftOf(madeOf(askedFor([...'abc'], [...'bac'], 'a'), askedFor([...'bac'], [...'acb'], 'b')), askedFor([...'abc'], [...'acb'], 'b'))).toBeNull()
  })
})
