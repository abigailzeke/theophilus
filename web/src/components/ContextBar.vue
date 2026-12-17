<script setup lang="ts">
// ContextBar: context usage, how full the model's context window is, from
// the two numbers of the last reply (contextReading), shown as a label, a
// horizontal bar and the percentage. With no numbers, before any reply or
// after one without them, the bar is empty and no percentage is shown;
// only screen readers hear that there is no data. It appears in Settings
// as "Context usage"; the MessageComposer row shows the same reading as a
// ring (MeterRing).
import { computed, useId } from 'vue'
import { contextReading, type ContextNumbers } from '../lib/context'
import { W } from '../lib/words'

const props = defineProps<{ numbers: ContextNumbers | null; label?: string }>()

const label = `context-label-${useId()}`
const reading = computed(() => contextReading(props.numbers))
</script>

<template>
  <div data-testid="context-bar" class="context" :data-percent="reading.filled">
    <span :id="label" data-testid="context-label" class="context-label">{{ props.label ?? W.context.label }}</span>
    <div
      v-if="reading.value !== null"
      data-testid="context-track"
      class="context-track"
      role="meter"
      :aria-labelledby="label"
      aria-valuemin="0"
      aria-valuemax="100"
      :aria-valuenow="reading.value"
      :aria-valuetext="reading.says"
    >
      <div data-testid="context-indicator" class="context-fill" :style="{ width: `${reading.filled}%` }"></div>
    </div>
    <div v-else data-testid="context-track" class="context-track context-track-empty" aria-hidden="true"></div>
    <span v-if="reading.value !== null" data-testid="context-says" class="context-says" aria-hidden="true">{{ reading.says }}</span>
    <span v-else data-testid="context-says" class="context-says visually-hidden">{{ reading.says }}</span>
  </div>
</template>
