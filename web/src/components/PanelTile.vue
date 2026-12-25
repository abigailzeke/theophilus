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
// panel's own size says how it is drawn, and, with its glance, how high it
// is, by heightOf(), which whoever stands it among others reads too. A tile
// is that high whatever its words are, in rows that are measured in the
// text's own size, so that one tile's words never move another; and the grid
// it stands in may make it taller, to close a hole. What gives way is what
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
// `agent` is the agent's name, whose a suggestion is, and `quoted` the
// numbers, of this panel alone, of those that stand in that message.
//
// A panel with no more to say than that its tool is there, or than a line,
// is half as high, unless it is tall: its mark, its title and that line. The
// failure's mark stands at that line's end, and an age at its start, so that
// neither takes room from the title. The panel's own mark, which the title
// says in words, is the first to give way, on a tile that is very narrow for
// its text.
//
// `across` is how many columns the tile stands across, where whoever stands
// it has fewer than its size spans, as a wall of one column has where the
// text is very large: a wide one is then drawn as a small one.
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
import { Badge } from '@/components/ui/badge'
import { Room } from '@/components/ui/room'
import { Skeleton } from '@/components/ui/skeleton'
import type { HeldPanel, PanelSize } from '../lib/dashboard'
import { useGivesWay } from '../lib/give-way'
import type { Ground } from '../lib/glance'
import { acrossOf, heightOf, usePanelGlance } from '../lib/panel-glance'
import { W } from '../lib/words'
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

const height = computed(() => heightOf(glance.value, props.panel.size))
const isBrief = computed(() => height.value === 1)
const rows = computed(() => (props.panel.size === 'wide' ? glance.value.rows : null))
// Whether it shows one row of a block that has more.
const isOneOfMany = computed(() => {
  const [first] = props.panel.blocks
  return rows.value === 1 && first !== undefined && 'items' in first && first.items.length > 1
})
// One with no more to say than a brief one, made tall, is drawn as any
// other's small one, and so is one with fewer columns than its size spans.
const isNarrow = computed(() => props.across !== undefined && props.across < acrossOf(props.panel.size))
const drawn = computed<PanelSize>(() => (glance.value.brief || isNarrow.value ? 'small' : props.panel.size))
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

// A brief tile's line, and what goes beside it where the tile is wide.
const line = computed(() => {
  const { lead } = glance.value
  if (lead.kind === 'status') return { says: lead.text, beside: props.panel.size === 'wide' ? lead.note : null }
  return { says: lead.kind === 'line' ? lead.text : '', beside: null }
})
</script>

