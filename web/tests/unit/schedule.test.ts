// A day in rows at a moment (lib/schedule.ts): what is under way and what is
// past, at each side of a beginning and an end; what leads and what follows it;
// the part of it for so many lines, and what that leaves out; and what stands
// where a thing's hour would, and its end's. By this device's clock, whatever
// offset a time is written with.

import { describe, expect, it } from 'vitest'
import { panelsOf, type ScheduleBlock } from '../../src/lib/dashboard'
import { beginsAs, countsOf, endsAs, isPast, isUnderWay, itemsOf, partOf, turnsAt } from '../../src/lib/schedule'

type Given = Record<string, unknown>
const DAY = '2027-04-15'
// A time of this device's clock, in April, as the server writes one.
const at = (hour: number, minute = 0, day = 15) => new Date(2027, 3, day, hour, minute)
const iso = (...when: Parameters<typeof at>) => at(...when).toISOString()
const thing = (number: number, more: Given = {}): Given => ({ number, title: `Thing ${number}`, ...more })
const from = (number: number, begins: Parameters<typeof at>, ends?: Parameters<typeof at>, more: Given = {}) => thing(number, { time: iso(...begins), ...(ends ? { until: iso(...ends) } : {}), ...more })
const whole = (given: Given): ScheduleBlock => {
  const [panel] = panelsOf({ panels: [{ id: 'one', title: 'One', shown: true, blocks: [{ kind: 'schedule', day: DAY, total: 1, ...given }] }] })!
  return panel.blocks[0] as ScheduleBlock
}
const day = (...items: Given[]) => whole({ groups: [{ items }] })
const numbers = (items: readonly { number: number }[]) => items.map(({ number }) => number)
const underWay = (block: ScheduleBlock, moment: Date) => numbers(itemsOf(block).filter((item) => isUnderWay(item, moment)))
const past = (block: ScheduleBlock, moment: Date) => numbers(itemsOf(block).filter((item) => isPast(block, item, moment)))

describe('a thing with an hour', () => {
  it('is under way from its beginning to its end, and past from its end on, to the minute', () => {
    const block = day(from(1, [9], [10]))
    const seen = [at(8, 59), at(9), at(9, 59), at(10), at(10, 1)].map((moment) => [underWay(block, moment), past(block, moment)])
    expect(seen).toEqual([[[], []], [[1], []], [[1], []], [[], [1]], [[], [1]]])
  })

  it('that has no end is never under way, and is past once a later thing of the day has begun, and not once one of the same hour has', () => {
    const block = day(from(1, [9]), from(2, [9]), from(3, [11]), from(4, [12], [13]))
    expect([at(9), at(10, 59), at(11), at(12), at(23, 59)].map((moment) => [underWay(block, moment), past(block, moment)])).toEqual([[[], []], [[], []], [[], [1, 2]], [[4], [1, 2, 3]], [[], [1, 2, 3, 4]]])
  })

  it('and another that lies over it are under way together, each to its own end', () => {
    const block = day(from(1, [9], [12]), from(2, [10], [11]))
    expect([at(9, 30), at(10, 30), at(11, 30), at(12)].map((moment) => [underWay(block, moment), past(block, moment)])).toEqual([[[1], []], [[1, 2], []], [[1], [2]], [[], [1, 2]]])
  })

  it('is not under way once it is done, and is past by its end alone', () => {
    const block = day(from(1, [9], [10], { done: true }))
    expect([at(9, 30), at(10)].map((moment) => [underWay(block, moment), past(block, moment)])).toEqual([[[], []], [[], [1]]])
  })

  it('is so by this device’s clock, whatever offset its times are written with', () => {
    // The same two moments, as clocks in three zones have them.
    const written = (moment: Date, hours: number) => `${new Date(moment.getTime() + hours * 3_600_000).toISOString().slice(0, 16)}${hours < 0 ? '-' : '+'}${String(Math.abs(hours)).padStart(2, '0')}:00`
    for (const hours of [-11, 2, 13]) {
      const block = day(thing(1, { time: written(at(9), hours), until: written(at(10), hours) }))
      expect([hours, underWay(block, at(8, 59)), underWay(block, at(9)), past(block, at(10)), beginsAs(block, itemsOf(block)[0])?.drawn, endsAs(block, itemsOf(block)[0])?.drawn]).toEqual([hours, [], [1], [1], '09:00', '10:00'])
    }
  })

  it('whose end is before its beginning is as one that has none, and one whose end is its beginning is past at once', () => {
    const block = day(from(1, [9], [8]), from(2, [9, 30], [9, 30]), from(3, [11]))
    expect([at(9), at(9, 30), at(11)].map((moment) => [underWay(block, moment), past(block, moment)])).toEqual([[[], []], [[], [1, 2]], [[], [1, 2]]])
    expect(itemsOf(block).map((item) => endsAs(block, item)?.drawn ?? null)).toEqual([null, '09:30', null])
  })

  it('whose end is a date alone is never under way, and is past as one with no end is', () => {
    const block = day(thing(1, { time: iso(9), until: '2027-04-15' }), thing(2, { time: iso(9), until: '2027-04-17' }), from(3, [11]))
    expect([at(9, 30), at(11)].map((moment) => [underWay(block, moment), past(block, moment)])).toEqual([[[], []], [[], [1, 2]]])
  })
})

