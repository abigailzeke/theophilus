<script setup lang="ts">
// TileLead: what leads a panel, as its tile draws it, large, and what
// stands beside it, small, all from the panel's glance (lib/glance.ts). It
// knows what kind of thing leads, and never whose it is.
//
// - An item by its time: the day, the hour large, the title.
// - An item by who wrote: the monogram, the name, when, the note large and
//   the detail in two lines. Beside the monogram on a wide tile, and under
//   it on one that is not.
// - An item by its picture: over its name, or, on a wide tile, on its right
//   half, to its edges.
// - An item by its title, a pair, a status and a line of text: in words at
//   the tile's foot. A status that could not be read again is no larger than
//   the words round it, and in grey, but on a ground of its own: it is a
//   claim about now, and what is so now is not known.
// - A share: its figure, its ring, and its second line, or its label. The
//   time of a second line goes to the next one whole where it must.
//
// A tall tile has at its foot, under whatever leads, what follows it, as
// much of it as there is room for, each whole.
//
// A status on a ground of its own has the panel's mark behind it, large and
// faint, at the tile's side and clear of its head, but where it could not be
// read again. It steps back while the tile is under the pointer or pressed,
// so that the words hold over it with the shade that is then on the tile.
//
// Its words are in the text's own colours, whatever ground the tile gives
// it, but for a status whose own ground that is, which speaks in the
// ground's colour.
import { computed } from 'vue'
import { Monogram } from '@/components/ui/monogram'
import { Picture } from '@/components/ui/picture'
import { Progress } from '@/components/ui/progress'
import type { PanelSize } from '../lib/dashboard'
import { timed, within, type Glance, type Ground, type Lead } from '../lib/glance'
import type { MomentParts } from '../lib/moments'
import { W } from '../lib/words'
import PanelMark from './PanelMark.vue'

const props = defineProps<{ glance: Glance; size: PanelSize; read: Date | null }>()

const D = W.dashboard
const lead = computed(() => props.glance.lead)
const wide = computed(() => props.size === 'wide')
// Whether what follows the lead stands at the tile's foot, and so the lead
// under its head.
const follows = computed(() => props.size === 'tall' && props.glance.after.length > 0)
const place = computed(() => (follows.value ? 'mt-3' : 'mt-auto pt-3'))
// Whether it is a status that could not be read again.
const isOld = computed(() => props.glance.failure !== null && lead.value.kind === 'status')

// The ground a status gives a tile of its own accord.
const OWN: Record<Extract<Lead, { kind: 'status' }>['tone'], Ground> = { good: 'well', wanting: 'wanting', wrong: 'wrong', waiting: 'plain' }
const inks = computed(() => {
  const { lead, ground, quiet } = props.glance
  if (lead.kind === 'status' && ground !== 'plain' && OWN[lead.tone] === ground) return { words: '', small: '' }
  const isGrey = quiet || isOld.value || lead.kind === 'nothing'
  return { words: isGrey ? 'text-muted-foreground' : 'text-foreground', small: 'text-muted-foreground' }
})

// The day and the hour side by side, as a small line gives them.
const beside = ({ day, hour }: MomentParts) => (hour === null ? day : `${day} ${hour}`)
// When someone wrote: the hour where it was today, and the day before that.
const wrote = ({ day, hour }: MomentParts) => (day === D.today && hour !== null ? hour : day)
// The time of a second line, after what is said of it or by itself.
const second = (note: string | null, time: MomentParts) => (note === null ? timed(time) : within(time))
// What stands under a title: when it is, and how many more there are.
const under = (time: MomentParts | null) => [time && beside(time), props.glance.after.length && D.spoken.more(props.glance.after.length)].filter(Boolean).join(D.between)
</script>

