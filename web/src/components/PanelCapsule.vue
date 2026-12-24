<script setup lang="ts">
// PanelCapsule: a panel of the dashboard over the conversation, as wide as
// what it says, which opens in its place into the panel whole. It draws
// the panel as the dashboard holds it, by what lib/panel-glance.ts says of
// it, and knows no panel from another.
//
// Closed, it is two lines: above, small, when an item is, who wrote, or the
// panel's title; below, what is worth knowing. At its start stands the
// panel's mark, or a share's ring, or what the item is known by, who wrote
// or its picture. The mark is then small at its corner, but for a picture
// under the title, so that the eye is told which tool it is. A pair is its
// name and its value under the title, and the name gives way to the value
// where there is no room for both.
//
// Open, it is as wide as it is let be, and has the title over the panel's
// blocks, each by DashboardBlock.vue, which says what is suggested in one as
// `agent`'s, the agent's name, or "" where it is not known. One control, its
// first line, opens and closes it. Closed, it is named by the title and the
// glance's sentence; open, by the title alone, since the blocks say the
// rest, and described by why the panel is not newer, which they do not say.
// A press is said by `toggle`, and whether it is open is for whoever holds
// it to say.
//
// It stands on the theme's fill and blurs nothing: the layer that holds it
// has the one blur beneath every capsule. Under the pointer the fill is
// whole, so that the words hold over whatever passes with the pointer's
// shade on them. One whose glance has the ground of a tool that wants
// something, or of a failure, stands on that ground while it is closed.
// Where the panel could not be read again, what it showed stays, and why
// stands beside it.
import { ChevronUpIcon, TriangleAlertIcon } from '@lucide/vue'
import { computed, useId } from 'vue'
import { BlockText } from '@/components/ui/block'
import { Monogram } from '@/components/ui/monogram'
import { Picture } from '@/components/ui/picture'
import { Progress } from '@/components/ui/progress'
import { Skeleton } from '@/components/ui/skeleton'
import { drawnBlocks, type HeldPanel } from '../lib/dashboard'
import { timed, within, type Glance, type Ground } from '../lib/glance'
import { usePanelGlance } from '../lib/panel-glance'
import { W, isolated } from '../lib/words'
import DashboardBlock from './DashboardBlock.vue'
import PanelMark from './PanelMark.vue'

const props = defineProps<{ panel: HeldPanel; now: Date; agent: string; open?: boolean }>()
const emit = defineEmits<{ toggle: [] }>()

const { glance, isFirstRead, kept, name, status } = usePanelGlance(props)
const [WHOLE_ID, KEPT_ID] = [useId(), useId()]

// The two lines, `of` being what the second is said of, and what stands at
// their start where it is not the mark, with the mark at its corner or not.
interface Says {
  over: string
  main: string
  of?: string
  who?: string
  picture?: string
  isMarked?: boolean
  share?: { filled: number; label: string }
}
function saysOf({ title, lead }: Glance): Says {
  switch (lead.kind) {
    case 'item': {
      const { by, title: name, note, time, picture } = lead
      if (by === 'who') return { ...(note === null ? { over: title, main: name } : { over: name, main: note }), who: name, isMarked: true }
      const isDated = by !== 'title' && time !== null
      return { over: isDated ? timed(time) : title, main: name, ...(by === 'picture' && picture !== null && { picture, isMarked: isDated }) }
    }
    case 'share':
      return { over: title, main: lead.says, share: lead }
    case 'pair':
      return { over: title, of: lead.name, main: typeof lead.value === 'string' ? lead.value : within(lead.value) }
    default:
      return { over: title, main: lead.text }
  }
}
const says = computed(() => saysOf(glance.value))

// What a ground of its own gives the closed capsule, for its words and for
// its mark.
const TONES: Partial<Record<Ground, { ground: string; mark: string }>> = { wanting: { ground: 'bg-warning-subtle text-warning', mark: 'text-warning' }, wrong: { ground: 'bg-destructive-subtle text-destructive', mark: 'text-destructive' } }
const tone = computed(() => (isFirstRead.value ? undefined : TONES[glance.value.ground]))
const blocks = computed(() => drawnBlocks(props.panel))
</script>

