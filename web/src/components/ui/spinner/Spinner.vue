<script setup lang="ts">
import type { HTMLAttributes } from 'vue'

import { cn } from '@/lib/utils'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<!-- A's spinner: an arc turning on its track, in the meter's colours. It
     stands still under reduced motion, and a screen reader passes over it,
     since the words beside it say what is happening. -->
<template>
  <svg
    data-slot="spinner"
    viewBox="0 0 16 16"
    stroke-width="2.5"
    stroke-linecap="round"
    aria-hidden="true"
    focusable="false"
    :class="cn('size-3.5 shrink-0 fill-none animate-spin motion-reduce:animate-none', props.class)"
  >
    <circle cx="8" cy="8" r="6" class="stroke-meter-track" />
    <circle cx="8" cy="8" r="6" pathLength="100" stroke-dasharray="30 100" class="stroke-meter" />
  </svg>
</template>
