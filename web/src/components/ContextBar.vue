<script setup lang="ts">
// ContextBar: context usage, how full the model's context window is, from
// the two numbers of the last reply (contextShare), shown as a label, a
// horizontal bar and the percentage. With no numbers, before any reply or
// after one without them, the bar is empty and no percentage is shown;
// only screen readers hear that there is no data. It appears in the
// MessageComposer row after the model, labelled "Context", and in Settings
// as "Context usage".
import { computed, useId } from 'vue'
import { contextPercent, contextShare, type ContextNumbers } from '../lib/context'
import { W } from '../lib/words'

const props = defineProps<{ numbers: ContextNumbers | null; label?: string }>()

const label = `context-label-${useId()}`
const share = computed(() => (props.numbers ? contextShare(props.numbers) : null))
const percent = computed(() => (props.numbers ? (contextPercent(props.numbers) ?? 0) : 0))
// The bar's fill in percent. A share above 0 that rounds below 1% still
// shows as 1%.
const filled = computed(() => (share.value === null || share.value <= 0 ? 0 : Math.max(1, percent.value)))
const says = computed(() => {
  if (props.numbers === null) return W.context.empty
  if (share.value === null) return W.context.unknown
  if (share.value > 0 && percent.value === 0) return W.context.little
  return W.context.share(percent.value)
})
</script>

<template>
  <div class="context" :data-percent="filled">
    <span :id="label" class="context-label">{{ props.label ?? W.context.label }}</span>
    <div
      v-if="share !== null"
      class="context-track"
      role="meter"
      :aria-labelledby="label"
      aria-valuemin="0"
      aria-valuemax="100"
      :aria-valuenow="percent"
      :aria-valuetext="says"
    >
      <div class="context-fill" :style="{ width: `${filled}%` }"></div>
    </div>
    <div v-else class="context-track context-track-empty" aria-hidden="true"></div>
    <span v-if="share !== null" class="context-says" aria-hidden="true">{{ says }}</span>
    <span v-else class="context-says visually-hidden">{{ says }}</span>
  </div>
</template>
