<script setup lang="ts">
import type { HTMLAttributes } from 'vue'

import { cn } from '@/lib/utils'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()

// Each dot rises and brightens in turn. Under reduced motion all three
// stand still, fading from the first to the last.
const DOTS = [
  'motion-reduce:opacity-90',
  'animation-delay-150 motion-reduce:opacity-60',
  'animation-delay-300 motion-reduce:opacity-35',
].map(
  (each) =>
    `size-1.5 rounded-full bg-muted-foreground animate-in fade-in-35 slide-in-from-bottom-0.5 animation-duration-600 direction-alternate repeat-infinite fill-mode-backwards ease-standard motion-reduce:animate-none ${each}`,
)
</script>

<!-- A's three dots, for words on their way from someone: as tall as a line
     of the body's words, so that the words take their place with nothing
     moved. A screen reader passes over them, since the words beside them
     say who is replying. -->
<template>
  <span data-slot="typing-dots" aria-hidden="true" :class="cn('flex h-6 w-fit items-center gap-1.25', props.class)">
    <span v-for="dot in DOTS" :key="dot" data-slot="typing-dot" :class="dot"></span>
  </span>
</template>