describe('a thing with no hour', () => {
  it('is never under way and never past by the clock: one with a date alone, with one until an hour, with an end and no beginning, and with neither', () => {
    const block = day(thing(1, { time: DAY }), thing(2, { time: DAY, until: iso(10) }), thing(3, { until: iso(10) }), thing(4), from(5, [9], [10]))
    for (const moment of [at(0), at(9, 30), at(23, 59), at(12, 0, 16)]) expect(underWay(block, moment).concat(past(block, moment)).filter((number) => number !== 5)).toEqual([])
  })
})

describe('what leads a day, and what follows it', () => {
  const block = (...done: number[]) => day(...[from(1, [8], [9]), from(2, [10], [11]), from(3, [14]), thing(4), thing(5)].map((item) => (done.includes(item.number as number) ? { ...item, done: true } : item)))

  it('is the first that is neither done nor past, and the rest of those', () => {
    expect([at(7), at(8, 30), at(9), at(10, 30), at(11), at(23)].map((moment) => numbers(turnsAt(block(), moment)))).toEqual([[1, 2, 3, 4, 5], [1, 2, 3, 4, 5], [2, 3, 4, 5], [2, 3, 4, 5], [3, 4, 5], [3, 4, 5]])
    expect([[1], [2, 4], [3, 4, 5]].map((done) => numbers(turnsAt(block(...done), at(8, 30))))).toEqual([[2, 3, 4, 5], [1, 3, 5], [1, 2]])
  })

  it('is, where each is one or the other, the first that is not done, and the rest of those', () => {
    expect(numbers(turnsAt(block(1, 4, 5), at(11)))).toEqual([3])
    expect(numbers(turnsAt(day(from(1, [8], [9]), from(2, [9], [10], { done: true }), from(3, [10], [11])), at(12)))).toEqual([1, 3])
  })

  it('is none once all are done', () => {
    expect(turnsAt(block(1, 2, 3, 4, 5), at(7))).toEqual([])
  })

  it('is, of those that are under way together, the one that began last, wherever its source has it, and then the rest in their order', () => {
    // One of three days, one of the morning and one of half an hour.
    const three = [from(1, [8, 0, 14], [18, 0, 16]), from(2, [8], [12]), from(3, [9, 30], [10])]
    const given = day(...three, from(4, [14]), thing(5))
    expect([at(7), at(8), at(9, 30), at(10), at(12), at(14)].map((moment) => numbers(turnsAt(given, moment)))).toEqual([[1, 2, 3, 4, 5], [2, 1, 3, 4, 5], [3, 1, 2, 4, 5], [2, 1, 4, 5], [1, 4, 5], [1, 4, 5]])
    expect(numbers(turnsAt(day(...three.toReversed()), at(9, 40)))).toEqual([3, 2, 1])
    // One that is done is under way no more, and of two that began at once the
    // first leads.
    expect(numbers(turnsAt(day(three[0], three[1], { ...three[2], done: true }), at(9, 40)))).toEqual([2, 1])
    expect(numbers(turnsAt(day(three[0], from(2, [9], [11]), from(3, [9], [10])), at(9, 40)))).toEqual([2, 1, 3])
  })
})

