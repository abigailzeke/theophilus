<script setup lang="ts">
// PanelSays: what an opened panel says first where that is a state, or one
// line and nothing more, or what one says of itself while it holds nothing: its
// mark, or its icon, in the App's niche, in the colour of that state, what it
// says, large, as on its tile, and a line under it. A tool
// that only says that it is there is opened to this, and to what follows.
//
// An `old` one is no larger than the words round it, and in grey, as on its
// tile: it is a claim about now, and what is so now is not known. Its niche
// is in grey with it, but where its ground is a colour of its own.
import { computed } from 'vue'
import type { Ground } from '../lib/glance'
import type { Kind, Mark } from '../lib/panel-mark'
import PanelMark from './PanelMark.vue'

const props = defineProps<{ mark: Mark; kind: Kind | null; icon: string | null; ground: Ground; text: string; line?: string; old?: boolean }>()

const NICHES: Record<Ground, string> = {
  well: 'from-niche-top to-niche-bottom text-niche-foreground',
  plain: 'from-niche-top to-niche-bottom text-niche-foreground',
  wanting: 'from-warning-subtle to-warning-subtle text-warning',
  wrong: 'from-destructive-subtle to-destructive-subtle text-destructive',
}
const niche = computed(() => (props.old && props.ground === 'plain' ? 'from-muted to-muted text-muted-foreground' : NICHES[props.ground]))
</script>

<template>
  <div data-testid="panel-says" :data-ground="ground" :data-old="old ? '' : undefined" class="flex flex-col items-center px-6 pt-2 pb-6 text-center">
    <span aria-hidden="true" :class="['grid h-23 w-19 place-items-center rounded-t-full rounded-b-lg bg-linear-to-b', niche]"><PanelMark :mark="mark" :kind="kind" :icon="icon" class="mt-3 size-8" /></span>
    <p :class="['mt-5 font-heading font-semibold text-balance wrap-anywhere', old ? 'text-base text-muted-foreground' : 'text-xl']"><bdi>{{ text }}</bdi></p>
    <p v-if="line" class="mt-1 text-pretty text-muted-foreground wrap-anywhere"><bdi>{{ line }}</bdi></p>
  </div>
</template>