<template>
  <section
    ref="tile"
    data-testid="panel-tile"
    :data-size="panel.size"
    :data-brief="isBrief ? '' : undefined"
    :data-ground="ground"
    :style="{ '--rows': height }"
    :class="[
      'group/tile @container relative isolate flex min-h-[calc(var(--rows)*(var(--min-height-panel-row)+var(--gap-panel))-var(--gap-panel))] min-w-0 flex-col overflow-hidden rounded-panel transition-transform duration-fast has-[h2_button:active]:scale-98 motion-reduce:transition-none motion-reduce:has-[h2_button:active]:scale-100',
      GROUNDS[ground],
      isBrief ? 'justify-center px-4 max-[22rem]:px-3' : 'p-4',
    ]"
  >
    <div :class="['flex flex-col', !isBrief && 'min-h-0 flex-1', isBeside && 'w-[calc(50%-var(--spacing)*2)]']">
      <div data-testid="tile-head" :class="['flex', isBrief ? 'items-center gap-2' : ['items-start gap-x-1.5 text-xs font-medium', ground === 'plain' && 'text-muted-foreground']]">
        <PanelMark v-if="isBrief" :mark="glance.mark" :kind="glance.kind" class="size-icon text-muted-foreground @max-[8rem]:hidden" />
        <!-- The mark and the title are one part of the head, and the age is
             the other, which goes under them where the two have no room side
             by side, and never breaks a word of the title. The head has two
             lines at the most: a title that has its age under it has one.
             One of one line keeps the two side by side while the first has as
             much room as a word needs. -->
        <div :class="['min-w-0 flex-1', !isBrief && 'flex flex-wrap items-start gap-x-1']">
          <div :class="['min-w-0', !isBrief && ['flex gap-x-1.5', isOneOfMany ? 'flex-1 basis-32' : 'flex-auto']]">
            <PanelMark v-if="!isBrief" :mark="glance.mark" :kind="glance.kind" />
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
                <bdi :class="isBrief ? 'block truncate text-sm font-medium' : ['wrap-anywhere', hasOneLine ? 'line-clamp-1' : 'line-clamp-2']">{{ glance.title }}</bdi>
              </button>
            </h2>
            <Badge v-if="glance.count !== null && !isFirstRead" data-testid="tile-count" class="-my-0.5 min-w-5 bg-primary px-1.5 text-primary-foreground tabular-nums dark:bg-primary-text dark:text-background" aria-hidden="true">{{ glance.count }}</Badge>
            <Skeleton v-if="isBrief && isFirstRead" data-testid="tile-loading" class="my-0.5 h-3 w-20" />
            <!-- What has no room beside the line leaves it whole, and so does
                 the line beside its age, where only a word of it would fit. -->
            <div v-else-if="isBrief" data-testid="tile-line" :class="['flex h-4 overflow-hidden text-xs text-muted-foreground', age ? 'flex-wrap gap-x-1' : 'gap-x-1.5']" aria-hidden="true">
              <TileAge v-if="age" :age="age" :failed="isFailed" :refreshing="panel.refreshing" />
              <span :class="['flex h-4 min-w-0 flex-wrap overflow-hidden', age && 'grow basis-16']">
                <span class="max-w-full truncate"><template v-if="age">{{ W.dashboard.between.trimStart() }}</template><bdi>{{ line.says }}</bdi></span>
                <span v-if="line.beside" class="whitespace-pre">{{ W.dashboard.between }}<bdi>{{ line.beside }}</bdi></span>
              </span>
              <TileAge v-if="isFailed && !age" :age="null" failed :refreshing="panel.refreshing" />
            </div>
          </div>
          <TileAge v-if="age && !isBrief" :age="age" :failed="isFailed" :refreshing="panel.refreshing" />
        </div>
        <TileAge v-if="isFailed && !age && !isBrief" class="h-4" :age="null" failed :refreshing="panel.refreshing" />
        <!-- Over a picture it has a ground of its own, and a press on it is
             the title's. -->
        <span data-testid="tile-opens" :class="['shrink-0', isBeside ? 'pointer-events-none absolute top-3 right-3 z-1 grid size-6 place-items-center rounded-full bg-agent-tile' : isBrief ? '-mx-1 text-muted-foreground' : '-mx-0.5']" aria-hidden="true"><ChevronRightIcon class="h-4 w-3.5" /></span>
      </div>

      <template v-if="!isBrief">
        <Room v-if="isFirstRead" data-testid="tile-loading" class="mt-1 justify-end"><div><Skeleton class="h-7 w-24" /><Skeleton class="mt-2.5 h-3 w-28" /></div></Room>
        <DashboardBlock
          v-else-if="rows !== null"
          data-testid="tile-rows"
          :block="panel.blocks[0]"
          :now="now"
          :agent="agent"
          :most="rows"
          :count="glance.count"
          :takes-replies="takesReplies"
          :quoted="quoted"
          class="-mx-4 mt-1 -mb-2.5 dark:[--color-border-subtle:var(--color-border)]"
          @reply="(number) => emit('reply', number)"
          @more="emit('press')"
        />
        <div v-else class="contents" aria-hidden="true"><TileLead :glance="glance" :size="drawn" :read="panel.at" :told="told" /></div>
      </template>
    </div>
    <p data-testid="tile-status" class="sr-only" role="status">{{ status }}</p>
  </section>
</template>