describe('how many of a day are left and done', () => {
  const two = [thing(1, { done: true }), thing(2)]
  it('is what is done among those given, and the rest of how many the day has, which are never fewer than are given', () => {
    expect([1, 2, 60].map((total) => countsOf(whole({ total, groups: [{ items: two }] })))).toEqual([{ left: 1, done: 1 }, { left: 1, done: 1 }, { left: 59, done: 1 }])
    // All of those given are done, and what of the rest is, nobody knows.
    expect(countsOf(whole({ total: 5, groups: [{ items: [thing(1, { done: true })] }] }))).toEqual({ left: 4, done: 1 })
  })
})

describe('the part of a day for so many lines', () => {
  // A day of so many, one an hour from 08:00, each of 45 minutes, of which some
  // are done.
  const hours = (count: number, done: number[] = [], total = count) => whole({ total, groups: [{ items: Array.from({ length: count }, (_, index) => from(index + 1, [8 + index], [8 + index, 45], done.includes(index + 1) ? { done: true } : {})) }] })
  const part = (block: ScheduleBlock, lines: number, asked: Date) => {
    const { shown, left, done } = partOf(block, lines, asked)
    return [numbers(shown), left, done]
  }

  it('is all of it where that fits, at any hour, with nothing left out', () => {
    for (const asked of [at(7), at(12), at(23)]) expect([part(hours(6), 6, asked), part(hours(2, [1]), 6, asked)]).toEqual([[[1, 2, 3, 4, 5, 6], 0, 0], [[1, 2], 0, 0]])
  })

  it('is one line fewer where it does not, of what was not past as it was asked for, and as many as fit at the end of the day', () => {
    expect([at(7), at(8, 45), at(9, 45), at(23)].map((asked) => part(hours(7), 6, asked))).toEqual([[[1, 2, 3, 4, 5], 2, 0], [[2, 3, 4, 5, 6], 2, 0], [[3, 4, 5, 6, 7], 2, 0], [[1, 2, 3, 4, 5], 2, 0]])
    expect([at(7), at(12, 30), at(12, 50), at(17), at(18, 50)].map((asked) => part(hours(12), 6, asked)[0])).toEqual([[1, 2, 3, 4, 5], [5, 6, 7, 8, 9], [6, 7, 8, 9, 10], [8, 9, 10, 11, 12], [8, 9, 10, 11, 12]])
    expect(part(hours(12), 3, at(12, 30))).toEqual([[5, 6], 10, 0])
  })

  it('goes on through the day under one thing that lies over all of it, and has, where too few are not past, the last before them, each in its place', () => {
    // One from 08:00 to 19:00, and twelve after it, one an hour from 08:30, each of
    // 45 minutes.
    const over = whole({ total: 13, groups: [{ items: [from(1, [8], [19]), ...Array.from({ length: 12 }, (_, index) => from(index + 2, [8 + index, 30], [9 + index, 15]))] }] })
    expect([at(8, 40), at(12, 40), at(16, 40), at(17, 40), at(18, 50), at(19)].map((asked) => part(over, 6, asked))).toEqual([[1, 2, 3, 4, 5], [1, 6, 7, 8, 9], [1, 10, 11, 12, 13], [1, 10, 11, 12, 13], [1, 10, 11, 12, 13], [9, 10, 11, 12, 13]].map((shown) => [shown, 8, 0]))
    expect(part(over, 3, at(17, 40))).toEqual([[1, 11], 11, 0])
    // Once that alone is not past, it stands over the last of the day.
    expect(part(whole({ total: 13, groups: [{ items: [from(1, [8], [23]), ...Array.from({ length: 12 }, (_, index) => from(index + 2, [8 + index, 30], [9 + index, 15], { done: true }))] }] }), 6, at(22))).toEqual([[1, 10, 11, 12, 13], 0, 8])
    expect(part(hours(3, [], 5), 6, at(9, 50))).toEqual([[1, 2, 3], 2, 0])
  })

  it('has what leads always, in its own place, however many lie over it, and where all that is not past is done', () => {
    // So many from 08:00 to 19:00, and twelve after them as above.
    const under = (many: number) => day(...Array.from({ length: many }, (_, index) => from(index + 1, [8], [19])), ...Array.from({ length: 12 }, (_, index) => from(many + index + 1, [8 + index, 30], [9 + index, 15])))
    expect([part(under(2), 3, at(13, 40)), part(under(5), 6, at(13, 40)), part(under(8), 6, at(13, 40))]).toEqual([[[1, 8], 12, 0], [[1, 2, 3, 4, 11], 12, 0], [[1, 2, 3, 4, 14], 15, 0]])
    // Between two of those the first of the long ones leads.
    expect(part(under(5), 6, at(13, 20))).toEqual([[1, 2, 3, 4, 5], 12, 0])
    const late = day(from(1, [8], [9]), ...Array.from({ length: 6 }, (_, index) => from(index + 2, [10 + index], [11 + index], { done: true })))
    expect([numbers(turnsAt(late, at(9, 30))), part(late, 6, at(9, 30))]).toEqual([[1], [[1, 2, 3, 4, 5], 0, 2]])
  })

  it('counts the rest, those done apart, and leaves one that is done before its time is past in its place', () => {
    expect(part(hours(12, [1, 2]), 6, at(10))).toEqual([[3, 4, 5, 6, 7], 5, 2])
    expect(part(hours(12, [1, 2, 4, 12]), 6, at(10))).toEqual([[3, 4, 5, 6, 7], 4, 3])
    expect(part(hours(12, [1, 2, 3]), 6, at(10))).toEqual([[3, 4, 5, 6, 7], 5, 2])
  })

  it('has first, where the time of every one is past, those that are not done, and then the last of the others, and is the last of the day once all are', () => {
    const but = (...left: number[]) => Array.from({ length: 12 }, (_, index) => index + 1).filter((each) => !left.includes(each))
    expect([part(hours(12, [1, 2, 4]), 6, at(23)), part(hours(12, but(3, 11)), 6, at(23)), part(hours(12, but(1, 2, 3, 4, 5, 12)), 6, at(23))]).toEqual([[[3, 5, 6, 7, 8], 4, 3], [[3, 9, 10, 11, 12], 0, 7], [[1, 2, 3, 4, 5], 1, 6]])
    expect(part(hours(12, Array.from({ length: 12 }, (_, index) => index + 1)), 6, at(23))).toEqual([[8, 9, 10, 11, 12], 0, 7])
  })

  it('is, of a day with no hour, from its first on, and of one with hours and then none, from those once its hours are past', () => {
    const none = day(...Array.from({ length: 8 }, (_, index) => thing(index + 1, index < 2 ? { done: true } : {})))
    expect(part(none, 6, at(23))).toEqual([[1, 2, 3, 4, 5], 3, 0])
    const mixed = whole({ groups: [{ items: [from(1, [8], [9]), from(2, [10], [11])] }, { title: 'No time set', items: Array.from({ length: 6 }, (_, index) => thing(index + 3)) }] })
    expect(part(mixed, 6, at(12))).toEqual([[3, 4, 5, 6, 7], 3, 0])
  })

  it('counts what the day has beyond those given, also where those given would fit', () => {
    expect(part(hours(3, [], 5), 6, at(7))).toEqual([[1, 2, 3], 2, 0])
    expect(part(hours(6, [], 7), 6, at(7))).toEqual([[1, 2, 3, 4, 5], 2, 0])
    expect(part(hours(12, [1], 60), 6, at(7))).toEqual([[1, 2, 3, 4, 5], 55, 0])
    expect(part(hours(3, [], 2), 6, at(7))).toEqual([[1, 2, 3], 0, 0])
  })

  it('has one thing at the least', () => {
    expect([part(hours(4), 1, at(9, 50)), part(hours(1), 1, at(7))]).toEqual([[[3], 3, 0], [[1], 0, 0]])
  })
})

