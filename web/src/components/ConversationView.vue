<script setup lang="ts">
// ConversationView: the conversation screen.
//
// Renders the open session's messages, oldest first, with the newest in
// view, below the earlier messages (muted, paged by "Show earlier
// messages"). Between sessions it shows a note on that session's memory
// update. Also renders day headings, message times, permission and
// failure notes, that a reply is being stopped, or why it was ended before it
// was whole, under what that is of (ReplyEnded), and the three
// dots of a reply on its way, which go as it is stopped. The agent's
// portrait and name appear once the start of the conversation is reached.
// Suggested answers appear under the first agent message; they fill
// MessageComposer and send nothing. Once the user has scrolled up, and is
// far from the end or something has arrived there since, the way back to the
// latest message stands over the conversation's foot (JumpToLatest).
//
// A message's files are drawn with it, in either direction (MessageFiles):
// hers above her words, and his after his. A picture opens in the viewer,
// and Markdown and text in the reader, which App.vue holds (`view`,
// `read`). Files dropped on the conversation go to the tray of the box to
// type in.
//
// A tap on a message shows its time and "View log", which opens the log of
// the user message it belongs to. A message of files alone shows its time
// always, once a reply has ended, and a tap on its time does the same,
// since a tap on a file opens the file. For keyboard and screen reader
// users, each message also has a focusable control, named by its time, that
// does the same. The control is not drawn; its focus ring is drawn round
// the message.
//
// Drawn as A draws a conversation: her messages in green tiles at the
// right, each one tile, its words drawn by UserText; the agent's replies in
// tiles at the left, from the column's edge as hers are from the other,
// with no portrait, since the top's says whose they are; each reply cut
// into tiles by ReplyText, with its time once; the App's own words in its
// outlined notes, centred and sealed.
import { CircleAlertIcon } from '@lucide/vue'
import { until, useDocumentVisibility, useTimeoutFn } from '@vueuse/core'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { Button } from '@/components/ui/button'
import { FieldError } from '@/components/ui/field'
import { TypingDots } from '@/components/ui/typing-dots'
import { store } from '../app'
import { useNow } from '../lib/clock'
import { buildEntries, earlierRuns, entryTime, type CardStanding, type Entry, type EarlierRun, type OpenedFrom } from '../lib/conversation'
import type { AttachedFile } from '../lib/files'
import { RING, toneClasses, toneOf } from '../lib/tiles'
import { useFollowing } from '../lib/following'
import { useLatest } from '../lib/latest'
import type { About } from '../lib/log'
import { replyTiles } from '../lib/markdown'
import { usePace } from '../lib/pace'
import { marksAcross, type Timed } from '../lib/timeline'
import type { Pending } from '../lib/store'
import { clockTime, dayKey, sessionWhen, timeOf } from '../lib/when'
import { endedLine, isolated, W } from '../lib/words'
import AgentPortrait from './AgentPortrait.vue'
import AgentTile from './AgentTile.vue'
import AppNote from './AppNote.vue'
import JumpToLatest from './JumpToLatest.vue'
import MessageFiles from './MessageFiles.vue'
import NoteLine from './NoteLine.vue'
import ReplyEnded from './ReplyEnded.vue'
import ReplyText from './ReplyText.vue'
import SuggestedAnswers from './SuggestedAnswers.vue'
import UserText from './UserText.vue'

const emit = defineEmits<{ confirmNames: []; whatHappened: [about: About, from: OpenedFrom]; answerWith: [words: string]; view: [file: AttachedFile]; read: [file: AttachedFile, card: HTMLElement] }>()

const state = store.state
const agent = computed(() => state.names?.agent ?? '')
const entries = computed(() => buildEntries(state.server, state.pending, state.notes, state.firstWords, state.answering, store.stopping()))
const scroller = ref<HTMLElement | null>(null)
const column = ref<HTMLElement | null>(null)
type Reply = Extract<Entry, { type: 'agent' }>
// How much of a reply arriving is sure, whatever the hold would keep back:
// all of it while a permission request waits, so that what the agent said
// before asking can be read while the request is decided; otherwise what
// the store has made sure. The server answers one message at a time, so a
// request that waits is the reply's.
const sureOf = (entry: Reply) => (state.requests.length ? entry.text.length : entry.sure)

// The current time for day headings and times, by the App's one clock,
// so "Today" becomes "Yesterday" at midnight.
const now = useNow()

