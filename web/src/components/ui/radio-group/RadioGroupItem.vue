<script setup lang="ts">
import type { RadioGroupItemProps } from 'reka-ui'

import type { HTMLAttributes } from 'vue'
import { reactiveOmit } from '@vueuse/core'
import { cn } from '@/lib/utils'
import {
  RadioGroupItem,
  useForwardProps,
} from 'reka-ui'

const props = defineProps<RadioGroupItemProps & { class?: HTMLAttributes['class'] }>()

const delegatedProps = reactiveOmit(props, 'class')

const forwardedProps = useForwardProps(delegatedProps)
</script>

<template>
  <!-- A segment of A's segmented choice: its words, filled with the green
       when chosen, and in the muted fill when chosen and held. Its words
       wrap inside it, so that it never leaves its pill. -->
  <RadioGroupItem
    data-slot="radio-group-item"
    v-bind="forwardedProps"
    :class="
      cn(
        'inline-flex min-h-target min-w-target items-center justify-center rounded-full border border-transparent px-4 text-center text-control font-medium wrap-anywhere transition-colors motion-reduce:transition-none data-checked:border-primary-edge data-checked:bg-primary data-checked:text-primary-foreground data-disabled:cursor-not-allowed data-disabled:bg-transparent data-disabled:text-muted-foreground data-disabled:data-checked:border-transparent data-disabled:data-checked:bg-muted',
        props.class,
      )
    "
  >
    <slot />
  </RadioGroupItem>
</template>
