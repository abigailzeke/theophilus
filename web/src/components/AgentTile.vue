<script setup lang="ts">
// AgentTile: one tile of the agent's, as A draws it: white with its
// hairline in light and the night's tile in dark, or, quiet, the pale grey
// tile with grey words of an earlier session; the first of a reply with
// its corner toward him, but for an earlier one, drawn with no portrait.
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

const props = defineProps<{ quiet?: boolean; first?: boolean; class?: HTMLAttributes['class'] }>()
</script>

<template>
  <div
    :class="
      cn(
        'min-w-0 max-w-full rounded-tile border px-3.5 py-2.5 text-base wrap-anywhere',
        props.quiet ? 'border-transparent bg-muted text-muted-foreground' : 'border-agent-tile-edge bg-agent-tile text-agent-tile-foreground',
        !props.quiet && props.first && 'rounded-tl-tile-tail',
        props.class,
      )
    "
  >
    <slot />
  </div>
</template>