describe('what stands where a thing’s hour would, and its end’s', () => {
  // As it is drawn and as it is heard, of the first thing of a day.
  const stands = (item: Given, on = DAY) => {
    const block = whole({ day: on, groups: [{ items: [item] }] })
    return [beginsAs(block, itemsOf(block)[0]), endsAs(block, itemsOf(block)[0])].map((when) => when && [when.drawn, when.heard, when.isHour])
  }
  const hour = (words: string) => [words, words, true]
  const date = (short: string, long: string) => [short, long, false]

  it('is its hour and its end’s on its own day, and nothing of one with neither', () => {
    expect([stands(from(1, [8], [8, 45])), stands(from(1, [9, 30])), stands(thing(1)), stands(thing(1, { time: DAY })), stands(thing(1, { time: DAY, until: DAY }))]).toEqual([[hour('08:00'), hour('08:45')], [hour('09:30'), null], [null, null], [null, null], [null, null]])
  })

  it('is, of a thing of three days with hours, the day it began on each after its first, and the day it ends on each before its last', () => {
    const three = thing(1, { time: iso(9, 0, 14), until: iso(16, 30, 16) })
    expect(['2027-04-14', '2027-04-15', '2027-04-16'].map((on) => stands(three, on))).toEqual([[hour('09:00'), date('16 Apr', '16 April')], [date('14 Apr', '14 April'), date('16 Apr', '16 April')], [date('14 Apr', '14 April'), hour('16:30')]])
    // It is under way on each of them, and not before nor after.
    const block = day(three)
    expect([at(8, 59, 14), at(9, 0, 14), at(12), at(16, 29, 16), at(16, 30, 16)].map((moment) => isUnderWay(itemsOf(block)[0], moment))).toEqual([false, true, true, true, false])
  })

  it('is the same of one by its dates alone, which has no hour on its first day nor on its last', () => {
    const three = thing(1, { time: '2027-04-14', until: '2027-04-16' })
    expect(['2027-04-14', '2027-04-15', '2027-04-16'].map((on) => stands(three, on))).toEqual([[null, date('16 Apr', '16 April')], [date('14 Apr', '14 April'), date('16 Apr', '16 April')], [date('14 Apr', '14 April'), null]])
    expect(isUnderWay(itemsOf(day(three))[0], at(12))).toBe(false)
  })

  it('has no end that is before its beginning, by its hour or by its day, and has one that stands without a beginning', () => {
    expect([stands(from(1, [9], [8])), stands(thing(1, { time: DAY, until: '2027-04-14' })), stands(thing(1, { time: iso(9), until: '2027-04-14' })), stands(thing(1, { until: iso(10) })), stands(thing(1, { until: '2027-04-17' }))]).toEqual([[hour('09:00'), null], [null, null], [hour('09:00'), null], [null, hour('10:00')], [null, date('17 Apr', '17 April')]])
  })

  it('is, of an end at the midnight that its day ends with, 00:00, and of one at a later midnight, or past it, the day that begins then', () => {
    expect([stands(from(1, [22], [0, 0, 16])), stands(from(1, [22], [0, 1, 16])), stands(thing(1, { time: iso(22), until: '2027-04-16' })), stands(from(1, [22, 0, 14], [0, 0, 15]))]).toEqual([[hour('22:00'), hour('00:00')], [hour('22:00'), date('16 Apr', '16 April')], [hour('22:00'), date('16 Apr', '16 April')], [date('14 Apr', '14 April'), hour('00:00')]])
    const three = from(1, [9, 0, 14], [0, 0, 17])
    expect(['2027-04-14', '2027-04-15', '2027-04-16'].map((on) => stands(three, on)[1])).toEqual([date('17 Apr', '17 April'), date('17 Apr', '17 April'), hour('00:00')])
    // One that begins then is of the day after.
    expect(stands(from(1, [0, 0, 16]))).toEqual([date('16 Apr', '16 April'), null])
  })

  it('is a day by this device’s clock, where the source’s is on another', () => {
    const late = thing(1, { time: iso(23, 30, 14), until: iso(0, 30, 15) })
    expect(stands(late)).toEqual([date('14 Apr', '14 April'), hour('00:30')])
  })
})