// A's dress for the conversation's parts, each used in more than one
// place: a day's heading and its day; her tile's shape, its tone, and an
// earlier session's pale green, and the ring drawn round a message while
// its control has the keyboard's focus, being the tiles' own
// (lib/tiles.ts); the time under a message or a note, and the time of a
// message of files alone, a tap's target, its room under it reaching into
// the gap below; a message's menu, its time and View log, which stands no
// taller than the time it takes the place of, View log's target of 44
// reaching past its line, so that nothing moves when a tap opens it, and
// drawn above the tiles its target reaches over while it has the
// keyboard's focus, so that its ring shows whole; what stands under a message
// of hers, or a reply of his, and is no wider than its tile may be; and why a
// message has no reply, with its mark.
const DAY = 'mt-5 mb-2 self-center font-heading text-xs font-normal tracking-label text-muted-foreground'
const DAY_NAME = 'font-semibold text-foreground'
const USER_TILE = 'min-w-0 max-w-full rounded-tile px-3.5 py-2.5 text-base wrap-anywhere'
const STAMP = 'px-1 text-xs text-muted-foreground tabular-nums'
const TAPPED_STAMP = '-mb-3 pt-1 pb-3'
const MENU = 'flex items-center gap-1 pt-1'
const VIEW_LOG = '-my-3.5 px-3 text-sm focus-visible:relative focus-visible:z-1'
const UNDER_HERS = 'mt-1 max-w-[82%]'
const UNDER_HIS = 'mt-1 max-w-9/10'
const FAILURE = 'text-right text-sm font-medium'
const FAILURE_MARK = 'mr-1 inline size-icon-sm align-text-bottom'

// A message's time: as shown, to the minute, and as ISO 8601 for its time
// element.
function shownTime(entry: Entry): { text: string; iso: string } | null {
  const date = timeOf(entryTime(entry))
  return date ? { text: clockTime(date, undefined, false), iso: date.toISOString() } : null
}
// What a message is known by to what keeps the user's place
// (lib/following.ts): who sent it and when, which it keeps as its session ends
// and it is drawn again among the earlier ones. One with no time yet has none.
const placeOf = (entry: Entry) => (entryTime(entry) ? `${entry.type} ${entryTime(entry)}` : '')

// The earlier messages, above the open session's: muted, one run per
// session, with their own day headings and a time under every message,
// and nothing to tap, answer or resend. After each run, a note says what
// became of that session's memory update. If it failed, the note is the
// unsaved session's line with its Retry control, which is then not
// repeated at the end.
const runs = computed(() => earlierRuns(state.earlier?.messages ?? []))
// A session's state: failed if the unsaved sessions list it, otherwise as
// its page reported.
const standing = (run: EarlierRun) => {
  const unsaved = state.unsaved.find((session) => session.id === run.session)
  if (unsaved) return { consolidation: 'failed' as const, wrappedUpAt: unsaved.wrapped_up_at, wrappedUpBy: null }
  return state.earlier?.sessions[run.session] ?? null
}
// The session note's text: memory updated (by the user or automatically,
// when recorded), or being updated; otherwise null. When the server gave a
// valid time, it is shown under the note, as under a message.
const says = (run: EarlierRun) => {
  const held = standing(run)
  if (held?.consolidation === 'done') {
    if (held.wrappedUpBy === 'user') return W.earlier.keptByYou
    if (held.wrappedUpBy === 'schedule') return W.earlier.keptAutomatically
    return W.earlier.kept
  }
  if (held?.consolidation === 'pending') return W.earlier.taking
  return null
}
// Marks for every message and every session note with text, in drawn
// order: a day heading where a later day begins, and a time under each.
const marks = computed(() => {
  const items: Timed[] = []
  for (const run of runs.value) {
    for (const entry of run.entries) items.push({ entry })
    if (says(run)) {
      const at = standing(run)?.wrappedUpAt ?? null
      items.push({ plaque: { key: run.key, time: at && timeOf(at) ? at : null } })
    }
  }
  for (const entry of entries.value) items.push({ entry })
  return marksAcross(items, now.value)
})
const dayOf = (key: string) => marks.value.get(key)?.day ?? null
const stampOf = (key: string) => marks.value.get(key)?.stamp ?? null
// A session note's time as ISO 8601, for its time element.
const plaqueIso = (run: EarlierRun) => {
  const date = timeOf(standing(run)?.wrappedUpAt ?? null)
  return date ? date.toISOString() : undefined
}
const failedWhen = (run: EarlierRun) => {
  const at = standing(run)?.wrappedUpAt
  return at ? sessionWhen(at) : W.log.anUnknownTime
}
const failedHere = computed(() => new Set(runs.value.filter((run) => standing(run)?.consolidation === 'failed').map((run) => run.session)))
const unsavedAtEnd = computed(() => state.unsaved.filter((session) => !failedHere.value.has(session.id)))
// Whether there is an older page to load.
const more = computed(() => state.earlier !== null && state.earlier.before !== null)
// Whether to show suggested answers: the agent's first message is the only
// one and is complete, with no earlier messages and nothing sent since.
const suggesting = computed(() => {
  const [only, ...rest] = entries.value
  return only?.type === 'agent' && !rest.length && !only.streaming && !only.empty && !runs.value.length && !more.value && !state.pending.length
})

// The opening (portrait and name) marks the start of the conversation. It
// is not shown when only the open session's newest messages are shown
// (the server sends at most 1,000), or while older pages remain.
const opening = computed(() => state.server.length < 1000 && !more.value)
// Whether to show the empty-session line: not when there are earlier
// messages, and not while the server has yet to say whether there are
// (`renewing`).
const none = computed(() => !state.server.length && !state.pending.length && !state.firstWords && !runs.value.length && !state.renewing && state.shut === null && !state.behind)

