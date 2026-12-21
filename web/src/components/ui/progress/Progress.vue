<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { ProgressRoot } from 'reka-ui'
import { computed } from 'vue'
import { cn } from '@/lib/utils'

// A's progress: how much of a thing has gone, as a ring on its track in the
// meter's colours, the spinner's size and stroke, filled clockwise from
// the top; where the spinner stands for a wait whose end is not known. A
// screen reader hears a progress bar, named by `label`, at its value in
// percent, from 0 to 100.
const props = defineProps<{
  modelValue: number
  label: string
  class?: HTMLAttributes['class']
}>()

const value = computed(() => Math.min(100, Math.max(0, Math.round(props.modelValue))))
</script>

<template>
  <ProgressRoot
    data-slot="progress"
    :model-value="value"
    :get-value-label="() => props.label"
    :class="cn('inline-flex size-3.5 shrink-0', props.class)"
  >
    <svg viewBox="0 0 16 16" stroke-width="2.5" stroke-linecap="round" class="size-full -rotate-90 fill-none" aria-hidden="true" focusable="false">
      <circle cx="8" cy="8" r="6" class="stroke-meter-track" />
      <circle v-if="value > 0" data-slot="progress-indicator" cx="8" cy="8" r="6" pathLength="100" :stroke-dasharray="`${value} 100`" class="stroke-meter" />
    </svg>
  </ProgressRoot>
</template>
