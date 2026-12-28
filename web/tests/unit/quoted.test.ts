// What a message quotes (lib/quoted.ts): one thing worked out from the block
// that has its number; those that stand in the message being written, each once,
// kept through a change of it, taken out, sent and given back; the text of the
// message made of them, and what the server is told. Every panel, number and
// word is made up as the test runs, so that nothing can be written for one.

import { describe, expect, it } from 'vitest'
import type { Panel, Question } from '../../src/lib/dashboard'
import { messageHtml } from '../../src/lib/markdown'
import { createQuoted, heldAsQuoted, isSameThing, MOST_QUOTED, quotedOf, quotesOf, textOf, type Quoted } from '../../src/lib/quoted'
import { W } from '../../src/lib/words'

const some = (below: number) => 1 + Math.floor(Math.random() * below)
const word = () => `x${Math.random().toString(36).slice(2, 9)}`
const words = () => Array.from({ length: some(4) }, word).join(' ')

const question = (number: number, more: Partial<Question> = {}): Question => ({
  number, revision: some(9), asks: 'answer', question: `${words()}?`, suggestion: words(), why: words(), file: `${word()}/${word()}.md`, fileName: `${word()}.md`, mediaType: 'text/markdown', bytes: some(9999), changed: null, picture: null, time: null, answered: false, ...more,
})
const panel = (...items: Question[]): Pick<Panel, 'id' | 'blocks'> => ({ id: `${word()}:${word()} ${word()}`, blocks: [{ kind: 'text', text: words() }, { kind: 'questions', items }] })
// A thing of a panel of its own, quoted; and one that asks nothing, which no
// block has today.
const thing = (more: Partial<Question> = {}): Quoted => {
  const number = some(99)
  return quotedOf(panel(question(number, more)), number)!
}
const spokenOf = (more: Partial<Quoted> = {}): Quoted => ({ ...thing(), revision: null, asks: null, ...more })
// Each of things as `answers` says, in the message.
const quoting = (things: readonly Quoted[], answers: readonly string[] = []) => {
  const quoted = createQuoted()
  things.forEach((each, at) => {
    quoted.quote(each)
    if (answers[at]) quoted.answer(each, answers[at])
  })
  return quoted
}

describe('one thing quoted', () => {
  it('is made of a panel’s ID and a number, by the block that has that number: its revision, its words, its file and what is suggested, with no answer yet', () => {
    const number = some(99)
    const asked = question(number, { changed: '2026-12-23T01:12:44.123456788+00:00', picture: `/api/outputs/${word()}.png` })
    const of = panel(question(number + 1), asked, question(number + 2))
    expect(quotedOf(of, number)).toEqual({
      panel: of.id,
      number,
      revision: asked.revision,
      words: asked.question,
      file: { name: asked.fileName, path: asked.file, mediaType: asked.mediaType, bytes: asked.bytes, changed: asked.changed, picture: asked.picture },
      asks: { suggestion: asked.suggestion },
      answer: '',
      accepted: null,
    })
  })

  it('has no file where the question is about none, and none of the facts of one that is gone; and is nothing where no block has its number', () => {
    const [one, other] = [question(1, { file: null, fileName: null }), question(2, { mediaType: null, bytes: null, suggestion: null })]
    const of = panel(one, other)
    expect([quotedOf(of, 1)!.file, quotedOf(of, 2)!.file, quotedOf(of, 2)!.asks, quotedOf(of, 3), quotedOf({ id: of.id, blocks: [] }, 1)]).toEqual([null, { name: other.fileName, path: other.file, mediaType: null, bytes: null, changed: null, picture: null }, { suggestion: null }, null, null])
  })

  it('is another than the one of the same number in another panel', () => {
    const number = some(99)
    const [one, other] = [panel(question(number)), panel(question(number))].map((each) => quotedOf(each, number)!)
    const quoted = quoting([one, other], ['', words()])
    expect([isSameThing(one, other), isSameThing(one, { panel: one.panel, number }), quoted.state.things.map(({ panel }) => panel)]).toEqual([false, true, [one.panel, other.panel]])
    quoted.remove(one)
    expect(quoted.state.things.map(({ panel, answer }) => [panel, answer])).toEqual([[other.panel, quoted.state.things[0].answer]])
  })

  it('is held by its panel as it was quoted only at the revision it was quoted at', () => {
    const [stays, changes, goes] = [1, 2, 3].map((number) => question(number))
    const before = panel(stays, changes, goes)
    const things = [...[1, 2, 3].map((number) => quotedOf(before, number)!), thing()]
    const now = { ...before, blocks: [{ kind: 'questions' as const, items: [stays, { ...changes, revision: changes.revision! + 1 }] }] }
    expect([heldAsQuoted(things, before), heldAsQuoted(things, now), heldAsQuoted(things, { ...now, id: word() })].map((held) => held.map(({ number }) => number))).toEqual([[1, 2, 3], [1], []])
  })
})

