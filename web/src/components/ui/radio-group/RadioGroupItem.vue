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
       when chosen. -->
  <RadioGroupItem
    data-slot="radio-group-item"
    v-bind="forwardedProps"
    :class="
      cn(
        'inline-flex min-h-target min-w-target shrink-0 items-center justify-center rounded-full border border-transparent px-4 text-control font-medium whitespace-nowrap transition-colors motion-reduce:transition-none data-checked:border-primary-edge data-checked:bg-primary data-checked:text-primary-foreground data-disabled:cursor-not-allowed data-disabled:border-dashed data-disabled:bg-transparent data-disabled:text-muted-foreground data-disabled:data-checked:border-input',
        props.class,
      )
    "
  >
    <slot />
  </RadioGroupItem>
</template>