// "Show earlier messages": the older page is inserted above, and what the
// reader is looking at stays where it is on screen (lib/following.ts), also
// where the view is hidden as the page arrives. While the page loads, the
// control is marked busy and ignores presses. It uses aria-disabled rather
// than disabled, so it keeps the focus.
const earlierSection = ref<HTMLElement | null>(null)
async function readEarlier() {
  if (state.earlier?.loading) return
  await addAbove(store.readEarlier)
  // When no older page remains, the control is removed: move the focus to
  // the earlier messages.
  if (!more.value && document.activeElement === document.body) earlierSection.value?.focus({ preventScroll: true })
}

// A message's time for its controls' accessible names: the time of day to
// the second, with the day when it is not today.
function messageWhen(time: string | null): string {
  const date = timeOf(time)
  if (!date) return W.log.anUnknownTime
  const seconds = clockTime(date)
  if (dayKey(date) === dayKey(now.value)) return seconds
  return `${sessionWhen(date.toISOString()).replace(/ at .*$/, '')} at ${seconds}`
}

// A message's first line, cut at 40 characters. It follows the time in the
// controls' names, so two messages sent in the same second can be told
// apart. A message of files and no words is named by its files' names,
// each isolated, as many of their characters as the 40 hold.
const FIRST = 40
function firstWords(text: string, files: readonly AttachedFile[] = []): string {
  if (!text.trim() && files.length) return firstNames(files)
  const line = [...(text.split('\n')[0] ?? '').trim()]
  return line.length > FIRST ? `${line.slice(0, FIRST).join('')}…` : line.join('')
}
function firstNames(files: readonly AttachedFile[]): string {
  const said: string[] = []
  let left = FIRST
  for (const file of files) {
    const name = [...file.name]
    if (left <= 0 || name.length > left) return `${[...said, ...(left > 0 ? [isolated(name.slice(0, left).join(''))] : [])].join(', ')}…`
    said.push(isolated(file.name))
    left -= name.length + 2
  }
  return said.join(', ')
}
// The files of her message a reply is about, which name the reply's
// control when her message has no words.
function aboutFiles(id: string): AttachedFile[] {
  const message = entries.value.find((each) => each.type === 'user' && each.about?.id === id)
  return message?.type === 'user' ? (message.files ?? []) : []
}
// Whether a message has words to draw in a tile of their own: a message of
// files alone has none.
const worded = (entry: Extract<Entry, { type: 'user' | 'agent' }>) => entry.text.trim() !== '' || !entry.files

// The pace of a reply's bubbles, while the user has it on in Settings
// (PauseSwitch, lib/pace.ts): a reply told to
// this device, to her last message from any, while the conversation is
// seen and nothing of his that is not words is drawn, a card or a request;
// and until it is asked to stop, or is ended, since nothing more of it is then
// to come.
// Reduced motion has no say in it: a wait moves nothing, and the dots that
// stand meanwhile are still by themselves (TypingDots).
const visibility = useDocumentVisibility()
const replyTo = (id: string) => entries.value.find((entry): entry is Reply => entry.type === 'agent' && entry.about?.id === id)
// Her last message, passing over any that failed: one the server never had
// is drawn below the server's own, whenever it was sent.
const lastSent = computed(() => entries.value.filter((entry) => entry.type === 'user').filter((entry) => entry.status !== 'failed').at(-1)?.about?.id)
// The message this device has on its way, by its ID, or null.
const asked = computed(() => state.pending.find((each) => each.status === 'sending' || each.status === 'streaming')?.id ?? null)
const pace = usePace({
  asked: () => asked.value,
  free: (id) =>
    state.names?.paced_bubbles === true &&
    visibility.value === 'visible' &&
    id === lastSent.value &&
    !state.requests.length &&
    !replyTo(id)?.files &&
    replyTo(id)?.ended === undefined &&
    store.stopping() !== id,
  cutOf: (id) => {
    const reply = replyTo(id)
    return reply ? { tiles: replyTiles(reply.text, !reply.streaming, sureOf(reply)), whole: !reply.streaming } : null
  },
})

