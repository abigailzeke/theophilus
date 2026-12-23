<script setup lang="ts">
// PanelCapsule: a panel of the dashboard over the conversation, as wide as
// what it says, which opens in its place into the panel whole. It draws
// the panel as the dashboard holds it, by what lib/panel-glance.ts says of
// it, and knows no panel from another.
//
// Closed, it is two lines: above, small, when an item is, who wrote, what a
// pair names, or the panel's title; below, what is worth knowing. At its
// start stands what the item is known by, who wrote or its picture, or a
// share's ring, or the panel's mark. Open, it is as wide as it is let be,
// and has the title over the panel's blocks, each by DashboardBlock.vue. One
// control, its first line, opens and closes it, named by the title and the
// glance's sentence; a press is said by `toggle`, and whether it is open
// is for whoever holds it to say.
//
// It stands on the theme's fill and blurs nothing: the layer that holds it
// has the one blur beneath every capsule. One whose tool wants something,
// or has failed, stands on that state's own ground while it is closed.
// Where the panel could not be read again, what it showed stays, and why
// stands beside it.
import { ChevronUpIcon, TriangleAlertIcon } from '@lucide/vue'
import { computed, useId } from 'vue'
import { BlockText } from '@/components/ui/block'
import { Monogram } from '@/components/ui/monogram'
import { Progress } from '@/components/ui/progress'
import { Skeleton } from '@/components/ui/skeleton'
import { drawnBlocks, type HeldPanel } from '../lib/dashboard'
import { timed, type Glance } from '../lib/glance'
import { usePanelGlance } from '../lib/panel-glance'
import DashboardBlock from './DashboardBlock.vue'
import PanelMark from './PanelMark.vue'
import PanelPicture from './PanelPicture.vue'

const props = defineProps<{ panel: HeldPanel; now: Date; open?: boolean }>()
const emit = defineEmits<{ toggle: [] }>()

const { glance, isFirstRead, kept, name, status } = usePanelGlance(props)
const WHOLE_ID = useId()

// The two lines, and what stands at their start where it is not the mark.
interface Says {
  over: string
  main: string
  who?: string
  picture?: string
  share?: { filled: number; label: string }
}
function saysOf({ title, lead }: Glance): Says {
  switch (lead.kind) {
    case 'item':
      if (lead.by === 'who') return lead.note === null ? { over: title, main: lead.title, who: lead.title } : { over: lead.title, main: lead.note, who: lead.title }
      return { over: lead.by !== 'title' && lead.time ? timed(lead.time) : title, main: lead.title, picture: lead.by === 'picture' ? (lead.picture ?? undefined) : undefined }
    case 'share':
      return { over: title, main: lead.says, share: lead }
    case 'pair':
      return { over: lead.name, main: typeof lead.value === 'string' ? lead.value : timed(lead.value) }
    default:
      return { over: title, main: lead.text }
  }
}
const says = computed(() => saysOf(glance.value))

// What a state gives the closed capsule for its ground and its words. One
// that only could not be read again is no failure of what it shows.
const TONES = { wanting: { ground: 'bg-warning-subtle text-warning', mark: 'text-warning' }, wrong: { ground: 'bg-destructive-subtle text-destructive', mark: 'text-destructive' } }
const tone = computed(() => {
  const { ground, lead, failure } = glance.value
  if (isFirstRead.value || (ground !== 'wanting' && ground !== 'wrong')) return null
  const isKept = ground === 'wrong' && failure !== null && lead.kind !== 'nothing' && !(lead.kind === 'status' && lead.tone === 'wrong')
  return isKept ? null : TONES[ground]
})
const blocks = computed(() => drawnBlocks(props.panel))
</script>

<template>
  <div
    data-testid="panel-capsule"
    :data-open="open ? '' : undefined"
    :class="['relative max-w-full min-w-0 rounded-panel shadow-fill', open ? 'w-full' : 'w-fit', !open && tone ? tone.ground : 'bg-popover/fill text-popover-foreground']"
  >
    <button
      data-testid="capsule-control"
      type="button"
      :class="['flex min-h-13 w-full min-w-0 items-center gap-2.5 rounded-panel py-2 pl-2 text-left transition-colors hover:bg-accent focus-visible:-outline-offset-3 motion-reduce:transition-none', open ? 'pr-4' : 'pr-4.5']"
      :aria-label="name"
      :aria-expanded="open ? 'true' : 'false'"
      :aria-controls="open ? WHOLE_ID : undefined"
      @click="emit('toggle')"
    >
      <Monogram v-if="!open && !isFirstRead && says.who" :name="says.who" class="size-9 bg-background" />
      <PanelPicture v-else-if="!open && !isFirstRead && says.picture" :picture="says.picture" :read="panel.at" class="size-9 shrink-0 rounded-full" />
      <span v-else-if="!open && !isFirstRead && says.share" class="grid size-9 shrink-0 place-items-center"><Progress :model-value="says.share.filled" :label="says.share.label" class="size-7" /></span>
      <span v-else :class="['grid size-9 shrink-0 place-items-center rounded-full bg-background', tone ? tone.mark : 'text-primary-text']"><PanelMark :mark="glance.mark" /></span>

      <span v-if="open" data-testid="capsule-lines" class="min-w-0 flex-1">
        <bdi class="block text-control font-semibold wrap-anywhere">{{ glance.title }}</bdi>
        <span v-if="kept && !isFirstRead" data-testid="capsule-kept" class="block text-xs text-destructive"><TriangleAlertIcon class="-mt-0.5 mr-1 inline size-3" />{{ kept }}</span>
      </span>
      <span v-else data-testid="capsule-lines" class="min-w-0">
        <span :class="['flex flex-wrap items-center gap-x-1.5 text-xs', !tone && 'text-muted-foreground']">
          <bdi data-testid="capsule-over" class="max-w-full truncate">{{ isFirstRead ? glance.title : says.over }}</bdi>
          <span v-if="kept && !isFirstRead" data-testid="capsule-kept" class="text-destructive"><TriangleAlertIcon class="-mt-0.5 mr-1 inline size-3" />{{ kept }}</span>
        </span>
        <Skeleton v-if="isFirstRead" class="mt-1 mb-0.5 h-3.5 w-28" />
        <bdi v-else data-testid="capsule-main" class="block truncate text-control leading-5 font-semibold tabular-nums">{{ says.main }}</bdi>
      </span>
      <ChevronUpIcon v-if="open" class="size-icon-sm shrink-0 text-muted-foreground" aria-hidden="true" />
    </button>
    <!-- The hairlines inside a block are the page's edge here, a step more
         than a card's, since the fill is lighter than a card in dark. -->
    <div v-if="open" :id="WHOLE_ID" data-testid="capsule-whole" class="px-0.5 pb-2 [--color-border-subtle:var(--color-border)]">
      <div v-if="isFirstRead" class="flex flex-col gap-2 px-4 py-3"><Skeleton class="h-3.5 w-40" /><Skeleton class="h-3.5 w-28" /></div>
      <BlockText v-else-if="!blocks.length" :text="says.main" />
      <DashboardBlock v-for="(block, index) in blocks" v-else :key="index" :block="block" :now="now" />
    </div>
    <p data-testid="capsule-status" class="sr-only" role="status">{{ status }}</p>
  </div>
</template>
