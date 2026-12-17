<script setup lang="ts">
import type { RadioGroupRootEmits, RadioGroupRootProps } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import { reactiveOmit } from '@vueuse/core'
import { cn } from '@/lib/utils'
import { RadioGroupRoot, useForwardPropsEmits } from 'reka-ui'

const props = defineProps<RadioGroupRootProps & { class?: HTMLAttributes['class'] }>()
const emits = defineEmits<RadioGroupRootEmits>()

const delegatedProps = reactiveOmit(props, 'class')

const forwarded = useForwardPropsEmits(delegatedProps, emits)
</script>

<template>
  <!-- A's segmented choice: its segments side by side in one edged pill,
       and on a second row of it when their words cannot all fit. -->
  <RadioGroupRoot
    v-slot="slotProps"
    data-slot="radio-group"
    :class="cn('inline-flex max-w-full flex-wrap self-start rounded-full border border-input bg-card data-disabled:border-dashed data-disabled:bg-transparent', props.class)"
    v-bind="forwarded"
  >
    <slot v-bind="slotProps" />
  </RadioGroupRoot>
</template>
