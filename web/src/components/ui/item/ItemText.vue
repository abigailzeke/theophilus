<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// A row's plain words, where it has no title: in the text's own colour, as
// A draws a saved permission, beside the row's actions.
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <p
    data-slot="item-text"
    :class="cn('min-w-0 flex-1 text-sm wrap-anywhere', props.class)"
  >
    <slot />
  </p>
</template>