<template>
  <div
    data-testid="panel-capsule"
    :data-open="open ? '' : undefined"
    :class="['relative max-w-full min-w-0 rounded-panel shadow-fill', open ? 'w-full' : 'w-fit', !open && tone ? tone.ground : 'bg-popover/fill text-popover-foreground transition-colors hover:bg-popover motion-reduce:transition-none']"
  >
    <button
      data-testid="capsule-control"
      type="button"
      :class="['flex w-full min-w-0 items-center gap-2.5 rounded-panel py-2 pl-2 text-left transition-colors hover:bg-accent focus-visible:-outline-offset-3 motion-reduce:transition-none', open ? 'pr-4' : 'pr-4.5']"
      :aria-label="open ? isolated(panel.title) : name"
      :aria-describedby="open && kept ? KEPT_ID : undefined"
      :aria-expanded="open ? 'true' : 'false'"
      :aria-controls="open ? WHOLE_ID : undefined"
      @click="emit('toggle')"
    >
      <span v-if="!open && !isFirstRead && (says.who || says.picture)" class="relative size-9 shrink-0">
        <Monogram v-if="says.who" :name="says.who" class="size-full bg-background" />
        <Picture v-else-if="says.picture" marks-lost :src="says.picture" :of="panel.at" class="size-full rounded-full" />
        <span v-if="says.isMarked" data-testid="capsule-corner" class="absolute -right-1.5 -bottom-1 grid size-4.5 place-items-center rounded-full bg-popover text-primary-text"><PanelMark :mark="glance.mark" class="size-3" /></span>
      </span>
      <span v-else-if="!open && !isFirstRead && says.share" class="grid size-9 shrink-0 place-items-center"><Progress :model-value="says.share.filled" :label="says.share.label" class="size-7" /></span>
      <span v-else :class="['grid size-9 shrink-0 place-items-center rounded-full bg-background', tone ? tone.mark : 'text-primary-text']"><PanelMark :mark="glance.mark" /></span>

      <span v-if="open" data-testid="capsule-lines" class="min-w-0 flex-1">
        <bdi class="block text-control font-semibold wrap-anywhere">{{ glance.title }}</bdi>
        <span v-if="kept" :id="KEPT_ID" data-testid="capsule-kept" class="block text-xs text-destructive"><TriangleAlertIcon class="-mt-0.5 mr-1 inline size-3" />{{ kept }}</span>
      </span>
      <span v-else data-testid="capsule-lines" class="min-w-0">
        <span :class="['flex flex-wrap items-center gap-x-1.5 text-xs', !tone && 'text-muted-foreground']">
          <bdi data-testid="capsule-over" class="max-w-full truncate">{{ isFirstRead ? glance.title : says.over }}</bdi>
          <span v-if="kept" data-testid="capsule-kept" class="text-destructive"><TriangleAlertIcon class="-mt-0.5 mr-1 inline size-3" />{{ kept }}</span>
        </span>
        <Skeleton v-if="isFirstRead" class="mt-1 mb-0.5 h-3.5 w-28" />
        <!-- What does not fit is taken of a pair's name, to the last of it. -->
        <span v-else class="flex gap-x-1 text-control leading-5 font-semibold tabular-nums">
          <bdi v-if="says.of !== undefined" data-testid="capsule-of" class="min-w-0 shrink-99999 truncate">{{ W.dashboard.spoken.of(says.of, '') }}</bdi>
          <bdi data-testid="capsule-main" class="min-w-0 truncate">{{ says.main }}</bdi>
        </span>
      </span>
      <ChevronUpIcon v-if="open" class="size-icon-sm shrink-0 text-muted-foreground" aria-hidden="true" />
    </button>
    <!-- The hairlines inside a block are the page's edge here, a step more
         than a card's, since the fill is lighter than a card in dark. -->
    <div v-if="open" :id="WHOLE_ID" data-testid="capsule-whole" class="px-0.5 pb-2 [--color-border-subtle:var(--color-border)]">
      <div v-if="isFirstRead" class="flex flex-col gap-2 px-4 py-3"><Skeleton class="h-3.5 w-40" /><Skeleton class="h-3.5 w-28" /></div>
      <BlockText v-else-if="!blocks.length" :text="says.main" />
      <DashboardBlock v-for="(block, index) in blocks" v-else :key="index" :block="block" :now="now" :agent="agent" />
    </div>
    <p data-testid="capsule-status" class="sr-only" role="status">{{ status }}</p>
  </div>
</template>
