<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <div
    data-slot="item-content"
    :class="cn('gap-1 flex min-w-0 flex-1 flex-col items-start [&+[data-slot=item-content]]:flex-none', props.class)"
  >
    <slot />
  </div>
</template>