// Whether more of a reply is to come: it is still being written, or some of
// it is held.
const arriving = (entry: Reply) => entry.streaming || pace.holding(entry.about?.id)
// Whether the three dots stand for what is to come, under the last of his
// that is drawn, his words or a card: not under a permission request, which
// says what the agent waits for, nor once it is being stopped.
const awaited = (entry: Reply) => arriving(entry) && !state.requests.length && !entry.stopping
// The status stands on the page, empty, for STOOD milliseconds before it is
// given words, also when the view is mounted in the middle of a reply: a
// screen reader may pass over a status that comes with its words in it, and
// Safari over one given them sooner.
const STOOD = 100
const stood = ref(false)
const { start: stand } = useTimeoutFn(() => (stood.value = true), STOOD, { immediate: false })
onMounted(stand)
// What the conversation's one status says of a message on its way: that it
// is being sent, and then that the agent is replying, to the reply's end,
// whatever comes and goes of the dots; and, from the press on Stop, that it is
// being stopped.
const coming = computed(() => {
  if (store.stopping() !== null) return W.ended.stopping
  if (entries.value.some((entry) => entry.type === 'user' && entry.status === 'sending')) return W.conversation.sending
  if (entries.value.some((entry) => entry.type === 'agent' && arriving(entry))) return W.conversation.replying(agent.value)
  return ''
})
// And then, where that reply was ended, why, by the line that is drawn of it:
// once, as it befalls, and until another is on its way. It is news on the device
// that sent the message and on the one that pressed Stop, and on no other, nor
// once the page is loaded again.
const told = ref<string | null>(null)
watch(
  [() => asked.value ?? store.stopping(), coming],
  ([now, words]) => {
    if (now !== null || words) told.value = now
  },
  { immediate: true },
)
const whyEnded = computed(() => {
  const id = told.value
  if (id === null) return ''
  const reply = replyTo(id)
  if (reply) return endedLine(reply.ended, true) ?? ''
  const message = entries.value.find((entry) => entry.type === 'user' && entry.about?.id === id)
  return (message?.type === 'user' && endedLine(message.ended, false)) || ''
})
const status = computed(() => (stood.value ? coming.value || whyEnded.value : ''))

// Files dragged over the conversation are taken, and dropped go to the
// tray of the box to type in.
function dragging(event: DragEvent) {
  if (!event.dataTransfer?.types.includes('Files')) return
  event.preventDefault()
  event.dataTransfer.dropEffect = 'copy'
}
function dropped(event: DragEvent) {
  const given = [...(event.dataTransfer?.files ?? [])]
  if (!given.length) return
  event.preventDefault()
  store.tray.add(given)
}

// Key of the message whose menu (its time and "View log") is open. One at
// a time.
const menu = ref<string | null>(null)
function toggleMenu(key: string) {
  menu.value = menu.value === key ? null : key
}
function whatHappened(about: About, key: string, reply: boolean) {
  menu.value = null
  emit('whatHappened', about, { control: `more-${key}`, about: about.id, reply })
}
// Toggles a message's menu on a tap, except on a link or button in it, or
// at the end of a text selection. A double click selects a word and undoes
// its first click's toggle; a triple click selects a paragraph and does
// nothing more.
let tapped: string | null = null
function tap(event: MouseEvent, entry: Entry) {
  if (entry.type === 'note' || !entry.about) return
  const target = event.target instanceof Element ? event.target : null
  if (target?.closest('a, button, summary')) return
  if (event.detail > 1) {
    if (event.detail === 2 && tapped === entry.key) toggleMenu(entry.key)
    tapped = null
    return
  }
  tapped = null
  const chosen = window.getSelection?.()
  const box = event.currentTarget instanceof Element ? event.currentTarget : null
  if (chosen && !chosen.isCollapsed && box && chosen.anchorNode && box.contains(chosen.anchorNode)) return
  toggleMenu(entry.key)
  tapped = entry.key
}

function act(pending: Pending | null, action: string | null) {
  if (!pending) return
  if (action === 'send_again') store.sendAgain(pending)
  else if (action === 'send_as_new') store.sendAsNew(pending)
  else if (action === 'confirm_names') emit('confirmNames')
}

function actionLabel(action: string | null): string {
  if (action === 'send_again') return W.failure.sendAgain
  if (action === 'send_as_new') return W.failure.sendAsNew
  if (action === 'confirm_names') return W.failure.confirmNames
  return ''
}

