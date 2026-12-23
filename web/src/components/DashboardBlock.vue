<script setup lang="ts">
// DashboardBlock: one block of an opened panel, given to the kit's part for
// its kind, whole and in words: its times by this device's clock and
// calendar from `now`, and its share in percent. It knows the block, and
// not whose it is.
import { computed } from 'vue'
import { BlockList, BlockMeter, BlockPairs, BlockStatus, BlockText } from '@/components/ui/block'
import { shareReading } from '../lib/context'
import type { Block, ListedItem } from '../lib/dashboard'
import { momentWords, type Moment } from '../lib/moments'
import { W } from '../lib/words'

const props = defineProps<{ block: Block; now: Date }>()

const when = (moment: Moment) => momentWords(moment, props.now, W.dashboard)

// A row's last line: when it is, and its detail; or, where it has a note
// alone, that note. A note beside a detail is a line of its own.
const row = ({ title, note, detail, time, picture }: ListedItem) => ({
  title,
  picture,
  note: detail === null ? null : note,
  facts: [time && when(time), detail ?? note].filter(Boolean).join(W.dashboard.between),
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
      return { part: BlockList, with: { items: block.items.map(row) } }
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
