<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// The room that is left in something of a height of its own, and as much of
// what it is given as there is room for: each part whole, a line of its own
// or a few, from the first on. It takes no height from what it holds, so
// that nothing in it makes what it stands in any higher. What finds no room
// wraps into a column past its side, which is cut away, so that no line is
// ever cut through its letters. So its parts are written in the order in
// which they are worth keeping.
//
// Words that may run on are given the theme's `line-clamp-room`, which ends
// them after as many lines as there is room for here.
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <div
    data-slot="room"
    :class="cn('flex min-h-0 min-w-0 flex-1 flex-col flex-wrap content-start overflow-hidden [container-type:size] *:w-full', props.class)"
  >
    <slot />
  </div>
</template>
