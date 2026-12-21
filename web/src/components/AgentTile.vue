<script setup lang="ts">
// AgentTile: one tile of the agent's, as A draws it: white with its
// hairline in light and the night's tile in dark, or, quiet, the pale grey
// tile with grey words of an earlier session; the first of a reply with
// its corner toward his side, but for an earlier one. Its tones are the
// conversation's own (lib/tiles.ts).
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'
import { toneClasses, toneOf } from '../lib/tiles'

const props = defineProps<{ quiet?: boolean; first?: boolean; class?: HTMLAttributes['class'] }>()
</script>

<template>
  <div
    :class="
      cn(
        'min-w-0 max-w-full rounded-tile border px-3.5 py-2.5 text-base wrap-anywhere',
        toneClasses(toneOf('agent', props.quiet)),
        !props.quiet && props.first && 'rounded-tl-tile-tail',
        props.class,
      )
    "
  >
    <slot />
  </div>
</template>
