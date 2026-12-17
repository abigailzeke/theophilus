<script setup lang="ts">
// MeterRing: a share as a small ring, then its label and its percentage,
// as the composer's row shows the context and the week's usage. The ring
// is a meter named by its label. With no value it is an empty ring, and
// only screen readers hear what it says. `warn` turns the ring amber.
import { computed, useId } from 'vue'

const props = withDefaults(
  defineProps<{
    label: string
    // The percentage read out, or null when there is none.
    value: number | null
    says: string
    // How much of the ring is filled, in percent: the value, unless given.
    filled?: number
    warn?: boolean
  }>(),
  { filled: undefined, warn: false },
)

const labelId = useId()
const fill = computed(() => props.filled ?? props.value ?? 0)
const meter = computed(() =>
  props.value === null
    ? {}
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
  <span
    data-testid="meter-ring"
    :data-warn="props.warn ? '' : undefined"
    class="group/meter inline-flex items-center gap-1.5 text-xs whitespace-nowrap text-muted-foreground tabular-nums"
  >
    <span class="flex" v-bind="meter">
      <svg viewBox="0 0 14 14" class="size-3.5 -rotate-90 fill-none stroke-3" aria-hidden="true" focusable="false">
        <circle cx="7" cy="7" r="5.5" class="stroke-meter-track" />
        <circle
          v-if="fill > 0"
          cx="7"
          cy="7"
          r="5.5"
          pathLength="100"
          :stroke-dasharray="`${fill} 100`"
          class="stroke-meter group-data-warn/meter:stroke-warning"
        />
      </svg>
    </span>
    <span class="flex gap-1">
      <span :id="labelId" data-testid="meter-ring-label">{{ props.label }}</span>
      <span data-testid="meter-ring-says" :class="{ 'sr-only': props.value === null }" :aria-hidden="props.value === null ? undefined : 'true'">{{ props.says }}</span>
    </span>
  </span>
</template>