describe('what stands in the message', () => {
  it('is each thing once, in the order they were quoted; one quoted again as it is changes nothing', () => {
    const [one, other] = [thing(), thing()]
    const quoted = quoting([one, other], [words(), words()])
    const before = JSON.parse(JSON.stringify(quoted.state))
    quoted.quote({ ...one, answer: '' })
    expect(quoted.state).toEqual(before)
    expect(quoted.state.things.map(({ words }) => words)).toEqual([one.words, other.words])
  })

  it('takes all that is new of a thing that has changed, in its old place, and keeps the answer', () => {
    const [one, other] = [thing(), thing()]
    const answer = words()
    const quoted = quoting([one, other], [answer])
    const anew = { ...thing(), panel: one.panel, number: one.number, revision: one.revision! + 1 }
    quoted.quote(anew)
    expect(quoted.state.things).toEqual([{ ...anew, answer }, other])
  })

  it('is at most ten, as the server has it: an eleventh is not taken, and a sentence says so until the next one is quoted, taken out or sent', () => {
    const things = Array.from({ length: MOST_QUOTED + 1 }, () => thing())
    const quoted = quoting(things, things.map(words))
    const full = [W.dashboard.tooManyQuoted(10)]
    expect([MOST_QUOTED, quoted.state.things.length, quoted.state.sentences, full]).toEqual([10, 10, full, ['A message can quote at most 10 items.']])
    // One that is there already is no eleventh, and one that has changed takes
    // its own place.
    quoted.quote({ ...things[3] })
    expect(quoted.state.sentences).toEqual(full)
    quoted.quote({ ...things[3], revision: 99 })
    expect([quoted.state.things.length, quoted.state.sentences]).toEqual([10, []])
    for (const next of [() => quoted.remove(things[0]), () => quoted.take()]) {
      quoted.quote(thing())
      expect(quoted.state.sentences).toEqual(quoted.state.things.length === 10 ? full : [])
      next()
      expect(quoted.state.sentences).toEqual([])
      while (quoted.state.things.length < 10) quoted.quote(thing())
    }
  })

  it('leaves behind what the user wrote as a thing is taken out, and takes with it a suggestion that nobody changed', () => {
    const own = words()
    const cases = {
      nothing: () => {},
      blank: (quoted: ReturnType<typeof createQuoted>, id: Quoted) => quoted.answer(id, ' \n'),
      own: (quoted: ReturnType<typeof createQuoted>, id: Quoted) => quoted.answer(id, own),
      suggested: (quoted: ReturnType<typeof createQuoted>, id: Quoted) => quoted.accept(id),
      changed: (quoted: ReturnType<typeof createQuoted>, id: Quoted) => (quoted.accept(id), quoted.answer(id, `${id.asks!.suggestion}, ${own}`)),
      // The same words, but the user's.
      typed: (quoted: ReturnType<typeof createQuoted>, id: Quoted) => quoted.answer(id, id.asks!.suggestion!),
      // Accepted, and then asked anew with another suggestion.
      older: (quoted: ReturnType<typeof createQuoted>, id: Quoted) => (quoted.accept(id), quoted.quote({ ...id, revision: id.revision! + 1, asks: { suggestion: words() } })),
    }
    const left = Object.fromEntries(Object.entries(cases).map(([name, answer]) => {
      const one = thing({ suggestion: 'as suggested' })
      const quoted = quoting([one])
      answer(quoted, one)
      return [name, [quoted.remove(one), quoted.state.things.length]]
    }))
    expect(left).toEqual({ nothing: ['', 0], blank: ['', 0], own: [own, 0], suggested: ['', 0], changed: [`as suggested, ${own}`, 0], typed: ['as suggested', 0], older: ['', 0] })
    expect(createQuoted().remove(thing())).toBe('')
  })

  it('accepts only what is suggested', () => {
    const [one, other] = [thing(), thing({ suggestion: null })]
    const quoted = quoting([one, other])
    for (const each of [one, other, spokenOf()]) quoted.accept(each)
    expect(quoted.state.things.map(({ answer }) => answer)).toEqual([one.asks!.suggestion, ''])
  })
})

