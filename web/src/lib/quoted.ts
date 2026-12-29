// What a message quotes: things of the dashboard's panels, each a thing that
// the user answers or speaks of in it.
//
// One thing is worked out from the block that has its number (quotedOf()), and
// never from whose panel it is: the panel's ID is carried, and nothing reads
// it. One that asks something is answered under it, and one that asks nothing
// is what the message itself is about. It keeps the words that the user was
// shown and the revision they had, whatever the panel says since.
//
// createQuoted() holds what is quoted in the message being written, for as long
// as it is written, beside the tray of its files (lib/tray.ts):
// - quote() puts a thing there, once by its panel and its number. One that is
//   there at another revision takes all that is new of it, in its old place, and
//   keeps the answer; one that is there as it is now changes nothing; and one
//   past MOST_QUOTED, which is as many as the server takes, is not taken, and
//   says so in `sentences`, which stand until the next of these, as the tray's
//   do;
// - answer() is what the user writes under a thing, and accept() puts what the
//   agent suggests there;
// - remove() takes a thing out, and returns what the user wrote under it, for
//   the message's own words. A suggestion that nobody changed goes with it;
// - take() hands over what goes with the message being sent. A thing that asks
//   and has no answer yet stays;
// - giveBack() puts back what a message quoted, before what has been quoted
//   since, and returns what was written under those there is no room for.
//
// A message on its way is the same things, each with its answer. Its text is
// the user's record, made of them and of the user's own words by textOf(), and
// what the server is told of them is quotesOf(): nothing reads a quote out of
// the text again. What is quoted is plain text and the message is Markdown, so
// the line that quotes it is lib/markdown.ts's to write, which draws it as it was
// asked; the user's own words, an answer among them, stand in the text as they
// were typed.

import { reactive } from 'vue'
import type { Quote } from './api'
import type { Panel } from './dashboard'
import { isQuoted, quotationOf } from './markdown'
import type { OutputFacts } from './outputs'
import { W } from './words'

// The file a thing is about, by what the server tells of it, and its picture,
// by the address of its bytes, or null for none. What opens it is made where it
// is drawn (lib/outputs.ts, fileFrom()).
export interface QuotedFile extends OutputFacts {
  picture: string | null
}

export interface Quoted {
  // What tells it from every other thing: its panel's ID, and its number there.
  panel: string
  number: number
  // What tells it from itself before it changed, or null where it has none.
  revision: number | null
  words: string
  file: QuotedFile | null
  // What it asks, with the answer the agent suggests, or null where it asks
  // nothing.
  asks: { suggestion: string | null } | null
  // What stands under it as its answer; and the suggestion that was put there,
  // whatever has become of it since, or null where none was.
  answer: string
  accepted: string | null
}
export type QuotedId = Pick<Quoted, 'panel' | 'number'>

// The most things a message quotes, as the server has it.
export const MOST_QUOTED = 10

export const isSameThing = (one: QuotedId, other: QuotedId): boolean => one.panel === other.panel && one.number === other.number

// The thing of a panel that has a number, as the panel holds it now, not
// answered; or null where it has none.
export function quotedOf({ id, blocks }: Pick<Panel, 'id' | 'blocks'>, number: number): Quoted | null {
  const asked = blocks.flatMap((block) => (block.kind === 'questions' ? block.items : [])).find((each) => each.number === number)
  if (!asked) return null
  const { revision, question, suggestion, file: path, fileName: name, mediaType, bytes, changed, picture } = asked
  return { panel: id, number, revision, words: question, file: name === null ? null : { name, path, mediaType, bytes, changed, picture }, asks: { suggestion }, answer: '', accepted: null }
}

// Those of the things quoted that a panel still holds as they were quoted: one
// that has changed since is another thing.
export const heldAsQuoted = (things: readonly Quoted[], panel: Pick<Panel, 'id' | 'blocks'>): Quoted[] =>
  things.filter((thing) => thing.panel === panel.id && quotedOf(panel, thing.number)?.revision === thing.revision)

