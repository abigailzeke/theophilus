<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// Where words will stand while they are read: a line of the meter's track,
// its size the caller's, that breathes, and is still under reduced motion.
// A screen reader passes over it, since words elsewhere say what is on its
// way.
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <span
    data-slot="skeleton"
    aria-hidden="true"
    :class="cn('block max-w-full animate-pulse rounded-full bg-meter-track motion-reduce:animate-none', props.class)"
  />
</template>
