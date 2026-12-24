<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// The ground beneath what floats over a scrolling view's upper edge: a fade,
// the page's own ground, whole at the edge, where nothing of what passes is
// seen, and less of it by the same step at every point below, down to none
// at the foot of the part it is placed in, which it fills. It blurs nothing:
// a blur hides a letter as well at the foot as at the edge, and would hold
// the fade at one strength. Where the page is drawn beneath a phone's status
// area, the part reaches up over that area, and the fade begins at the
// screen's own edge, behind the clock.
// Where the theme has the ground solid, it is whole down to the foot of what
// floats there, and gives way in the theme's top-foot, the room below that.
const props = defineProps<{ class?: HTMLAttributes['class'] }>()
</script>

<template>
  <div
    data-slot="scroll-edge"
    aria-hidden="true"
    :class="cn('pointer-events-none absolute inset-0 -z-1 bg-linear-to-b from-background to-transparent solid:from-[calc(100%-var(--spacing-top-foot))]', props.class)"
  />
</template>