<template>
  <template v-if="lead.kind === 'item' && lead.by === 'time' && lead.time">
    <div data-testid="tile-lead" class="mt-3">
      <p v-if="lead.time.hour !== null" :class="['text-sm', inks.small]">{{ lead.time.day }}</p>
      <p :class="['font-heading font-semibold tabular-nums', lead.time.hour === null ? 'text-lead' : 'text-figure', inks.words]">{{ lead.time.hour ?? lead.time.day }}</p>
      <p :class="['mt-0.5 line-clamp-3 text-base font-medium wrap-anywhere', inks.words]"><bdi>{{ lead.title }}</bdi></p>
    </div>
  </template>

  <div v-else-if="lead.kind === 'item' && lead.by === 'who'" data-testid="tile-lead" class="mt-3 grid grid-cols-[auto_minmax(0,1fr)] gap-x-3">
    <Monogram :name="lead.title" :class="wide ? 'row-span-3' : 'size-9'" />
    <p :class="['flex min-w-0 text-sm', inks.small, wide ? 'items-baseline justify-between gap-2' : 'flex-col justify-center']">
      <bdi :class="['truncate', lead.note === null && ['text-base font-semibold', inks.words]]">{{ lead.title }}</bdi>
      <span v-if="lead.time" class="text-xs whitespace-nowrap tabular-nums">{{ wrote(lead.time) }}</span>
    </p>
    <p v-if="lead.note" :class="['line-clamp-3 text-base font-semibold wrap-anywhere', inks.words, !wide && 'col-span-2 mt-2']"><bdi>{{ lead.note }}</bdi></p>
    <p v-if="lead.detail" :class="['mt-0.5 line-clamp-2 text-sm wrap-anywhere', inks.small, !wide && 'col-span-2']"><bdi>{{ lead.detail }}</bdi></p>
  </div>

  <template v-else-if="lead.kind === 'item' && lead.by === 'picture' && lead.picture">
    <div data-testid="tile-lead" :class="wide ? 'mt-auto pt-3' : 'mt-2 flex flex-1 flex-col'">
      <Picture v-if="!wide" marks-lost :src="lead.picture" :of="read" class="min-h-15 w-full flex-1 rounded-md" />
      <p :class="['line-clamp-2 font-medium wrap-anywhere', inks.words, wide ? 'text-base leading-5 font-semibold' : 'mt-2 text-sm']"><bdi>{{ lead.title }}</bdi></p>
      <p v-if="wide && lead.time" :class="['mt-1 text-xs tabular-nums', inks.small]">{{ beside(lead.time) }}</p>
    </div>
    <Picture v-if="wide" marks-lost :src="lead.picture" :of="read" class="absolute inset-y-0 right-0 w-1/2" />
  </template>

  <div v-else-if="lead.kind === 'item'" data-testid="tile-lead" :class="place">
    <p :class="['line-clamp-3 font-heading text-lg leading-6 font-semibold text-balance wrap-anywhere', inks.words]"><bdi>{{ lead.title }}</bdi></p>
    <p v-if="lead.note" :class="['mt-0.5 line-clamp-2 text-sm wrap-anywhere', inks.small]"><bdi>{{ lead.note }}</bdi></p>
    <p v-if="under(lead.time)" :class="['mt-1 text-xs tabular-nums', inks.small]">{{ under(lead.time) }}</p>
  </div>

  <div v-else-if="lead.kind === 'share'" data-testid="tile-lead" :class="place">
    <div class="flex items-center justify-between gap-2">
      <p :class="['font-heading text-figure font-semibold tabular-nums', inks.words]">{{ lead.says }}</p>
      <Progress :model-value="lead.filled" :label="lead.label" class="size-[min(--spacing(11),30cqw)]" />
    </div>
    <p :class="['line-clamp-2 text-xs wrap-anywhere', inks.small]"><bdi v-if="lead.note !== null || !lead.time">{{ lead.note ?? lead.label }}</bdi> <span v-if="lead.time" class="inline-block">{{ second(lead.note, lead.time) }}</span></p>
  </div>

  <template v-else-if="lead.kind === 'status'">
    <PanelMark v-if="glance.ground !== 'plain' && glance.failure === null" :mark="glance.mark" :kind="glance.kind" class="absolute top-8 -right-3 -z-1 size-[min(5.5rem,46cqw)] opacity-12 transition-opacity group-hover/tile:opacity-6 group-active/tile:opacity-6 motion-reduce:transition-none" />
    <div data-testid="tile-lead" :class="place">
      <p :class="['line-clamp-3 font-heading font-semibold text-balance wrap-anywhere', isOld ? 'text-base' : 'text-lead', inks.words]"><bdi>{{ lead.text }}</bdi></p>
      <p v-if="lead.note !== null || lead.time" :class="['line-clamp-2 text-xs wrap-anywhere', inks.small]"><bdi v-if="lead.note !== null">{{ lead.note }}</bdi> <span v-if="lead.time" class="inline-block">{{ second(lead.note, lead.time) }}</span></p>
    </div>
  </template>

  <div v-else-if="lead.kind === 'pair'" data-testid="tile-lead" :class="place">
    <p :class="['line-clamp-3 font-heading text-lead font-semibold text-balance wrap-anywhere tabular-nums', inks.words]"><bdi>{{ typeof lead.value === 'string' ? lead.value : timed(lead.value) }}</bdi></p>
    <p :class="['line-clamp-2 text-xs wrap-anywhere', inks.small]"><bdi>{{ lead.name }}</bdi></p>
  </div>

  <p v-else data-testid="tile-lead" :class="[place, inks.words]"><bdi class="line-clamp-6 text-base font-medium wrap-anywhere">{{ lead.text }}</bdi></p>

  <!-- The rows that find no room wrap into a column past the side, which is
       cut away, so that none is cut in half. -->
  <div v-if="follows" class="relative mt-4 min-h-14 flex-1">
    <ul data-testid="tile-after" class="absolute inset-0 flex flex-col flex-wrap content-start justify-end gap-y-2.5 overflow-hidden">
      <li v-for="(item, index) in glance.after" :key="index" class="w-full">
        <p v-if="item.time || item.name" :class="['text-xs tabular-nums', inks.small]"><template v-if="item.time">{{ beside(item.time) }}</template><bdi v-else>{{ item.name }}</bdi></p>
        <p :class="['line-clamp-2 text-sm font-medium wrap-anywhere', inks.words]"><bdi>{{ item.title }}</bdi></p>
      </li>
    </ul>
  </div>
</template>
