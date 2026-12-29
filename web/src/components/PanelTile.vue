<script setup lang="ts">
// PanelTile: a panel of the dashboard on the board, by what in it is worth
// a glance. It draws the panel as the dashboard holds it, by what
// lib/panel-glance.ts says of it, and knows no panel from another: a tool
// the App has never heard of is a tile as any other is.
//
// Its head is what the panel is about, its mark and its title, small; how
// many things in it wait for the user, where its source counts any; and, at
// its end, how old what it shows is, where that is not now, and an arrow,
// since every tile opens. The title is the tile's one control and covers the
// whole of it. A press is said by `press`, and what it does is for whoever
// holds the tile, as is where the tile stands and how far it spans: the
// panel's own size says how it is drawn, and, with the rows that the panel
// asks for, how high it is, by heightOf(), which whoever stands it among
// others reads too. A tile is that high whatever its panel holds, and what it
// does not fill stays empty, in rows that are measured in the text's own size,
// so that neither an answer nor one tile's words ever move another; and the
// grid it stands in may make it taller, to close a hole. What gives way is what
// the tile carries, a whole line or a whole part at a time, the last of it
// first (ui/room); of its head only the title does, which has one line over
// an age, and gives up its second before the words that lead lose one
// (lib/give-way.ts); and the first line of what leads never does. The arrow
// says that there is more, and the opened panel has all of it.
//
// Under its head is what leads the panel, for the eye alone: the title is
// heard with the glance's whole sentence. But where the panel asks for rows,
// a wide tile has the first of its first block's, as DashboardBlock draws
// them in part, which are heard by themselves. With `takesReplies` a
// question among them can be pressed, over the title's control, which
// `reply` says with its number, one event whether the question is only asked
// or stands in the message being written already: what a second press does is
// for whoever takes it. The row that counts the rest is one more way to press
// the tile. Where one row alone is asked for of more, the head has one line,
// its title and its age side by side, so that the row has its whole height.
// Where there are fewer than are asked for, each is as high as if all were
// there, from under the head down. A day has all of that room, however few things
// it holds, two of its lines to each row that is asked for (DashboardBlock.vue).
// `agent` is the agent's name, whose a suggestion is, and `quoted` the
// numbers, of this panel alone, of those that stand in that message.
//
// `across` is how many columns the tile stands across, where whoever stands
// it has fewer than its size spans, as a wall of one column has where the
// text is very large: a wide one is then drawn as a small one, and the lines
// of a day are half as many and twice as high.
//
// The failure's mark, in its head, says one thing: that the last read of the
// panel failed. Where it was read before, what it showed stays, on the ground
// it has of its own accord, and the mark stands before its age; why is heard
// in the title's name. Where it never was, the mark stands alone, and that it
// could not be loaded is drawn, in what leads, with why under it where the
// tile has room for all of it. A panel of which no failure is known has no
// mark, read or not. With `told`, for a page that says once for every tile
// that it could not be read, and why, no tile has the mark or the why, and
// each is heard as before. Which of these a panel is, is its glance's to say.
import { ChevronRightIcon } from '@lucide/vue'
import { computed, useTemplateRef } from 'vue'
import { CountBadge } from '@/components/ui/badge'
import { Room } from '@/components/ui/room'
import { Skeleton } from '@/components/ui/skeleton'
import type { HeldPanel, PanelSize } from '../lib/dashboard'
import { useGivesWay } from '../lib/give-way'
import type { Ground } from '../lib/glance'
import { acrossOf, heightOf, usePanelGlance } from '../lib/panel-glance'
import DashboardBlock from './DashboardBlock.vue'
import PanelMark from './PanelMark.vue'
import TileAge from './TileAge.vue'
import TileLead from './TileLead.vue'

const props = withDefaults(defineProps<{ panel: HeldPanel; now: Date; agent?: string; takesReplies?: boolean; quoted?: readonly number[]; told?: boolean; across?: number }>(), { agent: '', quoted: () => [] })
const emit = defineEmits<{ press: []; reply: [number: number] }>()

const { glance, isFirstRead, name, short, status } = usePanelGlance(props)

const GROUNDS: Record<Ground, string> = {
  well: 'bg-linear-to-b from-niche-top to-niche-bottom text-niche-foreground',
  wanting: 'bg-warning-subtle text-warning-subtle-foreground',
  wrong: 'bg-destructive-subtle text-destructive',
  plain: 'bg-agent-tile text-agent-tile-foreground',
}
const ground = computed(() => (isFirstRead.value ? 'plain' : glance.value.ground))

// One with fewer columns than its size spans is drawn as a small one.
const isNarrow = computed(() => props.across !== undefined && props.across < acrossOf(props.panel.size))
const drawn = computed<PanelSize>(() => (isNarrow.value ? 'small' : props.panel.size))
const rows = computed(() => (props.panel.size === 'wide' ? glance.value.rows : null))
// How many of the rows that are asked for there are none for.
const lacking = computed(() => (props.panel.rows ?? 0) - (rows.value ?? 0))
// Whether it shows one row of a block that has more.
const isOneOfMany = computed(() => {
  const [first] = props.panel.blocks
  if (rows.value !== 1 || first === undefined) return false
  return ('items' in first && first.items.length > 1) || (first.kind === 'schedule' && first.total > 1)
})
// Whether a picture has the tile's right half, and its words the left.
const isBeside = computed(() => drawn.value === 'wide' && rows.value === null && glance.value.lead.kind === 'item' && glance.value.lead.by === 'picture')

