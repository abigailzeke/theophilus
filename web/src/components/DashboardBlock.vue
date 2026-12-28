<script setup lang="ts">
// DashboardBlock: one block of a panel, given to the kit's part for its
// kind, in words: its times by this device's clock and calendar from `now`,
// its share in percent, and what is suggested in a question, or a reason
// given alone, as `agent`'s, the agent's name, or "" where it is not known.
// It knows the block, and not whose it is.
//
// An opened panel draws each of its blocks whole. A tile draws one in part:
// of a list or of questions, the first `most`, each of them in short, and
// a row that says how many more there are, and of what, and by `more` that it
// was pressed. `count` is how many things in the panel wait for the user, as
// its source counts them, or null: where they are more than the block holds,
// that row counts the rest of those.
//
// Of a day in rows a tile draws the part that lib/schedule.ts gives of it, two of
// its things in the room of one of those `most` rows, or one, of two lines, where
// the tile is too `narrow` for its text: from what was next as the panel was
// `asked` for, so that nothing moves under a reader as the clock goes. What is
// under way is said by the clock, as `now` is given. An opened panel has it whole,
// under the name of the day, with how many more there are than it is given.
//
// With `takesReplies`, for whoever does something with one, a question can
// be pressed, which `reply` says with its number, whether it is only asked or
// is quoted already; without it, nothing in a question is a control. `quoted`
// is the numbers, of this block's panel alone, of those that stand in the
// message being written, since another panel's questions have the same
// numbers. `old` is of a panel that could not be read again, whose status is
// then in grey, and of whose day nothing is said to be under way, since each is
// a claim about now.
//
// With `opens`, for an opened panel, an item of a list that is a file under
// outputs/, whosever list it is, is drawn as one: a link to its bytes, with its
// picture or the icon of its kind, and its kind and its size in place of its
// time; or, where the server says that it does not open, no link, and why. A
// press opens it as one on a file anywhere else does, by lib/open.ts's
// pressed(): a picture is to be viewed and Markdown or text read, which `view`
// and `read` say with the file, and any other goes where shared() sends it,
// its row saying so where its bytes could not be read, until the next press.
// The row has the focus as it is pressed, which a tap gives to nothing in Safari
// on a phone, so that whatever opens over it can give that back. An item that
// has neither what it opens by nor why it does not is read as any other, and so
// is every file without `opens`, as on a tile, whose press opens the panel.
import { FileTextIcon, FileXIcon, ImageIcon } from '@lucide/vue'
import { computed, ref } from 'vue'
import { BlockList, BlockMeter, BlockPairs, BlockQuestions, BlockSchedule, BlockStatus, BlockText, type BlockItem, type BlockQuestion, type BlockScheduled } from '@/components/ui/block'
import { shareReading } from '../lib/context'
import { inTurn, moreAfter, type Block, type ListedItem, type Question, type ScheduleBlock, type Scheduled } from '../lib/dashboard'
import { factsOf, refusalOf, unopenedOf } from '../lib/file-words'
import { isPicture, type AttachedFile } from '../lib/files'
import { momentWords, type Moment } from '../lib/moments'
import { pressed, readied } from '../lib/open'
import { fileFrom } from '../lib/outputs'
import { beginsAs, dayAlone, endsAs, groupOf, isSameDay, isUnderWay, partOf } from '../lib/schedule'
import { W, endsSentence, isolated } from '../lib/words'

const props = withDefaults(defineProps<{ block: Block; now: Date; agent: string; most?: number; count?: number | null; takesReplies?: boolean; quoted?: readonly number[]; old?: boolean; asked?: Date; narrow?: boolean; opens?: boolean }>(), { count: null, quoted: () => [] })
const emit = defineEmits<{ reply: [number: number]; view: [file: AttachedFile]; read: [file: AttachedFile]; more: [] }>()

const when = (moment: Moment) => momentWords(moment, props.now, W.dashboard)

// A row of a list, with the object it opens by where it is a file that opens.
interface Row extends BlockItem {
  opened?: AttachedFile
}

// A row's last line: when it is, and its detail; or, where it has a note
// alone, that note, either isolated from the time before it. A note beside
// a detail is a line of its own.
function plainRow({ title, note, detail, time, picture, tone, file }: ListedItem): Row {
  const last = detail ?? note
  return { key: file?.path, title, picture, tone, note: detail === null ? null : note, facts: time && last !== null ? [when(time), isolated(last)].join(W.dashboard.between) : time ? when(time) : last }
}