// Keeps the newest message in view as content arrives and as the view
// resizes, as when MessageComposer grows or the phone is rotated, unless the
// user has scrolled up to read (lib/following.ts); and offers the way back to
// it once something has arrived there since, or the user is far from it
// (lib/latest.ts), whose travel there is no scroll of the user's own.
const { shown: latestShown, see: seeLatest, travel: toLatest, travelling } = useLatest(scroller)
const { following, scrolled, changed, placed, toEnd, moveBy, addAbove } = useFollowing(scroller, column, seeLatest)
function onScroll() {
  if (!travelling()) scrolled()
}
// The control of the message a log was opened from: by the message it
// names, and by its id only where no such message is drawn, since a key
// can come to name another message, as `answering` does for the next
// reply from another device, or `s<index>` once the server's window moves.
function controlOf(control: string, message?: Omit<OpenedFrom, 'control'>): HTMLElement | null {
  const entry = message && entries.value.find((each) => each.type === (message.reply ? 'agent' : 'user') && each.about?.id === message.about)
  return (entry && document.getElementById(`more-${entry.key}`)) || document.getElementById(control)
}
// The way back from the log to the message it was opened from: the
// conversation's scroller alone is moved, once the view is mounted and
// before it is first drawn, so that the message's start stands at `edge`,
// the top's lower edge, or where none is given the scroller's own top;
// the focus goes to the message's control, and whether the conversation
// follows its end is read from the place reached, as a scroll would read
// it. Where the message has left the page, the view stays where it is and
// the focus goes to the conversation itself, which holds it with no ring
// until the focus moves on in the page: it is no focus target for a
// pointer, so that a press on a message leaves the focus where it was, in
// the box to type in among others. A request's dialog, or another window,
// taking the focus meanwhile is no move on: the conversation stays able
// to take it back when either gives it back. The focus has moved on when
// it went to an element outside a dialog, whatever the page then names as
// its focus; with no element to go to, when the page no longer names the
// conversation, since the window losing the focus leaves it named.
const holding = ref(false)
function letGo(event: FocusEvent) {
  const to = event.relatedTarget
  const kept = to instanceof Element ? to.closest('dialog') !== null : document.activeElement === scroller.value
  if (!kept) holding.value = false
}
function bringBack(find: () => { control: HTMLElement; place: HTMLElement } | null, at: (element: HTMLElement) => number) {
  void nextTick(() => {
    const element = scroller.value
    if (!element) return
    const found = find()
    if (!found) {
      holding.value = true
      void nextTick(() => element.focus({ preventScroll: true }))
      return
    }
    moveBy(found.place.getBoundingClientRect().top - at(element))
    found.control.focus({ preventScroll: true })
  })
}
function backTo(control: string, { message, edge }: { message?: Omit<OpenedFrom, 'control'>; edge?: () => number } = {}) {
  bringBack(
    () => {
      const found = controlOf(control, message)
      const place = found?.closest<HTMLElement>('[data-place]')
      return found && place ? { control: found, place } : null
    },
    (element) => (edge ? edge() : element.getBoundingClientRect().top),
  )
}
// The way back from the reader to the card it was opened from: the card
// stands again where it stood, as above, with the focus on it.
function standingOf(card: HTMLElement): CardStanding {
  return { file: card.dataset.card ?? '', top: card.getBoundingClientRect().top }
}
function backToCard({ file, top }: CardStanding) {
  bringBack(() => {
    const card = [...(scroller.value?.querySelectorAll<HTMLElement>('[data-card]') ?? [])].find((each) => each.dataset.card === file)
    return card ? { control: card, place: card } : null
  }, () => top)
}
defineExpose({ backTo, standingOf, backToCard })
const last = computed(() => {
  // The newest entry, and the newest message, which notes may follow and which
  // changes over them.
  const newest = entries.value.at(-1)
  const entry = newest?.type === 'note' ? entries.value.filter((each) => each.type !== 'note').at(-1) : newest
  const said = !entry
    ? ''
    : entry.type === 'user'
      ? `${entry.text.length}:${entry.status}:${entry.failure?.sentence ?? ''}:${entry.stopping}:${entry.ended ?? ''}`
      : entry.type === 'agent'
        ? `${entry.text.length}:${entry.sure ?? ''}:${entry.files?.length ?? 0}:${entry.streaming}:${pace.drawn(entry.about?.id)}:${entry.stopping}:${entry.ended ?? ''}`
        : ''
  // Includes the newest earlier message and its session's state. Older
  // pages are inserted above, so they change neither and never move the
  // view.
  const earlierMessages = state.earlier?.messages ?? []
  const newestEarlier = earlierMessages[earlierMessages.length - 1]
  const newestStanding = newestEarlier ? state.earlier?.sessions[newestEarlier.session] : undefined
  const earlierSaid = newestEarlier ? `${newestEarlier.time}:${newestStanding?.consolidation ?? ''}:${newestStanding?.wrappedUpAt ?? ''}` : ''
  return `${entries.value.length}:${state.unsaved.length}:${JSON.stringify(state.unsavedSentence)}:${earlierSaid}:${newest?.key ?? ''}:${said}`
})
watch(last, async () => {
  await nextTick()
  changed()
})
// As a session ends, here, on another device or as a day starts, its messages
// are drawn again as an earlier one's, more tightly, above whoever has scrolled
// up to read one of them. This runs before they are. On the device that ended
// it every message leaves the page first, until the server has given the newest
// of them again. Where what the user read is not among those that are there
// then, nothing is left to stay with, and they are shown the latest.
watch(
  () => state.session,
  async () => {
    if (following.value) return
    const left = await addAbove(async (adding) => {
      adding()
      await until(() => state.renewing && state.earlier === null).toBe(false)
    })
    if (left) toEnd()
  },
)
// A conversation that could not be read opens at its latest message once it
// can be, as when the App opens, wherever the user had scrolled it: none of
// what they were reading was left to stay with.
watch(
  () => state.shut !== null,
  async (shut) => {
    if (shut) return
    await nextTick()
    toEnd()
  },
)
// Sending a message scrolls to the end.
watch(
  () => state.pending.length,
  async (now, before) => {
    if (now <= before) return
    await nextTick()
    toEnd()
  },
)
</script>

