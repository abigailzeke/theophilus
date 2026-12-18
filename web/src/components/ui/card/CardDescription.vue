<script setup lang="ts">
import type { PrimitiveProps } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import { Primitive } from 'reka-ui'
import { cn } from '@/lib/utils'

// A group's line: a div, or the element it is given, such as a paragraph.
const props = withDefaults(defineProps<PrimitiveProps & {
  class?: HTMLAttributes['class']
}>(), {
  as: 'div',
})
</script>

<template>
  <Primitive
    data-slot="card-description"
    :as="as"
    :as-child="asChild"
    :class="cn('text-muted-foreground text-sm', props.class)"
  >
    <slot />
  </Primitive>
</template>