// How old what leads is.
const age = computed(() => (isFirstRead.value ? null : glance.value.age))
const isFailed = computed(() => glance.value.failure !== null && !props.told && !isFirstRead.value)

// Whether the title's second line gives way for the words under the head,
// which any of what the tile is given may have a part in.
const tile = useTemplateRef<HTMLElement>('tile')
const givesWay = useGivesWay(tile, () => [{ ...props }, { ...props.panel }])
const hasOneLine = computed(() => age.value !== null || isOneOfMany.value || givesWay.value)
</script>

<template>
  <section
    ref="tile"
    data-testid="panel-tile"
    :data-size="panel.size"
    :data-ground="ground"
    :style="{ '--rows': heightOf(panel.size, panel.rows) }"
    :class="[
      'group/tile @container relative isolate flex min-h-[calc(var(--rows)*(var(--min-height-panel-row)+var(--gap-panel))-var(--gap-panel))] min-w-0 flex-col overflow-hidden rounded-panel p-4 transition-transform duration-fast has-[h2_button:active]:scale-98 motion-reduce:transition-none motion-reduce:has-[h2_button:active]:scale-100',
      GROUNDS[ground],
    ]"
  >
    <div :class="['flex min-h-0 flex-1 flex-col', isBeside && 'w-[calc(50%-var(--spacing)*2)]']">
      <div data-testid="tile-head" :class="['flex items-start gap-x-1.5 text-xs font-medium', ground === 'plain' && 'text-muted-foreground']">
        <!-- The mark and the title are one part of the head, and the age is
             the other, which goes under them where the two have no room side
             by side, and never breaks a word of the title. The head has two
             lines at the most: a title that has its age under it has one.
             One of one line keeps the two side by side while the first has as
             much room as a word needs. -->
        <div class="flex min-w-0 flex-1 flex-wrap items-start gap-x-1">
          <div :class="['flex min-w-0 gap-x-1.5', isOneOfMany ? 'flex-1 basis-32' : 'flex-auto']">
            <PanelMark :mark="glance.mark" :kind="glance.kind" :icon="glance.icon" />
            <!-- The title's box is a target's height round its words, and
                 goes under the mark before it, so that a short one is as
                 wide as a target; and its ::after is the whole tile. -->
            <h2 class="flex min-w-0">
              <button
                data-testid="tile-title"
                type="button"
                class="-my-3.5 -ml-5.5 min-w-target py-3.5 pl-5.5 text-left after:absolute after:inset-0 after:z-1 after:rounded-panel after:transition-colors hover:after:bg-accent focus-visible:outline-none focus-visible:after:outline-3 focus-visible:after:-outline-offset-3 focus-visible:after:shadow-focus-within focus-visible:after:outline-ring active:after:bg-pressed motion-reduce:after:transition-none"
                :aria-label="rows === null ? name : short"
                @click="emit('press')"
              >
                <bdi :class="['wrap-anywhere', hasOneLine ? 'line-clamp-1' : 'line-clamp-2']">{{ glance.title }}</bdi>
              </button>
            </h2>
            <CountBadge v-if="glance.count !== null && !isFirstRead" data-testid="tile-count" :count="glance.count" class="-my-0.5" />
          </div>
          <TileAge v-if="age" :age="age" :failed="isFailed" :refreshing="panel.refreshing" />
        </div>
        <TileAge v-if="isFailed && !age" class="h-4" :age="null" failed :refreshing="panel.refreshing" />
        <!-- Over a picture it has a ground of its own, and a press on it is
             the title's. -->
        <span data-testid="tile-opens" :class="['shrink-0', isBeside ? 'pointer-events-none absolute top-3 right-3 z-1 grid size-6 place-items-center rounded-full bg-agent-tile' : '-mx-0.5']" aria-hidden="true"><ChevronRightIcon class="h-4 w-3.5" /></span>
      </div>

      <Room v-if="isFirstRead" data-testid="tile-loading" class="mt-1 justify-end"><div><Skeleton class="h-7 w-24" /><Skeleton class="mt-2.5 h-3 w-28" /></div></Room>
      <template v-else-if="rows !== null">
        <DashboardBlock
          data-testid="tile-rows"
          :block="panel.blocks[0]"
          :now="now"
          :agent="agent"
          :most="rows"
          :count="glance.count"
          :takes-replies="takesReplies"
          :quoted="quoted"
          :old="panel.failure !== null"
          :asked="panel.asked"
          :narrow="isNarrow"
          class="-mx-4 mt-1 -mb-2.5 dark:[--color-border-subtle:var(--color-border)]"
          :style="{ flexGrow: rows, flexBasis: 0 }"
          @reply="(number) => emit('reply', number)"
          @more="emit('press')"
        />
        <div v-if="lacking" data-testid="tile-lacking" :style="{ flexGrow: lacking }" />
      </template>
      <div v-else class="contents" aria-hidden="true"><TileLead :glance="glance" :size="drawn" :read="panel.at" :told="told" /></div>
    </div>
    <p data-testid="tile-status" class="sr-only" role="status">{{ status }}</p>
  </section>
</template>
