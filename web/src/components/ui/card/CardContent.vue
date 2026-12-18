<script setup lang="ts">
import type { PrimitiveProps } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import { Primitive } from 'reka-ui'
import { cn } from '@/lib/utils'

// A group of the card: a div, or the element it is given, such as a
// section named by its heading, as Settings' groups are. Its wider room on
// a wide screen is taken in height only with a fine pointer, so that a
// phone on its side keeps its height.
const props = withDefaults(defineProps<PrimitiveProps & {
  class?: HTMLAttributes['class']
}>(), {
  as: 'div',
})
</script>

<template>
  <Primitive
    data-slot="card-content"
    :as="as"
    :as-child="asChild"
    :class="cn('gap-4 px-4 py-5 md:px-6 md:pointer-fine:py-6 flex flex-col', props.class)"
  >
    <slot />
  </Primitive>
</template>
