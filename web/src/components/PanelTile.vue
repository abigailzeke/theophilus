<script setup lang="ts">
// PanelTile: a panel of the dashboard on the board, by the one thing in it
// worth a glance. It draws the panel as the dashboard holds it, by what
// lib/panel-glance.ts says of it, and knows no panel from another: a tool
// the App has never heard of is a tile as any other is.
//
// Its head is what the panel is about, its mark and its title, small. The
// title is the tile's one control and covers the whole of it: it is named
// by the title and the glance's sentence, and what is drawn below it is
// for the eye alone. A press is said by `press`, and what it does is for
// whoever holds the tile, as is where the tile stands and how far it
// spans: `size` says only how it is drawn. A tile is as tall as what it
// holds, and never less than its size's least, and the grid it stands in
// may make it taller.
//
// Where the panel could not be filled the last time it was read, what it
// showed before stays, on the ground it has of its own accord. Its head says
// why, and a control at the head's end asks for it again, by `retry`, both
// in the failure's colour on whatever ground. The control is held while the
// panel is read, and once it has gone the focus it had is the title's.
import { RotateCwIcon, TriangleAlertIcon } from '@lucide/vue'
import { computed, nextTick, ref, watch } from 'vue'
import { Button } from '@/components/ui/button'
import { Skeleton } from '@/components/ui/skeleton'
import { Spinner } from '@/components/ui/spinner'
import type { HeldPanel } from '../lib/dashboard'
import type { Ground } from '../lib/glance'
import { usePanelGlance } from '../lib/panel-glance'
import { W } from '../lib/words'
import PanelMark from './PanelMark.vue'
import TileLead from './TileLead.vue'

const props = withDefaults(defineProps<{ panel: HeldPanel; now: Date; size?: 'small' | 'wide' | 'tall' }>(), { size: 'small' })
const emit = defineEmits<{ press: []; retry: [] }>()

const { glance, isFirstRead, kept, name, status } = usePanelGlance(props)

const LEAST = { small: 'min-h-panel', wide: 'min-h-panel', tall: 'min-h-[calc(var(--min-height-panel)*2)]' }
const GROUNDS: Record<Ground, string> = {
  well: 'bg-linear-to-b from-niche-top to-niche-bottom text-niche-foreground',
  wanting: 'bg-warning-subtle text-warning-subtle-foreground',
  wrong: 'bg-destructive-subtle text-destructive',
  plain: 'bg-agent-tile text-agent-tile-foreground',
}
const ground = computed(() => (isFirstRead.value ? 'plain' : glance.value.ground))

// Whether a picture has the tile's right half, and its words the left.
const isBeside = computed(() => props.size === 'wide' && glance.value.lead.kind === 'item' && glance.value.lead.by === 'picture')

const title = ref<HTMLButtonElement | null>(null)
const again = ref<InstanceType<typeof Button> | null>(null)
watch(
  () => props.panel.failure,
  (failure) => {
    if (failure === null && again.value?.$el === document.activeElement) void nextTick(() => title.value?.focus({ preventScroll: true }))
  },
)
</script>

<template>
  <section
    data-testid="panel-tile"
    :data-size="size"
    :data-ground="ground"
    :class="['group/tile @container relative isolate flex min-w-0 flex-col overflow-hidden rounded-panel p-4', LEAST[size], GROUNDS[ground]]"
  >
    <div :class="['flex flex-1 flex-col', isBeside && 'w-[calc(50%-var(--spacing)*2)]']">
      <!-- Why it is not newer has a line of its own under the title, or the
           title's where the tile is wide enough for both. -->
      <div data-testid="tile-head" :class="['flex flex-wrap items-start gap-x-1.5 gap-y-1 text-xs font-medium', ground === 'plain' && 'text-muted-foreground']">
        <PanelMark :mark="glance.mark" />
        <!-- The title's box is a target's height round its words, and its
             ::after the whole tile. -->
        <h2 class="flex min-w-0 flex-1">
          <button
            ref="title"
            data-testid="tile-title"
            type="button"
            class="-my-3.5 min-w-target py-3.5 text-left after:absolute after:inset-0 after:z-1 after:rounded-panel after:transition-colors hover:after:bg-accent focus-visible:outline-none focus-visible:after:outline-3 focus-visible:after:-outline-offset-3 focus-visible:after:outline-ring active:after:bg-pressed motion-reduce:after:transition-none"
            :aria-label="name"
            @click="emit('press')"
          >
            <bdi class="line-clamp-2 wrap-anywhere">{{ glance.title }}</bdi>
          </button>
        </h2>
        <p v-if="kept" data-testid="tile-kept" :class="['order-last flex w-full gap-1.5 text-destructive', size === 'wide' && !isBeside && '@min-[20rem]:order-none @min-[20rem]:w-auto']" aria-hidden="true"><TriangleAlertIcon class="size-icon-sm shrink-0" />{{ kept }}</p>
        <Button
          v-if="panel.failure !== null"
          ref="again"
          data-testid="tile-retry"
          variant="ghost"
          size="round"
          type="button"
          class="z-2 -my-3.5 -mr-3 text-destructive before:border-transparent hover:text-destructive"
          :aria-label="W.dashboard.refresh(panel.title)"
          :aria-disabled="panel.refreshing ? 'true' : undefined"
          @click="emit('retry')"
        >
          <Spinner v-if="panel.refreshing" class="size-icon-sm" />
          <RotateCwIcon v-else class="size-icon-sm" />
        </Button>
      </div>

      <div v-if="isFirstRead" data-testid="tile-loading" class="flex flex-1 flex-col">
        <Skeleton class="mt-4 h-3 w-12" /><Skeleton class="mt-2 h-8 w-24" /><Skeleton class="mt-3 h-4 w-28" />
        <template v-if="size === 'tall'"><Skeleton class="mt-auto h-3 w-20" /><Skeleton class="mt-1.5 h-3.5 w-32" /><Skeleton class="mt-3 h-3 w-20" /><Skeleton class="mt-1.5 h-3.5 w-28" /></template>
      </div>
      <div v-else class="contents" aria-hidden="true"><TileLead :glance="glance" :size="size" :read="panel.at" /></div>
    </div>
    <p data-testid="tile-status" class="sr-only" role="status">{{ status }}</p>
  </section>
</template>
