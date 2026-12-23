<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// The row over a dialog's body, which stays where it is as the body
// scrolls: what it holds stands at its end, as a DialogClose does.
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <div
    data-slot="dialog-header"
    :class="cn('flex flex-none items-center justify-end gap-2 p-1.5', props.class)"
  >
    <slot />
  </div>
</template>