<template>
  <main
    ref="scroller"
    data-testid="conversation-view"
    :tabindex="holding ? -1 : undefined"
    class="flex min-h-0 flex-auto flex-col overflow-x-hidden overflow-y-auto overscroll-contain [overflow-anchor:none]"
    :class="{ 'outline-none': holding }"
    :aria-label="W.conversation.label"
    @scroll.passive="onScroll"
    @blur="letGo"
    @dragover="dragging"
    @drop="dropped"
  >
    <!-- The column: at its foot while the conversation is short, so that
         the newest message sits just above the box. On a phone it begins 8
         further down than on a tablet, which repays the 8 the top's row
         gave up when it came down from 52, the name over two lines, to a
         control's target: what the conversation begins with stands where it
         stood. No token is that 8. -->
    <div
      ref="column"
      class="mx-auto mt-auto flex w-full max-w-column flex-col gap-1 pt-6 pr-[max(--spacing(4),env(safe-area-inset-right))] pb-2 pl-[max(--spacing(4),env(safe-area-inset-left))] md:pr-[max(--spacing(6),env(safe-area-inset-right))] md:pl-[max(--spacing(6),env(safe-area-inset-left))] md:pt-4 md:pointer-fine:pt-6"
    >
      <div v-if="opening" data-testid="opening" class="mt-6 mb-2 flex flex-col items-center gap-3 text-center">
        <AgentPortrait :name="agent" size="opening" />
        <p data-testid="opening-name" class="max-w-full text-xl font-semibold wrap-anywhere"><bdi>{{ agent }}</bdi></p>
      </div>
      <div v-if="more" data-testid="earlier-more" class="mt-2 mb-1 flex flex-col items-center gap-2">
        <Button
          id="earlier-messages"
          variant="outline"
          type="button"
          :aria-disabled="state.earlier?.loading ? 'true' : undefined"
          :aria-busy="state.earlier?.loading ? 'true' : 'false'"
          @click="readEarlier"
        >
          {{ W.earlier.more }}
        </Button>
        <FieldError v-if="state.earlier?.sentence" data-testid="unsaved-sentence" class="justify-center text-center">{{ state.earlier.sentence }}</FieldError>
      </div>
      <section v-if="runs.length" ref="earlierSection" data-testid="earlier" class="flex flex-col gap-1 focus:outline-none" :aria-label="W.earlier.label" tabindex="-1">
        <template v-for="run in runs" :key="run.key">
          <template v-for="entry in run.entries" :key="entry.key">
            <h2 v-if="dayOf(entry.key)" data-testid="day" :class="DAY">
              <b :class="DAY_NAME">{{ dayOf(entry.key)?.label }}</b>&ensp;<span>{{ dayOf(entry.key)?.time }}</span>
            </h2>
            <div v-if="entry.type === 'user'" data-testid="user-message" :data-place="placeOf(entry)" class="flex min-w-0 flex-col items-end">
              <div data-testid="message-row" class="flex min-w-0 max-w-[82%] flex-col items-end gap-1">
                <span v-if="entry.files" data-testid="message-sender" class="sr-only">{{ W.conversation.you }}: </span>
                <MessageFiles v-if="entry.files" :files="entry.files" side="user" quiet @view="(file) => emit('view', file)" @read="(file, card) => emit('read', file, card)" />
                <div v-if="worded(entry)" data-testid="message-text" :class="[USER_TILE, toneClasses(toneOf('user', true))]"><span v-if="!entry.files" class="sr-only">{{ W.conversation.you }}: </span><UserText :text="entry.text" quiet /></div>
              </div>
              <p v-if="stampOf(entry.key)" data-testid="stamp" :class="[STAMP, 'pt-1']"><time :datetime="shownTime(entry)?.iso">{{ stampOf(entry.key) }}</time></p>
              <ReplyEnded :ended="entry.ended" side="user" :class="UNDER_HERS" />
            </div>
            <div v-else-if="entry.type === 'agent'" data-testid="agent-message" :data-place="placeOf(entry)" class="flex min-w-0 flex-col items-start">
              <div data-testid="message-row" class="flex min-w-0 max-w-9/10">
                <div data-testid="message-text" class="flex min-w-0 flex-col gap-1">
                  <span class="sr-only"><bdi>{{ agent }}</bdi>: </span>
                  <ReplyText v-if="worded(entry)" :text="entry.text" quiet />
                  <MessageFiles v-if="entry.files" :files="entry.files" side="agent" quiet @view="(file) => emit('view', file)" @read="(file, card) => emit('read', file, card)" />
                </div>
              </div>
              <p v-if="stampOf(entry.key)" data-testid="stamp" :class="[STAMP, 'pt-1']"><time :datetime="shownTime(entry)?.iso">{{ stampOf(entry.key) }}</time></p>
              <ReplyEnded :ended="entry.ended" side="agent" :class="UNDER_HIS" />
            </div>
          </template>
          <div v-if="says(run)" data-testid="session-end" class="flex flex-col items-center">
            <h2 v-if="dayOf(run.key)" data-testid="day" :class="DAY">
              <b :class="DAY_NAME">{{ dayOf(run.key)?.label }}</b>&ensp;<span>{{ dayOf(run.key)?.time }}</span>
            </h2>
            <AppNote as="p" data-testid="session-says" data-place class="mt-3 mb-1" says="note-says">{{ says(run) }}</AppNote>
            <p v-if="stampOf(run.key)" data-testid="stamp" :class="STAMP"><time :datetime="plaqueIso(run)">{{ stampOf(run.key) }}</time></p>
          </div>
          <AppNote
            v-else-if="standing(run)?.consolidation === 'failed'"
            data-testid="session-unsaved"
            data-place
            class="my-3"
            tone="warning"
            says="unsaved-says"
            role="status"
          >
            <template #after>
              <FieldError v-if="state.unsavedSentence[run.session]" data-testid="unsaved-sentence" class="justify-center text-center">{{ state.unsavedSentence[run.session] }}</FieldError>
              <Button
                data-testid="unsaved-retry"
                variant="outline"
                type="button"
                class="mt-2 text-foreground"
                :disabled="state.unsavedBusy[run.session]"
                @click="store.retryUnsaved({ id: run.session, wrapped_up_at: standing(run)?.wrappedUpAt ?? '' }, failedWhen(run))"
              >
                {{ state.unsavedBusy[run.session] ? W.unsaved.retrying : W.unsaved.retry }}
              </Button>
            </template>
            <template #default>{{ W.unsaved.line(failedWhen(run)) }}</template>
          </AppNote>
        </template>
      </section>
      <AppNote v-if="state.server.length >= 1000" as="p" data-testid="newest-note" data-place class="my-3" says="note-says">{{ W.conversation.newest }}</AppNote>
      <AppNote v-if="none" as="p" data-testid="conversation-none" data-place class="my-3">{{ W.conversation.none }}</AppNote>
      <template v-for="entry in entries" :key="entry.key">
        <h2 v-if="entry.type !== 'note' && dayOf(entry.key)" data-testid="day" :class="DAY">
          <b :class="DAY_NAME">{{ dayOf(entry.key)?.label }}</b>&ensp;<span>{{ dayOf(entry.key)?.time }}</span>
        </h2>
        <div v-if="entry.type === 'user'" data-testid="user-message" :data-place="placeOf(entry)" class="mt-3 flex min-w-0 flex-col items-end" @keydown.esc="menu = null">
          <div data-testid="message-row" class="group/message relative flex min-w-0 max-w-[82%] flex-col items-end gap-1">
            <button
              v-if="entry.about"
              :id="`more-${entry.key}`"
              data-testid="message-more"
              class="sr-only top-0"
              type="button"
              :aria-label="W.log.moreAboutMessage(messageWhen(entry.about.time), firstWords(entry.about.text, entry.files))"
              :aria-expanded="menu === entry.key ? 'true' : 'false'"
              :aria-controls="`menu-${entry.key}`"
              @click="toggleMenu(entry.key)"
            ></button>
            <span v-if="entry.files" data-testid="message-sender" class="sr-only">{{ W.conversation.you }}: </span>
            <MessageFiles v-if="entry.files" :files="entry.files" side="user" ring @view="(file) => emit('view', file)" @read="(file, card) => emit('read', file, card)" />
            <div
              v-if="worded(entry)"
              data-testid="message-text"
              :class="[USER_TILE, 'rounded-tr-tile-tail', toneClasses('user'), RING]"
              @click="tap($event, entry)"
            >
              <span v-if="!entry.files" class="sr-only">{{ W.conversation.you }}: </span><UserText :text="entry.text" />
            </div>
          </div>
          <div v-if="entry.about && menu === entry.key" :id="`menu-${entry.key}`" data-testid="message-menu" :class="MENU">
            <time v-if="shownTime(entry)" data-testid="stamp" :class="STAMP" :datetime="shownTime(entry)?.iso">{{ shownTime(entry)?.text }}</time>
            <Button variant="ghost" type="button" :class="VIEW_LOG" @click="whatHappened(entry.about, entry.key, false)">{{ W.log.whatHappened }}</Button>
          </div>
          <!-- A message of files alone: its time always, which a tap opens
               as a tap on words would, since a tap on its files opens them. -->
          <p v-else-if="entry.about && !worded(entry)" data-testid="stamp" :class="[STAMP, TAPPED_STAMP]" @click="tap($event, entry)">
            <time :datetime="shownTime(entry)?.iso">{{ stampOf(entry.key) ?? shownTime(entry)?.text }}</time>
          </p>
          <p v-else-if="stampOf(entry.key)" data-testid="stamp" :class="[STAMP, 'pt-1']"><time :datetime="shownTime(entry)?.iso">{{ stampOf(entry.key) }}</time></p>
          <p v-if="entry.status === 'sending' && !entry.stopping" data-testid="message-status" :class="[STAMP, 'pt-1']">{{ W.conversation.sending }}</p>
          <ReplyEnded :ended="entry.ended" :stopping="entry.stopping" side="user" :class="UNDER_HERS" />
          <!-- An alarm as it befalls this device's own message. Why one was
               ended is said over it, and is the status's to say. -->
          <div v-if="entry.failure" data-testid="message-failure" :data-state="entry.status === 'waiting' ? 'waiting' : undefined" :class="['flex max-w-[82%] flex-col items-end gap-2', entry.failure.sentence === null ? 'mt-2' : 'mt-1']" :role="entry.failure.sentence === null ? undefined : 'alert'">
            <p v-if="entry.failure.sentence !== null" :class="[FAILURE, entry.status === 'waiting' ? 'text-warning' : 'text-destructive']">
              <CircleAlertIcon :class="FAILURE_MARK" aria-hidden="true" />{{ entry.failure.sentence }}
            </p>
            <Button v-if="entry.failure.action && entry.status === 'failed'" variant="outline" type="button" :disabled="state.streaming" @click="act(entry.pending, entry.failure.action)">
              {{ actionLabel(entry.failure.action) }}
            </Button>
          </div>
        </div>
        <div v-else-if="entry.type === 'agent'" data-testid="agent-message" :data-place="placeOf(entry)" class="mt-3 flex min-w-0 flex-col items-start" @keydown.esc="menu = null">
          <div data-testid="message-row" class="group/message relative flex min-w-0 max-w-9/10">
            <!-- One reply, one message to a screen reader, however many
                 tiles it is drawn in; a tap on any of them is a tap on it. -->
            <div
              data-testid="message-text"
              :class="['flex min-w-0 flex-initial flex-col gap-1 rounded-tile', RING]"
              :aria-busy="entry.empty ? undefined : arriving(entry) ? 'true' : 'false'"
              @click="tap($event, entry)"
            >
              <span class="sr-only"><bdi>{{ agent }}</bdi>: </span>
              <AgentTile v-if="entry.empty" data-testid="empty-reply" first class="self-start font-heading text-muted-foreground italic">{{ W.conversation.emptyReply }}</AgentTile>
              <ReplyText v-else-if="worded(entry)" :text="entry.text" :arriving="entry.streaming" :sure="sureOf(entry)" :more="!entry.files && awaited(entry)" :drawn="pace.drawn(entry.about?.id)" />
              <template v-if="entry.files">
                <MessageFiles :files="entry.files" side="agent" @view="(file) => emit('view', file)" @read="(file, card) => emit('read', file, card)" />
                <AgentTile v-if="awaited(entry)" data-testid="typing" aria-hidden="true" class="self-start"><TypingDots /></AgentTile>
              </template>
            </div>
            <button
              v-if="entry.about"
              :id="`more-${entry.key}`"
              data-testid="message-more"
              class="sr-only top-0"
              type="button"
              :aria-label="W.log.moreAboutReply(messageWhen(entry.about.time), firstWords(entry.about.text, aboutFiles(entry.about.id)))"
              :aria-expanded="menu === entry.key ? 'true' : 'false'"
              :aria-controls="`menu-${entry.key}`"
              @click="toggleMenu(entry.key)"
            ></button>
          </div>
          <div v-if="entry.about && menu === entry.key" :id="`menu-${entry.key}`" data-testid="message-menu" :class="MENU">
            <time v-if="shownTime(entry)" data-testid="stamp" :class="STAMP" :datetime="shownTime(entry)?.iso">{{ shownTime(entry)?.text }}</time>
            <Button variant="ghost" type="button" :class="VIEW_LOG" @click="whatHappened(entry.about, entry.key, true)">{{ W.log.whatHappened }}</Button>
          </div>
          <!-- A reply of files alone: its time once it has ended, which a
               tap opens as a tap on words would, since a tap on its files
               opens them. -->
          <p v-else-if="entry.about && !worded(entry) && !arriving(entry)" data-testid="stamp" :class="[STAMP, TAPPED_STAMP]" @click="tap($event, entry)">
            <time :datetime="shownTime(entry)?.iso">{{ stampOf(entry.key) ?? shownTime(entry)?.text }}</time>
          </p>
          <p v-else-if="stampOf(entry.key) && !arriving(entry)" data-testid="stamp" :class="[STAMP, 'pt-1']"><time :datetime="shownTime(entry)?.iso">{{ stampOf(entry.key) }}</time></p>
          <ReplyEnded :ended="entry.ended" :stopping="entry.stopping" side="agent" :class="UNDER_HIS" />
        </div>
        <NoteLine v-else data-place :note="entry.note" />
      </template>
      <SuggestedAnswers v-if="suggesting" @answer-with="(words: string) => emit('answerWith', words)" />
      <AppNote v-for="session in unsavedAtEnd" :key="session.id" data-testid="unsaved" data-place class="my-3" tone="warning" says="unsaved-says" role="status">
        <template #after>
          <FieldError v-if="state.unsavedSentence[session.id]" data-testid="unsaved-sentence" class="justify-center text-center">{{ state.unsavedSentence[session.id] }}</FieldError>
          <Button data-testid="unsaved-retry" variant="outline" type="button" class="mt-2 text-foreground" :disabled="state.unsavedBusy[session.id]" @click="store.retryUnsaved(session, sessionWhen(session.wrapped_up_at))">
            {{ state.unsavedBusy[session.id] ? W.unsaved.retrying : W.unsaved.retry }}
          </Button>
        </template>
        <template #default>{{ W.unsaved.line(sessionWhen(session.wrapped_up_at)) }}</template>
      </AppNote>
    </div>
    <!-- On the page, empty, before it is given words (STOOD). -->
    <p data-testid="conversation-status" class="sr-only" role="status">{{ status }}</p>
    <JumpToLatest :shown="latestShown" @jump="toLatest(placed)" />
  </main>
</template>
