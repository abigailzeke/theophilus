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
       and on a second row of it when their words cannot all fit. The pill
       keeps the corner of one row, half a target and its edge, so that a
       chosen segment on any row sits inside its curve. -->
  <RadioGroupRoot
    v-slot="slotProps"
    data-slot="radio-group"
    :class="cn('inline-flex max-w-full flex-wrap self-start rounded-[calc(var(--spacing-target)/2+1px)] border border-input bg-card data-disabled:border-dashed data-disabled:bg-transparent', props.class)"
    v-bind="forwarded"
  >
    <slot v-bind="slotProps" />
  </RadioGroupRoot>
</template>
