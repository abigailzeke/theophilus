<script setup lang="ts">
// TileLead: what leads a panel, as its tile draws it, large, and what
// stands beside it, small, all from the panel's glance (lib/glance.ts). It
// knows what kind of thing leads, and never whose it is.
//
// A tile is as high as its size says, so what leads stands in the room that
// the tile's head leaves (ui/room), and is written in the order in which it
// is worth keeping: what has no room is left out, whole, and words that run
// on end in an ellipsis after the lines there is room for. All of it is in
// the panel once that is opened.
//
// - An item by its time: the day, the hour large, the title. The narrower
//   the tile, the nearer the three are in size, so that all of them stay.
// - An item by who wrote: the name and when, the note large, and the detail
//   where there is room. The monogram stands beside them on a wide tile and
//   over them on a tall one; a small one has the name alone.
// - An item by its picture: over its name, in what room that leaves, or
//   alone where that is too little to see it by; or, on a wide tile, on its
//   right half, to its edges.
// - An item by its title, a pair, a status and a line of text: in words at
//   the tile's foot. A status that is old is no larger than the words round
//   it, and in grey, but on a ground of its own: it is a claim about now, and
//   what is so now is not known.
// - The turn of a day: when it is, large, as "Now" or its hour, over its title;
//   or, of one with no hour, its title, large. Under that, in one line, or in one
//   each on a tile too narrow for both, until when it is under way or its group's
//   title, and how many more are left. Its title goes on in its own direction from
//   the left, as it does in a row (ui/block's BlockSchedule), and so is no bdi.
// - That the panel is empty, in one sentence, as "No files yet.": under the
//   tile's head, where the first of what the panel is to hold will stand. One
//   that says so in its own words has under them what the user can do then,
//   small, whole or not at all.
// - That the panel could not be read: in few words, by themselves or under its
//   tool's state, and under them the cause, whole. That is its room's last
//   part and has no end of its own, so that it is the first to go, and is
//   there with every line of it or not at all; and nothing gives way for it.
//   It is not there with `told`, for a page that says why once for every tile.
// - A share: its figure, its ring, and its second line, or its label. The
//   time of a second line goes to the next one whole where it must, and ends
//   there in an ellipsis where that is too narrow for it.
//
// A tall tile has at its foot, under whatever leads, what follows it, as
// much of it as there is room for, each whole.
//
// A status on a ground of its own has the panel's mark behind it, large and
// faint, at the tile's side and clear of its head, but where it is old. It
// steps back while the tile is under the pointer or pressed,
// so that the words hold over it with the shade that is then on the tile.
//
// None of it is a paragraph, but words by themselves: a reader who sets more
// room after each paragraph sees as much of a tile as any other.
//
// Its words are in the text's own colours, whatever ground the tile gives
// it, but for a status whose own ground that is, which speaks in the
// ground's colour.
import { computed } from 'vue'
import { Monogram } from '@/components/ui/monogram'
import { Picture } from '@/components/ui/picture'
import { Progress } from '@/components/ui/progress'
import { Room } from '@/components/ui/room'
import type { PanelSize } from '../lib/dashboard'
import { timed, type Glance, type Ground, type Lead } from '../lib/glance'
import type { MomentParts } from '../lib/moments'
import { W } from '../lib/words'
import PanelMark from './PanelMark.vue'

const props = defineProps<{ glance: Glance; size: PanelSize; read: Date | null; told?: boolean }>()

const D = W.dashboard
const lead = computed(() => props.glance.lead)
const small = computed(() => props.size === 'small')
const wide = computed(() => props.size === 'wide')
const tall = computed(() => props.size === 'tall')
const isEmpty = computed(() => props.glance.quiet || (lead.value.kind === 'nothing' && props.glance.failure === null))
// What stands under the lead at the foot of a tall tile, the lead then under
// the tile's head and not at its foot.
const following = computed(() => (tall.value ? props.glance.after : []))
const isAtTop = computed(() => isEmpty.value || following.value.length > 0 || (lead.value.kind === 'item' && lead.value.by === 'who' && !small.value))
// The ground a status gives a tile of its own accord.
const OWN: Record<Extract<Lead, { kind: 'status' }>['tone'], Ground> = { good: 'well', wanting: 'wanting', wrong: 'wrong', waiting: 'plain' }
const inks = computed(() => {
  const { lead, ground, quiet, old } = props.glance
  if (lead.kind === 'status' && ground !== 'plain' && OWN[lead.tone] === ground) return { words: '', small: '' }
  const isGrey = quiet || (old && lead.kind === 'status') || lead.kind === 'nothing'
  return { words: isGrey ? 'text-muted-foreground' : 'text-foreground', small: 'text-muted-foreground' }
})

