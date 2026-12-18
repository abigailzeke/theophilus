<script setup lang="ts">
import type { CheckboxRootEmits, CheckboxRootProps } from 'reka-ui'

import type { HTMLAttributes } from 'vue'
import { CheckIcon } from '@lucide/vue'
import { reactiveOmit } from '@vueuse/core'
import { cn } from '@/lib/utils'
import { CheckboxIndicator, CheckboxRoot, useForwardPropsEmits } from 'reka-ui'

// A's checkbox: a box of 20 on the card in the control's edge, checked in
// her green with its check in white at the board's stroke of 2.5, and held
// dashed and empty. The row round it, a label that holds it and its words,
// is its target of 44, so it draws no target of its own; and the theme's
// ring shows when the keyboard focuses it.
const props = defineProps<CheckboxRootProps & { class?: HTMLAttributes['class'] }>()
const emits = defineEmits<CheckboxRootEmits>()

const delegatedProps = reactiveOmit(props, 'class')

const forwarded = useForwardPropsEmits(delegatedProps, emits)
</script>

<template>
  <CheckboxRoot
    v-slot="slotProps"
    data-slot="checkbox"
    v-bind="forwarded"
    :class="cn('border-input bg-card text-primary-foreground data-checked:border-primary-edge data-checked:bg-primary disabled:border-dashed disabled:border-input disabled:bg-transparent disabled:text-muted-foreground flex size-5 items-center justify-center rounded-xs border peer shrink-0 disabled:cursor-not-allowed', props.class)"
  >
    <CheckboxIndicator
      data-slot="checkbox-indicator"
      class="[&>svg]:size-3.5 grid place-content-center text-current transition-none"
    >
      <slot v-bind="slotProps">
        <CheckIcon :stroke-width="2.5" aria-hidden="true" />
      </slot>
    </CheckboxIndicator>
  </CheckboxRoot>
</template>
