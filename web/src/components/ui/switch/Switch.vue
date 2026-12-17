<script setup lang="ts">
import type { SwitchRootEmits, SwitchRootProps } from 'reka-ui'
import type { HTMLAttributes } from 'vue'
import { reactiveOmit } from '@vueuse/core'
import { computed, useAttrs } from 'vue'
import { cn } from '@/lib/utils'
import {
  SwitchRoot,
  SwitchThumb,
  useForwardPropsEmits,
} from 'reka-ui'

// A's switch is a whole row, and the row is the target: its words on the
// left, from the default slot, which name it; then its state in a word,
// from the state slot, drawn for the eye alone, since the switch says its
// state itself; and the track on the right.
const props = defineProps<SwitchRootProps & {
  class?: HTMLAttributes['class']
}>()

const emits = defineEmits<SwitchRootEmits>()

const delegatedProps = reactiveOmit(props, 'class')

const forwarded = useForwardPropsEmits(delegatedProps, emits)

// Held by disabled, or by aria-disabled, which keeps the focus: either way
// it is drawn held, by the theme's data-disabled, and takes no press.
const attrs = useAttrs()
const held = computed(() => props.disabled || String(attrs['aria-disabled']) === 'true')

function refuse(event: Event) {
  if (!held.value) return
  event.preventDefault()
  event.stopImmediatePropagation()
}
</script>

<template>
  <SwitchRoot
    v-slot="slotProps"
    data-slot="switch"
    v-bind="forwarded"
    :data-disabled="held ? '' : undefined"
    :class="cn(
      'group/switch flex w-full min-h-target items-center gap-3 text-left data-disabled:cursor-not-allowed',
      props.class,
    )"
    @click.capture="refuse"
    @keydown.enter.capture="refuse"
  >
    <span data-slot="switch-label" class="min-w-0 flex-1 text-base font-medium group-data-disabled/switch:text-muted-foreground">
      <slot v-bind="slotProps" />
    </span>
    <span v-if="$slots.state" data-slot="switch-state" aria-hidden="true" class="text-sm text-muted-foreground">
      <slot name="state" v-bind="slotProps" />
    </span>
    <span
      data-slot="switch-track"
      aria-hidden="true"
      class="flex h-6 w-11 shrink-0 items-center rounded-full border border-input bg-muted p-0.75 transition-colors motion-reduce:transition-none group-data-checked/switch:border-primary-edge group-data-checked/switch:bg-primary group-data-disabled/switch:border-dashed group-data-disabled/switch:bg-transparent"
    >
      <SwitchThumb
        data-slot="switch-thumb"
        :data-disabled="held ? '' : undefined"
        class="pointer-events-none block size-4 rounded-full bg-muted-foreground data-checked:ms-auto data-checked:bg-primary-foreground data-disabled:bg-input"
      />
    </span>
  </SwitchRoot>
</template>