describe('the message as it is sent', () => {
  it('has each thing as a line that begins with "> " over its answer, an empty line after each, and then the user’s own words; one that asks and is not answered is in neither the text nor the quotes', () => {
    const [one, two, three] = [thing(), thing(), thing()]
    const [first, third, own] = [words(), `${words()}\n${words()}`, words()]
    const quoted = quoting([one, two, three], [first, '', ` ${third}\n`])
    const { things } = quoted.state
    expect(textOf(things, `${own}\n`)).toBe(`> ${one.words}\n${first}\n\n> ${three.words}\n${third}\n\n${own}`)
    expect(quotesOf(things)).toEqual([one, three].map(({ panel, number, revision }) => ({ panel, number, revision })))
    expect(textOf(things, ' ')).toBe(`> ${one.words}\n${first}\n\n> ${three.words}\n${third}`)
    // What goes leaves the box, and what does not stays in it.
    expect(quoted.take()).toEqual([{ ...one, answer: first }, { ...three, answer: ` ${third}\n` }])
    expect(quoted.state.things).toEqual([two])
  })

  it('has the marks in a question escaped, and those in the user’s own words as they were typed', () => {
    const asked = { ...thing({ question: 'Is __init__.py kept?' }), answer: 'Yes, __all__ of it.' }
    const spoken = spokenOf({ words: '# of guests' })
    expect(textOf([asked, spoken], '# And *thanks*.')).toBe('> Is \\_\\_init\\_\\_.py kept?\nYes, __all__ of it.\n\n> \\# of guests\n\n# And *thanks*.')
  })

  // Each answer, and what parts it from its question.
  it.each([
    ['> 5 people', '\n\n'],
    [' \n> 5 people\n', '\n\n'],
    ['> 5 people\n> or 6', '\n\n'],
    ['Yes:\n> 5 people', '\n'],
    ['>5 people', '\n'],
    ['>', '\n'],
    ['- 5 people', '\n'],
    ['# 5', '\n'],
    ['5 people', '\n'],
  ])('has an answer that begins as a quotation does parted from its question by an empty line, and no other: %j', (answer, parting) => {
    const asked = { ...thing(), answer }
    const text = textOf([asked], '')
    expect(text).toBe(`> ${asked.words}${parting}${answer.trim()}`)
    const box = document.createElement('div')
    box.innerHTML = messageHtml(text)
    expect(box.querySelector('blockquote')?.textContent).toBe(`\n${asked.words}\n`)
  })

  it('is the user’s own words as they are where nothing goes with them', () => {
    expect([textOf([], '  two\n'), textOf([thing()], '  two\n'), textOf([], '')]).toEqual(['  two\n', '  two\n', ''])
    expect(quotesOf([thing()])).toEqual([])
  })

  it('has a thing that asks nothing with no answer under it, and tells the server of it with no revision where it has none; by itself it is nothing to send', () => {
    const [spoken, asked] = [spokenOf(), thing()]
    const own = words()
    const quoted = quoting([spoken])
    expect([textOf(quoted.state.things, own), quotesOf(quoted.state.things), quoted.hasAnswer()]).toEqual([`> ${spoken.words}\n\n${own}`, [{ panel: spoken.panel, number: spoken.number }], false])
    quoted.quote(asked)
    expect(quoted.hasAnswer()).toBe(false)
    quoted.answer(asked, ' ')
    expect(quoted.hasAnswer()).toBe(false)
    quoted.answer(asked, own)
    expect([quoted.hasAnswer(), textOf(quoted.state.things, '')]).toEqual([true, `> ${spoken.words}\n\n> ${asked.words}\n${own}`])
  })
})

describe('a message given back', () => {
  it('brings its things back before those quoted since; one quoted again meanwhile is there once, as it was quoted last, with both answers, the earlier first', () => {
    const [one, two, three, since] = [thing(), thing(), thing(), thing()]
    const quoted = quoting([one, two, three], ['first', 'second', 'third'])
    const sent = quoted.take()
    quoted.quote(since)
    quoted.quote({ ...two, revision: 99 })
    quoted.answer(two, 'second again')
    quoted.quote(three)
    expect(quoted.giveBack(sent)).toBe('')
    expect(quoted.state.things).toEqual([{ ...one, answer: 'first' }, { ...two, revision: 99, answer: 'second\nsecond again' }, { ...three, answer: 'third' }, since])
    // Two answers together are the user's own words, and one alone is what it
    // was.
    expect(quoted.remove(two)).toBe('second\nsecond again')
  })

  it('leaves a suggestion that nobody changed what it is', () => {
    const [one, two] = [thing(), thing()]
    const quoted = quoting([one, two])
    quoted.accept(one)
    quoted.accept(two)
    const sent = quoted.take()
    quoted.quote(two)
    quoted.answer(two, 'and more')
    quoted.giveBack(sent)
    expect([quoted.remove(one), quoted.remove(two)]).toEqual(['', `${two.asks!.suggestion}\nand more`])
  })

  it('loses nothing that the user wrote where ten have no room for all, and says so', () => {
    const quoted = createQuoted()
    const quoteAll = (things: readonly Quoted[], how: (each: Quoted, at: number) => void) => things.forEach((each, at) => (quoted.quote(each), how(each, at)))
    quoteAll(Array.from({ length: 9 }, () => thing()), (each) => quoted.answer(each, words()))
    const sent = quoted.take()
    const since = [thing(), thing(), thing(), thing()]
    quoteAll(since, (each, at) => (at === 1 ? quoted.accept(each) : quoted.answer(each, `since ${at}`)))
    expect(quoted.giveBack(sent)).toBe('since 2\nsince 3')
    expect([quoted.state.things.length, quoted.state.things.at(-1)!.answer, quoted.state.sentences]).toEqual([10, 'since 0', [W.dashboard.tooManyQuoted(10)]])
  })
})
