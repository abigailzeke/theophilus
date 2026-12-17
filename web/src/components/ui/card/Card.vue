<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

// A's card holds a section's groups, each a CardContent, split by
// hairlines. A group's title and its line are a CardHeader inside it, and
// its actions a CardFooter.
const props = defineProps<{
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <div
    data-slot="card"
    :class="cn('bg-card text-card-foreground rounded-card border border-border-subtle divide-y divide-border-subtle flex flex-col', props.class)"
  >
    <slot />
  </div>
</template>
