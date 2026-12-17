<script setup lang="ts">
// MeterBar: a share as a labelled bar, of MeterRing's design and scale: its
// label and its percentage on one line, and the bar under them, as Settings
// draws the context and the week's usage. The bar is a meter named by its
// label. With no value it is an empty track, and only screen readers hear
// what it says.
import { computed, useId } from 'vue'

const props = withDefaults(
  defineProps<{
    label: string
    // The percentage read out, or null when there is none.
    value: number | null
    says: string
    // How much of the bar is filled, in percent: the value, unless given.
    filled?: number
  }>(),
  { filled: undefined },
)

const labelId = useId()
const fill = computed(() => props.filled ?? props.value ?? 0)
const meter = computed(() =>
  props.value === null
    ? { 'aria-hidden': 'true' as const }
    : {
        role: 'meter',
        'aria-labelledby': labelId,
        'aria-valuemin': 0,
        'aria-valuemax': 100,
        'aria-valuenow': props.value,
        'aria-valuetext': props.says,
      },
)
</script>

<template>
  <div data-testid="meter-bar" class="flex flex-wrap items-baseline gap-x-3 gap-y-2">
    <span :id="labelId" data-testid="meter-bar-label" class="min-w-0 flex-1 text-base font-medium">{{ props.label }}</span>
    <span data-testid="meter-bar-says" class="text-sm leading-6 text-muted-foreground tabular-nums" :class="{ 'sr-only': props.value === null }" :aria-hidden="props.value === null ? undefined : 'true'">{{ props.says }}</span>
    <!-- The fill's width is its share of the bar's hundred units. -->
    <svg viewBox="0 0 100 6" preserveAspectRatio="none" class="h-1.5 w-full" v-bind="meter">
      <rect width="100" height="6" rx="1" class="fill-meter-track" />
      <rect v-if="fill > 0" data-testid="meter-bar-fill" :width="fill" height="6" rx="1" class="fill-meter" />
    </svg>
  </div>
</template>
