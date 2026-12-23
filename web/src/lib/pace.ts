// The pace of a reply's bubbles, as a person sends a run of messages: the
// first is drawn as it comes, and each after it waits behind the three dots
// for a time set by its own length, counted from when the one before it last
// changed, as it was drawn or as it grew on screen, so that a tile that took
// as long to write waits no more. On trial, off unless the feature is on
// (lib/features.ts).
//
// Only the drawing waits. The reply is in the store as it arrives, and what
// is held is held here alone, as how many of its tiles may be drawn, never
// as a copy of its words.
//
// One reply is paced at a time, by the ID of the user's message it answers,
// which outlives every key the reply is drawn under. It is followed from
// before its first tile, while its tiles are free to wait, and let go for
// good, everything held then drawn at once and in order, as soon as they
// are not, or as another message is sent.

import { computed, onScopeDispose, reactive, watch } from 'vue'

// The pace, in milliseconds: a tile waits `tile`, and `sentence` more for
// each sentence in it, to `most`; and once the tiles of one reply have been
// held, each from when it came, for `reply` in all, the rest of it is drawn
// at once.
export const PACE = { tile: 600, sentence: 500, most: 2500, reply: 10000 } as const

// The sentences of some words, by the browser's own segmenter, or, in a
// browser that has none, by the marks and the lines that end one.
function sentencesOf(words: string): string[] {
  if (!('Segmenter' in Intl)) return words.split(/[.!?]+\s+|[。！？]+|\n/)
  const segmenter = new Intl.Segmenter(undefined, { granularity: 'sentence' })
  return [...segmenter.segment(words)].map(({ segment }) => segment)
}

// How long a tile waits, by the words of its HTML, as lib/markdown.ts gives
// it. Each line of a list or of code counts as a sentence.
export function waitOf(tile: string): number {
  const read = document.createElement('template')
  read.innerHTML = tile
  const count = sentencesOf(read.content.textContent).filter((sentence) => sentence.trim()).length
  return Math.min(PACE.tile + PACE.sentence * count, PACE.most)
}

// A reply as it stands now: its tiles, and whether it is whole.
export interface Cut {
  tiles: readonly string[]
  whole: boolean
}

export interface Paced {
  // The message sent from this device whose reply is on its way, or null.
  asked: () => string | null
  // Whether the tiles of the reply to a message may wait now.
  free: (id: string) => boolean
  // The reply to a message as it stands, or null before there is one.
  cutOf: (id: string) => Cut | null
}

export function usePace(given: Paced) {
  // The reply followed, by its message, and how many of its tiles may be
  // drawn.
  const state = reactive({ id: null as string | null, drawn: 1 })
  // The last tile drawn, as it stands, and when it came to stand so, or null
  // before the first.
  let last: { tile: string; at: number } | null = null
  // The hold of the tile that comes next: since when, and its timer.
  let wait: { began: number; timer: ReturnType<typeof setTimeout> } | null = null
  // How long the tiles of this reply have been held in all.
  let spent = 0

  const asked = computed(given.asked)
  const id = computed(() => state.id ?? asked.value)
  const free = computed(() => id.value !== null && given.free(id.value))
  const cut = computed(() => (id.value !== null && free.value ? given.cutOf(id.value) : null))

  function rest() {
    if (wait) clearTimeout(wait.timer)
    wait = null
  }
  function letGo() {
    rest()
    state.id = null
  }
  function follow(message: string) {
    state.id = message
    state.drawn = 1
    last = null
    spent = 0
  }

  function step() {
    if (state.id !== null && asked.value !== null && asked.value !== state.id) letGo()
    if (state.id !== null && !free.value) letGo()
    if (state.id === null && asked.value !== null && free.value && !cut.value?.tiles.length) follow(asked.value)
    if (state.id === null) return
    const drawn = cut.value?.tiles[state.drawn - 1]
    if (drawn !== undefined && drawn !== last?.tile) last = { tile: drawn, at: performance.now() }
    const next = cut.value?.tiles[state.drawn]
    if (next !== undefined) hold(next)
    // Nothing waits, and nothing more will: the reply is whole, or it
    // failed and there is none.
    else if (cut.value ? cut.value.whole : asked.value === null) letGo()
  }

  // Holds the next tile until its time has passed since the one before it
  // last changed, reckoned again as either grows, and draws it at once where
  // it has already.
  function hold(tile: string) {
    const now = performance.now()
    const began = wait?.began ?? now
    const due = Math.min((last?.at ?? now) + waitOf(tile), began + PACE.reply - spent)
    rest()
    if (due > now) wait = { began, timer: setTimeout(release, due - now, began) }
    else release(began)
  }
  function release(began: number) {
    wait = null
    last = null
    spent += performance.now() - began
    state.drawn += 1
    if (spent >= PACE.reply) letGo()
    else step()
  }

  watch([asked, free, cut], step, { immediate: true })
  onScopeDispose(rest)

  return {
    // How many tiles of the reply to a message may be drawn.
    drawn: (message: string | undefined): number => (message !== undefined && message === state.id ? state.drawn : Infinity),
    // Whether some of the reply to a message is held.
    holding: (message: string | undefined): boolean => message !== undefined && message === state.id && (cut.value?.tiles.length ?? 0) > state.drawn,
  }
}
