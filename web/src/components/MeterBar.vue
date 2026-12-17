<script setup lang="ts">
// MeterBar: a share, from 0 to 1, as a labelled bar: its label and the
// share in words on one line, and the bar under them, as Settings draws
// the context and the week's usage. The bar is a meter named by its label,
// and its values are the share's. With no share it is an empty track, and
// only screen readers hear what it says.
import { computed, useId } from 'vue'

const props = defineProps<{
  label: string
  // The share, from 0 to 1, or null when there is none.
  share: number | null
  // The share in words, as it is shown and read out.
  says: string
}>()

const labelId = useId()
const meter = computed(() =>
  props.share === null
    ? { 'aria-hidden': 'true' as const }
    : {
        role: 'meter',
        'aria-labelledby': labelId,
        'aria-valuemin': 0,
        'aria-valuemax': 1,
        'aria-valuenow': props.share,
        'aria-valuetext': props.says,
      },
)
</script>

<template>
  <div data-testid="meter-bar" class="flex flex-wrap items-baseline gap-x-3 gap-y-2">
    <span :id="labelId" data-testid="meter-bar-label" class="min-w-0 flex-1 text-base font-medium">{{ props.label }}</span>
    <span data-testid="meter-bar-says" class="text-sm text-muted-foreground tabular-nums" :class="{ 'sr-only': props.share === null }" :aria-hidden="props.share === null ? undefined : 'true'">{{ props.says }}</span>
    <!-- The share is the fill's width in the bar's hundred units. -->
    <svg viewBox="0 0 100 6" preserveAspectRatio="none" class="h-1.5 w-full" v-bind="meter">
      <rect width="100" height="6" rx="1" class="fill-meter-track" />
      <rect v-if="props.share !== null" data-testid="meter-bar-fill" :width="props.share * 100" height="6" rx="1" class="fill-meter" />
    </svg>
  </div>
</template>