// The day and the hour side by side, as a small line gives them.
const beside = ({ day, hour }: MomentParts) => (hour === null ? day : `${day} ${hour}`)
// When someone wrote: the hour where it was today, and the day before that.
const wrote = ({ day, hour }: MomentParts) => (day === D.today && hour !== null ? hour : day)
// What stands under a title, the first kept longest: what is said of it, how
// many more there are, and when it is.
const facts = computed(() => (lead.value.kind === 'item' ? [lead.value.note, props.glance.more && D.spoken.more(props.glance.more), lead.value.time && beside(lead.value.time)].filter(Boolean) : []))
// Whether nothing stands under what leads, which then has all of its room.
const isAlone = computed(() => (lead.value.kind === 'status' ? lead.value.note === null && lead.value.time === null : facts.value.length === 0))
</script>

<template>
  <PanelMark v-if="lead.kind === 'status' && glance.ground !== 'plain' && !glance.old" :mark="glance.mark" :kind="glance.kind" :icon="glance.icon" class="absolute top-8 -right-3 -z-1 size-[min(5.5rem,46cqw)] opacity-12 transition-opacity group-hover/tile:opacity-6 group-active/tile:opacity-6 motion-reduce:transition-none" />
  <Picture v-if="wide && lead.kind === 'item' && lead.by === 'picture' && lead.picture" marks-lost :src="lead.picture" :of="read" class="absolute inset-y-0 right-0 w-1/2" />

  <div :class="['flex min-h-0 flex-1 gap-3', isAtTop ? 'pt-2' : 'pt-1']">
    <Monogram v-if="wide && lead.kind === 'item' && lead.by === 'who'" :name="lead.title" />
    <Room data-testid="tile-lead" :class="!isAtTop && 'justify-end'">
      <template v-if="lead.kind === 'item' && lead.by === 'time' && lead.time">
        <div v-if="lead.time.hour !== null && !wide" :class="[small ? 'text-xs' : 'pt-1 text-sm', inks.small]">{{ lead.time.day }}</div>
        <div :class="['font-heading font-semibold tabular-nums', small || lead.time.hour === null ? 'text-lead' : 'text-figure', inks.words]">{{ lead.time.hour ?? lead.time.day }}<span v-if="wide && lead.time.hour !== null" :class="['ml-2 font-sans text-sm font-normal tracking-normal', inks.small]">{{ lead.time.day }}</span></div>
        <div :class="['font-medium wrap-anywhere', small ? 'truncate text-sm' : 'line-clamp-room-10/3 text-base', inks.words]"><bdi>{{ lead.title }}</bdi></div>
      </template>

      <template v-else-if="lead.kind === 'item' && lead.by === 'who'">
        <div v-if="tall" class="flex items-center gap-3">
          <Monogram :name="lead.title" class="size-9" />
          <div :class="['min-w-0 text-sm', inks.small]"><bdi class="block truncate">{{ lead.title }}</bdi><span v-if="lead.time" class="block text-xs tabular-nums">{{ wrote(lead.time) }}</span></div>
        </div>
        <div v-else :class="['flex items-baseline justify-between gap-2 text-xs', inks.small]">
          <bdi :class="['truncate', lead.note === null && ['text-base font-semibold', inks.words]]">{{ lead.title }}</bdi>
          <span v-if="lead.time" class="shrink-0 tabular-nums">{{ wrote(lead.time) }}</span>
        </div>
        <div v-if="lead.note" :class="['line-clamp-room-5/3 text-base leading-5 font-semibold wrap-anywhere', tall && 'mt-2', inks.words]"><bdi>{{ lead.note }}</bdi></div>
        <div v-if="lead.detail && !small" :class="['line-clamp-2 pt-1 text-pretty wrap-anywhere', wide ? 'text-xs' : 'text-sm', inks.small]"><bdi>{{ lead.detail }}</bdi></div>
      </template>

      <template v-else-if="lead.kind === 'item' && lead.by === 'picture' && lead.picture">
        <Picture v-if="!wide" marks-lost :src="lead.picture" :of="read" class="min-h-12 flex-1 rounded-md" />
        <div :class="['font-medium wrap-anywhere', wide ? 'line-clamp-room-5/2 text-base leading-5 font-semibold' : 'mt-1.5 truncate text-sm', inks.words]"><bdi>{{ lead.title }}</bdi></div>
        <div v-if="wide && lead.time" :class="['truncate pt-1 text-xs tabular-nums', inks.small]">{{ beside(lead.time) }}</div>
      </template>

      <template v-else-if="lead.kind === 'item'">
        <div :class="[isAlone ? 'line-clamp-room-0/3' : 'line-clamp-room-4/3', 'font-heading text-lg leading-6 font-semibold text-balance wrap-anywhere', inks.words]"><bdi>{{ lead.title }}</bdi></div>
        <div v-if="facts.length" :class="['flex h-4 flex-wrap overflow-hidden text-xs whitespace-pre tabular-nums', inks.small]"><span v-for="(fact, index) in facts" :key="index" class="max-w-full overflow-hidden text-ellipsis">{{ index ? D.between : '' }}<bdi>{{ fact }}</bdi></span></div>
      </template>

      <template v-else-if="lead.kind === 'turn'">
        <div v-if="lead.when !== null" :class="['font-heading font-semibold tabular-nums', small ? 'text-lead' : 'text-figure', inks.words]">{{ lead.when }}</div>
        <div dir="auto" :class="['text-left wrap-anywhere', lead.when === null ? 'line-clamp-room-4/3 font-heading text-lg leading-6 font-semibold text-balance' : ['font-medium', small ? 'truncate text-sm' : 'line-clamp-room-10/3 text-base'], inks.words]">{{ lead.title }}</div>
        <div v-if="lead.note !== null || glance.more" :class="['flex flex-wrap gap-x-1 text-xs tabular-nums', inks.small]">
          <bdi v-if="lead.note !== null" class="max-w-full truncate @max-[7.25rem]:w-full">{{ lead.note }}</bdi>
          <span v-if="lead.note !== null && glance.more" class="@max-[7.25rem]:hidden">{{ D.between.trim() }}</span>
          <span v-if="glance.more">{{ D.spoken.more(glance.more) }}</span>
        </div>
      </template>

      <template v-else-if="lead.kind === 'share'">
        <div class="flex items-center justify-between gap-2">
          <div :class="['font-heading text-figure font-semibold tabular-nums', inks.words]">{{ lead.says }}</div>
          <Progress :model-value="lead.filled" :label="lead.label" class="size-[min(--spacing(11),30cqw)]" />
        </div>
        <div :class="['flex flex-wrap gap-x-1 text-xs', inks.small]"><bdi v-if="lead.note !== null || !lead.time" class="truncate">{{ lead.note ?? lead.label }}</bdi><span v-if="lead.time" class="max-w-full truncate">{{ lead.time }}</span></div>
      </template>

      <template v-else-if="lead.kind === 'status'">
        <div :class="['font-heading font-semibold text-balance wrap-anywhere', isAlone ? 'line-clamp-room-0/3' : 'line-clamp-room-4/3', glance.old ? 'text-base' : 'text-lead', inks.words]"><bdi>{{ lead.text }}</bdi></div>
        <div v-if="lead.note !== null || lead.time" :class="['flex flex-wrap gap-x-1 text-xs', inks.small]"><bdi v-if="lead.note !== null" :class="tall ? 'line-clamp-2 wrap-anywhere' : 'truncate'">{{ lead.note }}</bdi><span v-if="lead.time" class="max-w-full truncate">{{ lead.time }}</span></div>
      </template>

      <template v-else-if="lead.kind === 'pair'">
        <div :class="['line-clamp-room-4/3 font-heading text-lead font-semibold text-balance wrap-anywhere tabular-nums', inks.words]"><bdi>{{ typeof lead.value === 'string' ? lead.value : timed(lead.value) }}</bdi></div>
        <div :class="['truncate text-xs', inks.small]"><bdi>{{ lead.name }}</bdi></div>
      </template>

      <div v-else :class="['line-clamp-room-0/6 text-base font-medium wrap-anywhere', inks.words]"><bdi>{{ lead.text }}</bdi></div>

      <div v-if="lead.kind === 'nothing' && lead.invites !== null" data-testid="tile-invites" :class="['pt-1 text-xs wrap-anywhere', inks.small]"><bdi>{{ lead.invites }}</bdi></div>
      <div v-if="glance.cause && !told" data-testid="tile-cause" :class="['pt-1 text-xs wrap-anywhere', inks.small]">{{ glance.cause }}</div>

      <div v-for="(item, index) in following" :key="index" data-testid="tile-after" :class="['pt-2.5', index === 0 && 'mt-auto']">
        <div v-if="item.time || item.name" :class="['truncate text-xs tabular-nums', inks.small]"><template v-if="item.time">{{ beside(item.time) }}</template><bdi v-else>{{ item.name }}</bdi></div>
        <div :class="['line-clamp-2 text-sm font-medium wrap-anywhere', inks.words]"><bdi>{{ item.title }}</bdi></div>
      </div>
    </Room>
  </div>
</template>