// The file whose bytes could not be read to be shared at the last press, by its
// path, or null.
const unopened = ref<string | null>(null)

// The row of a file that opens, or that the server says does not, or null for
// any other item. Its last line is the file's own, so that a note and a detail
// share the one above, each isolated from the other.
function fileRow({ title, note, detail, picture, tone, file, refused }: ListedItem): Row | null {
  const besides = [note, detail].filter((words) => words !== null)
  const said = { key: file?.path, title, tone, note: besides.length > 1 ? besides.map(isolated).join(W.dashboard.between) : besides[0] }
  if (refused !== null) return { ...said, icon: FileXIcon, lost: true, facts: refusalOf(refused) }
  const opened = file && fileFrom(file)
  return opened && { ...said, opened, picture, icon: isPicture(opened) ? ImageIcon : FileTextIcon, href: opened.address, facts: factsOf(opened), error: opened.id === unopened.value ? unopenedOf(opened.name) : null }
}
const row = (item: ListedItem): Row => (props.opens && fileRow(item)) || plainRow(item)

function open(event: MouseEvent, { opened }: Row) {
  ;(event.currentTarget as HTMLElement).focus({ preventScroll: true, focusVisible: event.detail === 0 })
  unopened.value = null
  void pressed(event, opened!, { view: (file) => emit('view', file), read: (file) => emit('read', file) }).then((isRead) => {
    if (!isRead) unopened.value = opened!.id
  })
}

// The rows made of a block: the same as before, and not a copy of them, while
// the block is the one read and they say the same, however often it is drawn
// again, so that they are new to the kit's part, which then tries a lost
// picture again, when they were read again.
interface Made<T> {
  of: Block
  items: T[]
}
const madeOf = <T>(items: T[], before?: Made<T>): Made<T> => (before?.of === props.block && JSON.stringify(before.items) === JSON.stringify(items) ? before : { of: props.block, items })

const rows = computed<Made<Row>>((before) => madeOf(props.block.kind === 'list' ? props.block.items.map(row) : [], before))

// A question in words, with the name of the file it is about, and how it
// stands.
function asked({ number, asks, question, suggestion, why, fileName, picture, answered }: Question): BlockQuestion {
  const suggested = suggestion === null ? null : { by: W.dashboard.suggests(props.agent), words: suggestion, stop: endsSentence(suggestion) ? '' : '.', why }
  const reason = suggestion === null && why !== null ? { by: W.dashboard.says(props.agent), words: why } : null
  const state = answered ? 'answered' : props.quoted.includes(number) ? 'quoted' : 'asked'
  const stands = { asked: null, quoted: W.dashboard.quoted, answered: [W.dashboard.answered, W.dashboard.waitingFor(props.agent)].join(W.dashboard.between) }[state]
  return { number, says: W.dashboard.asks[asks], question, suggestion: suggested, reason, file: fileName, picture, state, stands, reply: props.takesReplies ? W.dashboard.reply(question) : null }
}

// The questions, those that wait before those answered.
const inOrder = computed(() => (props.block.kind === 'questions' ? inTurn(props.block.items) : []))
const questions = computed<Made<BlockQuestion>>((before) => madeOf(inOrder.value.map(asked), before))

// What a block shown in part is given besides: how many of its rows are
// shown, and what the row under them says: how many more there are, those
// answered apart, and how many of the rest are answered.
const part = computed(() => {
  const { most, block, count } = props
  if (most === undefined || (block.kind !== 'list' && block.kind !== 'questions')) return {}
  const answeredAmong = (items: readonly Question[]) => items.filter(({ answered }) => answered).length
  const more = moreAfter(most, block.items.length - answeredAmong(inOrder.value), count)
  const answered = answeredAmong(inOrder.value.slice(most))
  const said = [more && W.dashboard.moreOf[block.kind](more), answered && (more ? W.dashboard.answeredCount(answered) : W.dashboard.questionsAnswered(answered))]
  return { most, rest: said.filter(Boolean).join(W.dashboard.between), onMore: () => emit('more') }
})

