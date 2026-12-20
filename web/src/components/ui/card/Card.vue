<script setup lang="ts">
import type { PrimitiveProps } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import { Primitive } from 'reka-ui'
import { cn } from '@/lib/utils'

// A's card holds a section's groups, each a CardContent, split by
// hairlines. A group's title and its line are a CardHeader inside it, and
// its actions a CardFooter. It is a div, or the element it is given, such
// as a fieldset drawn as a card.
const props = withDefaults(defineProps<PrimitiveProps & {
  class?: HTMLAttributes['class']
}>(), {
  as: 'div',
})
</script>

<template>
  <Primitive
    data-slot="card"
    :as="as"
    :as-child="asChild"
    :class="cn('bg-card text-card-foreground rounded-card border border-border-subtle divide-y divide-border-subtle flex flex-col', props.class)"
  >
    <slot />
  </Primitive>
</template>
