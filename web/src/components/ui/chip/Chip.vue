<script setup lang="ts">
import type { PrimitiveProps } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import { reactiveOmit } from '@vueuse/core'
import { cn } from '@/lib/utils'
import { Primitive } from 'reka-ui'

// A's chip: a choice in force, as a pill of the control's edge on the card,
// its words and then the ChipRemove that takes it away, whose target of 44
// inside the edge gives the pill its height.
const props = withDefaults(defineProps<PrimitiveProps & {
  class?: HTMLAttributes['class']
}>(), {
  as: 'span',
})

const delegatedProps = reactiveOmit(props, 'class')
</script>

<template>
  <Primitive
    data-slot="chip"
    v-bind="delegatedProps"
    :class="cn('inline-flex max-w-full min-w-0 items-center rounded-control border border-input bg-card pl-4 text-sm font-medium wrap-anywhere', props.class)"
  >
    <slot />
  </Primitive>
</template>
