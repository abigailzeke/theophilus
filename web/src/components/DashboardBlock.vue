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
// With `takesReplies`, for whoever does something with one, a question can
// be pressed, which `reply` says with its number, whether it is only asked or
// is quoted already; without it, nothing in a question is a control. `quoted`
// is the numbers, of this block's panel alone, of those that stand in the
// message being written, since another panel's questions have the same
// numbers. `old` is of a panel that could not be read again, whose status is
// then in grey, since it is a claim about now.
import { computed } from 'vue'
import { BlockList, BlockMeter, BlockPairs, BlockQuestions, BlockStatus, BlockText, type BlockItem, type BlockQuestion } from '@/components/ui/block'
import { shareReading } from '../lib/context'
import { inTurn, moreAfter, type Block, type ListedItem, type Question } from '../lib/dashboard'
import { momentWords, type Moment } from '../lib/moments'
import { W, endsSentence, isolated } from '../lib/words'

const props = withDefaults(defineProps<{ block: Block; now: Date; agent: string; most?: number; count?: number | null; takesReplies?: boolean; quoted?: readonly number[]; old?: boolean }>(), { count: null, quoted: () => [] })
const emit = defineEmits<{ reply: [number: number]; more: [] }>()

const when = (moment: Moment) => momentWords(moment, props.now, W.dashboard)

// A row's last line: when it is, and its detail; or, where it has a note
// alone, that note, either isolated from the time before it. A note beside
// a detail is a line of its own.
function row({ title, note, detail, time, picture, tone }: ListedItem): BlockItem {
  const last = detail ?? note
  return { title, picture, tone, note: detail === null ? null : note, facts: time && last !== null ? [when(time), isolated(last)].join(W.dashboard.between) : time ? when(time) : last }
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

const rows = computed<Made<BlockItem>>((before) => madeOf(props.block.kind === 'list' ? props.block.items.map(row) : [], before))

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
      return { part: BlockList, with: { items: rows.value.items, ...part.value, short: props.most !== undefined } }
    case 'questions':
      return { part: BlockQuestions, with: { items: questions.value.items, ...part.value, short: props.most !== undefined, onReply: (number: number) => emit('reply', number) } }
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
