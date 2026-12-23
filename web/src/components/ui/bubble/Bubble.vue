<script setup lang="ts">
import type { PrimitiveProps } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import type { BubbleVariants } from '.'
import { reactiveOmit } from '@vueuse/core'
import { cn } from '@/lib/utils'
import { Primitive } from 'reka-ui'
import { computed, provide } from 'vue'
import { BUBBLE, bubbleVariants } from '.'

// A ground for lines of words, or for one control, that stand over a view
// passing beneath them. Over any content, a picture black in light or
// white in dark among it, the theme's ink holds 4.5 to 1 on it, and a
// control's mark 3 to 1: at rest, held, and in the warning's amber, under
// the pointer as well.
const props = withDefaults(defineProps<PrimitiveProps & {
  holds?: BubbleVariants['holds']
  class?: HTMLAttributes['class']
}>(), {
  as: 'div',
  holds: 'words',
})

const delegatedProps = reactiveOmit(props, 'class', 'holds')

provide(BUBBLE, computed(() => props.holds === 'control'))
</script>

<template>
  <Primitive
    data-slot="bubble"
    :data-holds="holds"
    v-bind="delegatedProps"
    :class="cn(bubbleVariants({ holds }), props.class)"
  >
    <slot />
  </Primitive>
</template>
