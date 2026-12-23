<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// What a dialog holds, which scrolls inside it when it is taller than the
// window leaves it, and moves nothing behind the dialog at its ends.
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <div
    data-slot="dialog-body"
    :class="cn('min-h-0 flex-1 overflow-x-hidden overflow-y-auto overscroll-contain px-4 pb-6 md:px-6', props.class)"
  >
    <slot />
  </div>
</template>