const isAnswered = ({ answer }: Quoted) => answer.trim() !== ''
// Whether a thing goes with the message as it stands.
const goes = (thing: Quoted) => thing.asks === null || isAnswered(thing)

// The text of a message: each thing that goes with it as a line that quotes it,
// over its answer; and the user's own words, which are the whole of one that
// quotes nothing, as they are. An answer that begins as a quotation does has an
// empty line over it, or its first lines would be read as more of the question.
export function textOf(things: readonly Quoted[], words: string): string {
  const said = things.filter(goes).map((thing) => {
    const answer = thing.answer.trim()
    return [quotationOf(thing.words), answer].filter(Boolean).join(isQuoted(answer) ? '\n\n' : '\n')
  })
  return said.length ? [...said, words.trim()].filter(Boolean).join('\n\n') : words
}

// What the server is told of the things that go with a message.
export const quotesOf = (things: readonly Quoted[]): Quote[] =>
  things.filter(goes).map(({ panel, number, revision }) => (revision === null ? { panel, number } : { panel, number, revision }))

// What the user wrote under a thing, or "" where that is nothing, or only what
// the agent suggested.
const wordsLeft = (thing: Quoted) => (isAnswered(thing) && thing.answer !== thing.accepted ? thing.answer : '')

// A thing quoted twice, as it was quoted last, with both answers, the earlier
// first.
function joined(earlier: Quoted, later: Quoted): Quoted {
  const answered = [earlier, later].filter(isAnswered)
  return { ...later, answer: answered.map(({ answer }) => answer).join('\n'), accepted: answered.length === 1 ? answered[0].accepted : null }
}

export function createQuoted() {
  const state = reactive({ things: [] as Quoted[], sentences: [] as string[] })
  const placeOf = (id: QuotedId) => state.things.findIndex((each) => isSameThing(each, id))
  const thingOf = (id: QuotedId) => state.things.find((each) => isSameThing(each, id))

  function say(sentence: string | null): void {
    state.sentences = sentence === null ? [] : [sentence]
  }

  function quote(thing: Quoted): void {
    const at = placeOf(thing)
    if (at < 0) {
      const hasRoom = state.things.length < MOST_QUOTED
      say(hasRoom ? null : W.dashboard.tooManyQuoted(MOST_QUOTED))
      if (hasRoom) state.things.push({ ...thing })
      return
    }
    const { revision, answer, accepted } = state.things[at]
    if (revision === thing.revision) return
    say(null)
    state.things[at] = { ...thing, answer, accepted }
  }

  function answer(id: QuotedId, words: string): void {
    const thing = thingOf(id)
    if (thing) thing.answer = words
  }

  function accept(id: QuotedId): void {
    const thing = thingOf(id)
    if (thing?.asks?.suggestion) thing.answer = thing.accepted = thing.asks.suggestion
  }

  function remove(id: QuotedId): string {
    const at = placeOf(id)
    if (at < 0) return ''
    const [thing] = state.things.splice(at, 1)
    say(null)
    return wordsLeft(thing)
  }

  // Whether there is an answer to send.
  const hasAnswer = (): boolean => state.things.some(isAnswered)

  function take(): Quoted[] {
    const taken = state.things.filter(goes)
    state.things = state.things.filter((thing) => !goes(thing))
    say(null)
    return taken
  }

  function giveBack(things: readonly Quoted[]): string {
    const since = state.things
    const all = [
      ...things.map((thing) => joined(thing, since.find((each) => isSameThing(each, thing)) ?? { ...thing, answer: '' })),
      ...since.filter((each) => !things.some((thing) => isSameThing(each, thing))),
    ]
    state.things = all.slice(0, MOST_QUOTED)
    const over = all.slice(MOST_QUOTED)
    if (over.length) say(W.dashboard.tooManyQuoted(MOST_QUOTED))
    return over.map(wordsLeft).filter(Boolean).join('\n')
  }

  return { state, say, quote, answer, accept, remove, hasAnswer, take, giveBack }
}
