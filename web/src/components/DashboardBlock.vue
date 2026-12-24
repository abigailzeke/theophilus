<script setup lang="ts">
// DashboardBlock: one block of an opened panel, given to the kit's part for
// its kind, whole and in words: its times by this device's clock and
// calendar from `now`, its share in percent, and what is suggested in a
// question, or a reason given alone, as `agent`'s, the agent's name, or ""
// where it is not known. It knows the block, and not whose it is.
import { computed } from 'vue'
import { BlockList, BlockMeter, BlockPairs, BlockQuestions, BlockStatus, BlockText, type BlockItem, type BlockQuestion } from '@/components/ui/block'
import { shareReading } from '../lib/context'
import type { Block, ListedItem, Question } from '../lib/dashboard'
import { momentWords, type Moment } from '../lib/moments'
import { W, endsSentence, isolated } from '../lib/words'

const props = defineProps<{ block: Block; now: Date; agent: string }>()

const when = (moment: Moment) => momentWords(moment, props.now, W.dashboard)

// A row's last line: when it is, and its detail; or, where it has a note
// alone, that note, either isolated from the time before it. A note beside
// a detail is a line of its own.
function row({ title, note, detail, time, picture }: ListedItem): BlockItem {
  const last = detail ?? note
  return { title, picture, note: detail === null ? null : note, facts: time && last !== null ? [when(time), isolated(last)].join(W.dashboard.between) : time ? when(time) : last }
}

// A list's rows: the same as before, and not a copy of them, while the
// block is the one read and time alone has passed with nothing to say, so
// that the list is new to the kit's part when it was read again.
const rows = computed<{ of: Block, items: BlockItem[] }>((before) => {
  const items = props.block.kind === 'list' ? props.block.items.map(row) : []
  return before?.of === props.block && JSON.stringify(before.items) === JSON.stringify(items) ? before : { of: props.block, items }
})

// A question in words, with the name of the file it is about.
function asked({ number, asks, question, suggestion, why, fileName, picture }: Question): BlockQuestion {
  const suggested = suggestion === null ? null : { by: W.dashboard.suggests(props.agent), words: suggestion, stop: endsSentence(suggestion) ? '' : '.', why }
  const reason = suggestion === null && why !== null ? { by: W.dashboard.says(props.agent), words: why } : null
  return { number, asks, says: W.dashboard.asks[asks], question, suggestion: suggested, reason, file: fileName, picture }
}

// Worked out from the block and the name alone, so that these too are the
// same as time passes.
const questions = computed<BlockQuestion[]>(() => (props.block.kind === 'questions' ? props.block.items.map(asked) : []))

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
      return { part: BlockList, with: { items: rows.value.items } }
    case 'questions':
      return { part: BlockQuestions, with: { items: questions.value } }
    case 'pairs':
      return { part: BlockPairs, with: { pairs: block.pairs.map(({ name, value }) => ({ name, value: typeof value === 'string' ? value : when(value) })) } }
    case 'meter':
      return { part: BlockMeter, with: { label: block.label, ...shareReading(block.share), pairs: block.resetsAt ? [{ name: W.dashboard.resets, value: when(block.resetsAt) }] : [] } }
    case 'status':
      return { part: BlockStatus, with: { label: W.dashboard.status, tone: block.tone, text: block.text, ...second(block.note, block.time) } }
  }
})
</script>

<template>
  <component :is="drawn.part" v-bind="drawn.with" :data-testid="`block-${block.kind}`" />
</template>