// A thing of a day in words. In its hour's place, on a tile, whose rows are under
// no title, one with no hour has the day, and is heard by its group's; opened, it
// has nothing there, since its group's title is over it, unless it ends at a
// time that is to be said, which the day then stands over.
const dayOf = (date: Date) => (isSameDay(date, props.now) ? { drawn: W.dashboard.today, heard: W.dashboard.today } : dayAlone(date))
function scheduled(block: ScheduleBlock, item: Scheduled): BlockScheduled {
  const { number, title, done } = item
  const { stands: says, spoken } = W.dashboard
  const isShort = props.most !== undefined
  const [begins, ends, group] = [beginsAs(block, item), endsAs(block, item), isShort ? groupOf(block, item) : null]
  const from = begins ?? (isShort || ends ? dayOf(block.day.date) : null)
  const heard = from && (ends ? spoken.fromTo(from.heard, ends.heard) : begins || group === null ? from.heard : isolated(group))
  const stands = done ? 'done' : !props.old && isUnderWay(item, props.now) ? 'now' : null
  return { number, title, when: from?.drawn ?? null, until: ends?.drawn, spoken: heard === null ? '' : spoken.before(heard), stands, says: stands ? says[stands] : '' }
}

// A day in rows, as a tile draws a part of it, or whole.
function dayInRows(block: ScheduleBlock) {
  const { most, narrow, now, asked = now } = props
  const D = W.dashboard
  if (most !== undefined) {
    const { shown, left, done } = partOf(block, narrow ? most : most * 2, asked)
    const said = [left && D.moreOf.schedule(left), done && (left ? D.doneCount(done) : D.itemsDone(done))]
    return { short: true, stacked: narrow, groups: [{ items: shown.map((item) => scheduled(block, item)) }], rest: said.filter(Boolean).join(D.between), onMore: () => emit('more') }
  }
  const groups = block.groups.map(({ title, items }) => ({ title, items: items.map((item) => scheduled(block, item)) }))
  const notGiven = block.total - groups.reduce((sum, { items }) => sum + items.length, 0)
  return { title: dayTitle(when(block.day), block.day.date), groups, rest: notGiven ? D.notGiven(notGiven) : '' }
}

// The name of a day over it: beside its date where that is not all its name says.
function dayTitle(named: string, date: Date): string {
  const { today, yesterday, tomorrow, dayNamed } = W.dashboard
  if (named !== today && named !== yesterday && named !== tomorrow) return named
  const weekday = new Intl.DateTimeFormat('en-GB', { weekday: 'long' }).format(date)
  return dayNamed(named, `${weekday} ${dayAlone(date).heard}`)
}

// A status's second line: a row of what is said of a time and the time; or,
// where it has only one of them, that one as a line.
const second = (note: string | null, time: Moment | null) =>
  note !== null && time ? { pairs: [{ name: note, value: when(time) }] } : { line: note ?? (time ? when(time) : undefined) }

const drawn = computed(() => {
  const block = props.block
  switch (block.kind) {
    case 'text':
      return { part: BlockText, with: { text: block.text } }
    case 'list':
      return { part: BlockList, with: { items: rows.value.items, ...part.value, short: props.most !== undefined, onOpen: open, onReady: ({ opened }: Row) => readied(opened!) } }
    case 'questions':
      return { part: BlockQuestions, with: { items: questions.value.items, ...part.value, short: props.most !== undefined, onReply: (number: number) => emit('reply', number) } }
    case 'schedule':
      return { part: BlockSchedule, with: dayInRows(block) }
    case 'pairs':
      return { part: BlockPairs, with: { pairs: block.pairs.map(({ name, value }) => ({ name, value: typeof value === 'string' ? value : when(value) })) } }
    case 'meter':
      return { part: BlockMeter, with: { label: block.label, ...shareReading(block.share), pairs: block.resetsAt ? [{ name: W.dashboard.resets, value: when(block.resetsAt) }] : [] } }
    case 'status':
      return { part: BlockStatus, with: { label: W.dashboard.status, tone: props.old ? ('waiting' as const) : block.tone, text: block.text, ...second(block.note, block.time) } }
  }
})
</script>

<template>
  <component :is="drawn.part" v-bind="drawn.with" :data-testid="`block-${block.kind}`" />
</template>
