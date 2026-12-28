<script setup lang="ts">
// The kit's block of a day in rows, in each of its states, each in an element
// named kit-block-schedule-<state>: whole, and in short, in a place as high as a
// tile leaves it. Its words are placeholders, and what is said of now is given,
// since the part knows no clock. e2e/kit/block-schedule.mjs drives it.
import { ref, shallowRef } from 'vue'
import { BlockSchedule, type BlockScheduled } from '@/components/ui/block'
import { Card } from '@/components/ui/card'

const LONG = 'long'.repeat(24)

const thing = (number: number, when: string | null, more: Partial<BlockScheduled> = {}): BlockScheduled => ({ number, when, spoken: when === null ? '' : `${when},`, title: `Thing ${number}`, ...more })
const now = (number: number, when: string, until: string): BlockScheduled => thing(number, when, { until, spoken: `${when} to ${until},`, stands: 'now', says: 'Now' })
const done = { stands: 'done', says: 'Done' } as const

const DAY = [
  { items: [thing(1, '07:00', { until: '07:30', spoken: '07:00 to 07:30,', ...done }), now(2, '08:00', '08:45'), thing(3, '09:30'), thing(4, '14 Apr', { until: '30 Sept', spoken: '14 April to 30 September,', stands: 'now', says: 'Now' })] },
  { title: 'No time set', items: [thing(5, null), thing(6, null, done)] },
]
const HOURS = [thing(1, '07:00', done), now(2, '08:00', '08:45'), thing(3, '09:30'), thing(4, '14 Apr'), thing(5, 'Today'), thing(6, 'Today', done)]
const LONGS = [thing(1, '08:00', { until: '08:45', title: LONG, stands: 'now', says: 'Now' }), thing(2, '30 Sept', { title: `A thing of many words, each of them short, and more of them than any line of a phone has room for: ${LONG}`, ...done }), thing(3, null, { title: LONG })]

// How often the row that counts the rest was pressed.
const more = ref(0)

// The day in short, and after the drive has it moved, and back again: its fourth
// thing is then its second, and its last has gone.
const MOVED = [HOURS[0]!, HOURS[3]!, HOURS[1]!, HOURS[2]!, HOURS[4]!]
const moving = shallowRef(HOURS)
</script>

<template>
  <div class="mx-auto flex max-w-column flex-col gap-3 px-4 py-8">
    <h2 class="text-xl font-semibold">block, schedule</h2>
    <div data-testid="kit-block-schedule-whole" class="p-2"><Card><BlockSchedule title="Today, Thursday 15 April" :groups="DAY" /></Card></div>
    <div data-testid="kit-block-schedule-rest" class="p-2"><Card><BlockSchedule title="Today, Thursday 15 April" :groups="[{ items: HOURS.slice(0, 2) }]" rest="3 more items are not shown." /></Card></div>
    <div data-testid="kit-block-schedule-untimed" class="p-2"><Card><BlockSchedule title="Today, Thursday 15 April" :groups="DAY.slice(1)" /></Card></div>
    <div data-testid="kit-block-schedule-long" class="p-2"><Card><BlockSchedule :title="`Today, ${LONG}`" :groups="[{ items: LONGS.slice(0, 2) }, { title: LONG, items: LONGS.slice(2) }]" /></Card></div>
    <div data-testid="kit-block-schedule-narrow" class="w-52 p-2"><Card><BlockSchedule title="Today, Thursday 15 April" :groups="DAY" /></Card></div>
    <div data-testid="kit-block-schedule-six" class="p-2"><Card class="h-59"><BlockSchedule short :groups="[{ items: HOURS }]" /></Card></div>
    <div data-testid="kit-block-schedule-two" class="p-2"><Card class="h-59"><BlockSchedule short :groups="[{ items: HOURS.slice(1, 3) }]" /></Card></div>
    <div data-testid="kit-block-schedule-part" class="p-2" :data-more="more"><Card class="h-59"><BlockSchedule short :groups="[{ items: HOURS.slice(0, 5) }]" rest="5 more items · 2 done" @more="more += 1" /></Card></div>
    <div data-testid="kit-block-schedule-low" class="p-2"><Card class="h-52"><BlockSchedule short :groups="[{ items: HOURS }]" /></Card></div>
    <div data-testid="kit-block-schedule-short-long" class="p-2"><Card class="h-59"><BlockSchedule short :groups="[{ items: LONGS }]" /></Card></div>
    <div data-testid="kit-block-schedule-stacked" class="w-56 p-2"><Card class="h-59"><BlockSchedule short stacked :groups="[{ items: HOURS.slice(1, 3) }]" rest="8 more items · 2 done" /></Card></div>
    <div data-testid="kit-block-schedule-moved" class="p-2" @kit-move="moving = moving === HOURS ? MOVED : HOURS"><Card class="h-59"><BlockSchedule short :groups="[{ items: moving }]" /></Card></div>
  </div>
</template>
