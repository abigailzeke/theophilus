<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// The ground beneath what floats over a scrolling view's upper edge: what
// passes is blurred until no letter of it can be read, and runs into the
// page's own ground at the edge itself. It fills the part it is placed in,
// and at that part's foot there is none of it: it gives way over the last
// points above the foot, below whatever floats there. Each layer blurs what
// the one before it left, and gives way higher up, so that what passes grows
// sharp without a step.
// Where each gives way is a share of the theme's top-foot, the room between
// what floats there and the foot: the first two are whole down to the foot
// of what floats, so that no letter is read beside it, and give way over all
// of that room, the first to the very foot and the next to a third above it,
// so that the blur begins from nothing. Only the last begins to give way
// higher. Where the theme has the ground solid, as where nothing can be
// blurred, the ground holds its strength down to there too, and hides what
// passes by itself.
const props = defineProps<{ class?: HTMLAttributes['class'] }>()

const LAYERS = [
  'backdrop-blur-[2px] mask-b-from-[calc(100%-var(--spacing-top-foot))] mask-b-to-100%',
  'backdrop-blur-[4px] mask-b-from-[calc(100%-var(--spacing-top-foot))] mask-b-to-[calc(100%-var(--spacing-top-foot)/3)]',
  'backdrop-blur-[8px] mask-b-from-[calc(100%-var(--spacing-top-foot)*14/9)] mask-b-to-[calc(100%-var(--spacing-top-foot)/3)]',
]
</script>

<template>
  <div data-slot="scroll-edge" aria-hidden="true" :class="cn('pointer-events-none absolute inset-0 -z-1', props.class)">
    <div v-for="layer in LAYERS" :key="layer" class="absolute inset-0" :class="layer" />
    <div class="absolute inset-0 bg-linear-to-b from-background from-1% via-background/scroll-edge via-40% to-transparent solid:via-[calc(100%-var(--spacing-top-foot))]" />
  </div>
</template>
