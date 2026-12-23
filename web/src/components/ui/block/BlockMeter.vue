<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import type { BlockPair } from '.'
import MeterBar from '@/components/MeterBar.vue'
import { cn } from '@/lib/utils'
import BlockPairs from './BlockPairs.vue'

// A share of something, as the App's bar draws one, with what goes with it,
// such as when it starts again, as pairs under a hairline. The bar is the
// one Settings draws, and is a part of the App's still.
const props = defineProps<{
  label: string
  // The percentage read out, how much of the bar is filled, in percent, and
  // the share in words, as the bar takes them.
  value: number
  filled?: number
  says: string
  pairs?: readonly BlockPair[]
  class?: HTMLAttributes['class']
}>()
</script>

<template>
  <div
    data-slot="block-meter"
    :class="cn('divide-y divide-border-subtle', props.class)"
  >
    <div class="px-4 py-3">
      <MeterBar :label="label" :value="value" :filled="filled" :says="says" />
    </div>
    <BlockPairs v-if="pairs?.length" :pairs="pairs" />
  </div>
</template>
